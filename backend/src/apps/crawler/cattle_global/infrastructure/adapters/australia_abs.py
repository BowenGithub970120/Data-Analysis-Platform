"""澳大利亚 ABS SDMX 数据获取适配器。

API: https://data.api.abs.gov.au/rest/ (v2024.11+ 新版 SDMX 2.1)
无需 API Key（公开 Beta）。

迁移自 cattle_global/src/australia/fetch_cattle.py。

活跃 dataflow:
- LSTOCK_SLAUGHT: 牲畜屠宰数据
- LSTOCK_MEAT: 肉类生产数据
"""

from __future__ import annotations

import logging

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    migrate_fetch_state,
    write_fetch_state_v2,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

ABS_BASE = "https://data.api.abs.gov.au/rest"

# 关键数据流
# 表名带 _v2 后缀对齐 collector _TABLES 声明和前端 extractors 引用
# v1 表（aus_slaughter / aus_meat_prod）从未成功抓取（API 返回 0 行），
# v1 fetch_state 残留已清理，fetch_state_v1_backup 已导出至桌面备份
CATTLE_FLOWS = [
    ("LSTOCK_SLAUGHT", "aus_slaughter_v2", "牲畜屠宰"),
    ("LSTOCK_MEAT", "aus_meat_prod_v2", "肉类产量"),
]


def _sfloat(val) -> float | None:
    try:
        import math

        v = float(val)
        return None if math.isnan(v) else v
    except (ValueError, TypeError):
        return None


async def fetch_australia_abs(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 ABS SDMX API 拉取澳大利亚畜牧数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_australia.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    client = HttpClient(delay=1.0, max_retries=5, timeout=120)
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    # 幂等迁移：旧库 fetch_state 可能为 6 列（缺 last_data_date），补列对齐 7 列形态。
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(fetch_state)").fetchall()]
        if "last_data_date" not in cols:
            conn.execute("ALTER TABLE fetch_state ADD COLUMN last_data_date TEXT DEFAULT ''")
            conn.commit()
            logger.info("ABS: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()

    # v2 迁移（Q3）：v1 fetch_state 只读拷贝到 fetch_state_v2（幂等；
    # 运行期不再 ALTER RENAME，v1 表保留不 DROP；迁移经 UoW 自提交）。
    migrate_fetch_state(source_db_path)

    SOURCE = "australia_abs"
    total_inserted = 0
    total_skipped = 0

    # full_refresh: 清除增量状态，强制重新拉取。目标数据表不清空——
    # 写入路径按 row_hash 做 INSERT OR IGNORE（幂等 upsert），
    # 避免清表后灌数失败丢数据。
    if full_refresh:
        # 全量重采：仅备份业务库。v1 fetch_state 清增量逻辑已废弃（Q3 v2 改走
        # fetch_state_v2 幂等 upsert，无需先删）；v1 表保留不 DROP。
        backup_db(source_db_path, "australia_abs_full_refresh")
        logger.info("ABS: full_refresh enabled, upsert overwrite (fetch_state v2 idempotent)")

    for df_id, tname, desc in CATTLE_FLOWS:
        # 检查是否已完成（full_refresh 时跳过）
        if not full_refresh and _slice_done(conn, SOURCE, df_id, "v1"):
            logger.debug("abs %s: skip", df_id)
            total_skipped += 1
            continue

        try:
            # 尝试不同版本格式（SDMX 2.1 标准）
            data = None
            for ver in ["1.0.0", "2.0.0", "1.0", "2.0", "latest"]:
                try:
                    data = await client.get_json(f"{ABS_BASE}/data/ABS,{df_id},{ver}/all?format=jsondata")
                    break
                except Exception:
                    logger.debug("abs %s ver %s failed", df_id, ver)
                    continue

            if data is None:
                logger.warning("abs %s: all versions failed", df_id)
                # 不标记 completed，允许下次重试
                continue

            if data.get("errors"):
                logger.warning("abs %s: API error %s", df_id, data["errors"])
                # 不标记 completed，允许下次重试
                continue

            data_section = data["data"]
            # ABS SDMX-JSON 格式兼容：
            # - 旧版（SDMX 2.1 早期）: structures 是数组，取 [0]
            # - 新版（2026-12-01 探测）: structure 是单数对象，直接取
            struct_raw = data_section.get("structure") or data_section.get("structures")
            if isinstance(struct_raw, list):
                struct = struct_raw[0] if struct_raw else {}
            else:
                struct = struct_raw or {}
            # ── SDMX-JSON 2.1：维度拆成 series 维度 + observation 维度（TIME_PERIOD），
            #    观测按 series 分组（dataSets[0].series），无顶层 observations。
            #    2026-08-29 修复：旧代码只读 observation 维度 + 顶层 observations
            #    （SDMX v1 扁平结构）→ ABS 返回 2.1 结构时恒解析出 0 行 →
            #    aus_slaughter_v2 / aus_meat_prod_v2 从未入库（fetch_state 假 completed=1 已另修）。
            series_dims = struct["dimensions"].get("series") or []
            obs_dims = struct["dimensions"]["observation"]
            all_dims = series_dims + obs_dims
            dim_order = [d["id"] for d in all_dims]
            col_order = [d.lower().replace("-", "_")[:30] for d in dim_order]
            # TIME_PERIOD → period（既有契约列名；get_last_date 也查 period 列）
            col_order = ["period" if c == "time_period" else c for c in col_order]

            # 解析维度元数据
            dim_meta = {}
            for d in all_dims:
                did = d["id"]
                vals = [v.get("name", str(v["id"])) for v in d.get("values", [])]
                dim_meta[did] = vals

            ds = data_section["dataSets"][0]
            # 展平 v2.1 series 分组观测 → {"seriesIdx:obsIdx": [value]}
            observations: dict[str, list] = {}
            for s_key, s_val in (ds.get("series") or {}).items():
                for o_key, o_val in (s_val.get("observations") or {}).items():
                    observations[f"{s_key}:{o_key}"] = o_val

            n = 0
            for key, val in observations.items():
                if not isinstance(val, list) or len(val) < 1:
                    continue
                indices = key.split(":")
                if len(indices) != len(dim_order):
                    continue
                record = {}
                for i, did in enumerate(dim_order):
                    idx = int(indices[i])
                    label = dim_meta[did][idx] if idx < len(dim_meta[did]) else str(indices[i])
                    record[col_order[i]] = label
                v = _sfloat(val[0])
                record["value"] = v if v is not None else 0

                # ── period_norm: 将 YYYY-QN 规范化为 YYYY-MM（季度末月）用于日期比较 ──
                freq_val = record.get("freq", "")
                period_val = record.get("period") or record.get("time_period", "")
                if freq_val == "Quarterly" and period_val and "-Q" in str(period_val):
                    try:
                        q = int(str(period_val).split("-Q")[1])
                        record["period_norm"] = f"{period_val[:4]}-{q * 3:02d}"
                    except (ValueError, IndexError):
                        record["period_norm"] = period_val
                else:
                    record["period_norm"] = period_val

                _upsert_row(conn, tname, record)
                n += 1

            _mark_slice(conn, SOURCE, df_id, "v1", n)
            total_inserted += n
            logger.info("abs %s (%s): %d rows", df_id, desc, n)

        except Exception as e:
            logger.exception("abs %s failed: %s", df_id, e)
            # 不标记 completed，允许下次重试

    # ── ABS 出口价指数 (ITPI_EXP)：填补 aus_export_price_idx 长期采集缺口 ──
    # 该表此前仅在 _TABLES 声明、CATTLE_FLOWS 未包含 → 从未抓取（持续误报 CRIT）。
    # ITPI_EXP 含多 measure（Index Number / 百分比变化等），通用 SDMX 解析器取
    # val[0] 会得到错误 measure，故用专用解析器按 MEASURE=='Index Number' 提取。
    try:
        n_itpi = await _fetch_itpi_export_price_index(conn, client)
        total_inserted += n_itpi
        logger.info("ABS ITPI_EXP: %d rows -> aus_export_price_idx", n_itpi)
    except Exception as e:
        logger.exception("ABS ITPI_EXP fetch failed: %s", e)

    try:
        _last = get_last_date(conn, "aus_slaughter_v2", "period")
        record_fetch_meta(conn, "australia_abs", last_date=_last, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e,
            exc_info=True,
        )
    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": 0}


async def _fetch_itpi_export_price_index(conn, client: HttpClient) -> int:
    """ABS ITPI_EXP (Export Price Index) → aus_export_price_idx。

    专用解析器（非通用 SDMX 路径）：
    - ITPI_EXP 的观测值为「按 measure 打包的数组」(Index Number / 百分比变化 / 贡献点)，
      通用解析器取 val[0] 会得到错误的 measure，故此处显式按 MEASURE=='Index Number' 提取。
    - 仅保留肉/活动物类出口价指数（对齐前端 ABS_PRICE_IDX_LABELS），写入既有表契约列：
      measure / index / freq / period / value / unit / index_desc / period_norm (+ row_hash)。
    - 幂等：_upsert_row 用 row_hash 做 INSERT OR IGNORE；多 series 产生相同记录时自动去重。
    """
    SOURCE = "australia_abs"
    DF_ID = "ITPI_EXP"
    TNAME = "aus_export_price_idx"

    data = None
    for ver in ["1.0.0", "2.0.0", "1.0", "2.0", "latest"]:
        try:
            data = await client.get_json(f"{ABS_BASE}/data/ABS,{DF_ID},{ver}/all?format=jsondata")
            break
        except Exception:
            logger.debug("itpi %s ver %s failed", DF_ID, ver)
            continue
    if data is None:
        logger.warning("itpi %s: all versions failed", DF_ID)
        return 0
    if data.get("errors"):
        logger.warning("itpi %s: API error %s", DF_ID, data["errors"])
        return 0

    struct = data["data"]["structures"][0]
    series_dims = struct["dimensions"].get("series") or []
    obs_dims = struct["dimensions"]["observation"]
    all_dims = series_dims + obs_dims
    dim_by_id = {d["id"]: d for d in all_dims}

    # MEASURE 维度：定位 'Index Number' 在观测数组中的下标
    measure_dim = dim_by_id.get("MEASURE")
    index_number_pos: int | None = None
    if measure_dim:
        for i, v in enumerate(measure_dim.get("values", [])):
            if (v.get("name") or "") == "Index Number":
                index_number_pos = i
                break
    if index_number_pos is None:
        logger.warning("itpi %s: 未找到 Index Number measure，跳过", DF_ID)
        return 0

    index_dim = dim_by_id.get("INDEX")
    freq_dim = dim_by_id.get("FREQ")
    tp_dim = dim_by_id.get("TIME_PERIOD")
    if index_dim is None or tp_dim is None:
        logger.warning("itpi %s: 缺少 INDEX/TIME_PERIOD 维度，跳过", DF_ID)
        return 0
    tp_vals = [v["id"] for v in tp_dim.get("values", [])]
    ser_order = [d["id"] for d in series_dims]

    ds = data["data"]["dataSets"][0]
    n = 0
    for s_key, s_val in (ds.get("series") or {}).items():
        parts = str(s_key).split(":")
        if len(parts) != len(series_dims):
            continue
        try:
            pos_map = {ser_order[i]: int(parts[i]) for i in range(len(parts))}
        except (ValueError, IndexError):
            continue
        index_idx = pos_map.get("INDEX")
        freq_idx = pos_map.get("FREQ")
        if index_idx is None or index_dim is None:
            continue
        index_name = (index_dim["values"][index_idx].get("name") or "") if index_idx < len(index_dim["values"]) else ""
        if not index_name:
            continue
        # 仅保留肉/活动物类（对齐前端 ABS_PRICE_IDX_LABELS）
        low = index_name.lower()
        if "meat" not in low and "live animal" not in low:
            continue
        # 仅处理 MEASURE 维度下标 == Index Number 的 series：
        # ITPI_EXP 把 MEASURE 作为「序列维度」，每条 series 仅在其自身 measure 位置有值
        # （如 MEASURE[0] 系列数组位 2=Index Number 为 None），故必须锁定 Index Number 系列，
        # 否则 o_val[index_number_pos] 恒为 None → 0 行。
        if pos_map.get("MEASURE") != index_number_pos:
            continue
        freq_name = ""
        if freq_dim is not None and freq_idx is not None and freq_idx < len(freq_dim["values"]):
            freq_name = freq_dim["values"][freq_idx].get("name") or ""

        # ITPI_EXP 多 measure 打包进 obs 数组，数组下标 = int(MEASURE 值 id) - 1
        # （与 MEASURE 维度值列表顺序无关；如 id='1' Index Number → 数组位 0，
        #  实测 Index Number 系列值落在位 0 而非列表下标位）。必须用 measure id 推导。
        _mlidx = pos_map.get("MEASURE")
        _mid = (
            str(measure_dim["values"][_mlidx].get("id", ""))
            if measure_dim and _mlidx is not None and 0 <= _mlidx < len(measure_dim["values"])
            else ""
        )
        if not _mid.isdigit():
            continue
        _arr_pos = int(_mid) - 1

        for o_key, o_val in (s_val.get("observations") or {}).items():
            if not isinstance(o_val, list) or len(o_val) <= _arr_pos:
                continue
            v = _sfloat(o_val[_arr_pos])
            if v is None:
                continue
            period_val = tp_vals[int(o_key)] if str(o_key).isdigit() and int(o_key) < len(tp_vals) else str(o_key)
            # period_norm: YYYY-QN → YYYY-MM（季度末月）
            if freq_name and "quarter" in freq_name.lower() and period_val and "-Q" in str(period_val):
                try:
                    q = int(str(period_val).split("-Q")[1])
                    period_norm = f"{period_val[:4]}-{q * 3:02d}"
                except (ValueError, IndexError):
                    period_norm = period_val
            else:
                period_norm = period_val
            record = {
                "measure": "Index Number",
                "index": index_name,
                "freq": freq_name,
                "period": period_val,
                "value": v,
                "unit": "",
                "index_desc": index_name,
                "period_norm": period_norm,
            }
            _upsert_row(conn, TNAME, record)
            n += 1

    _mark_slice(conn, SOURCE, DF_ID, "v1", n)
    logger.info("itpi %s: %d rows -> %s", DF_ID, n, TNAME)
    return n


def _slice_done(conn, source: str, dataset: str, slice_key: str) -> bool:
    """切片是否已完成（增量跳过判定）。

    2026-09-06 修复 B4：原实现靠 fetch_state.completed=1 永久跳过切片，但没有任何机制
    在上游发布新季度/新月份时把 completed 重置为 0 → 已完成切片永远不再抓取
    （历史 bug：australia 主表拉到 2026-Q2 后增量更新恒为空跑，且新一期永不入库）。
    ABS 写入按 row_hash 幂等 upsert（INSERT OR IGNORE），重复解析不会产生重复行，
    故此处不再永久跳过，改为每次更新都重新拉取，由幂等 upsert 保证不重复。
    """
    return False


def _source_db_path(conn) -> str:
    """从已打开的连接推导源 DB 文件路径（Q3 v2：公共层 write_fetch_state_v2 需 db_path）。

    子采集函数只持有 ``conn`` 而不持有 ``source_db_path``，故由此推导，避免改动
    其签名导致既有单测断裂。内存库返回空串（测试均用临时文件库，不会触发）。
    """
    for _seq, name, file in conn.execute("PRAGMA database_list").fetchall():
        if name == "main":
            return file
    return ""


def _mark_slice(conn, source: str, dataset: str, slice_key: str, row_count: int) -> None:
    # 2026-08-29 修复：此前无条件 completed=1（注释却声称"空数据不标记"），
    # 解析/上游异常导致 0 行时会把切片永久标记完成 → 后续调度永远 skip →
    # aus_slaughter_v2 / aus_meat_prod_v2 恒 0 行。现与 comtrade 08-28 修复对齐：
    # 仅 row_count > 0 才标记完成；0 行保持 pending，下轮自动重试。
    # Q3 v2：状态追踪改走公共层 write_fetch_state_v2（fetch_state_v2 表，UoW 自提交；
    # 运行期不再直写 v1 fetch_state）。db_path 由 conn 推导（避免改签名导致单测断裂）。
    completed = 1 if row_count > 0 else 0
    write_fetch_state_v2(
        _source_db_path(conn),
        source=source,
        report_id=dataset,
        from_date="",
        to_date="",
        completed=completed,
        row_count=row_count,
        last_data_date=None,
    )
    # 业务写入（_upsert_row）按 row_hash 幂等 upsert，此处 commit 仅落盘业务行；
    # 不再触碰 v1 fetch_state（已迁移到 v2，v1 表保留不 DROP）。
    conn.commit()


def _upsert_row(conn, table: str, row: dict) -> None:
    import hashlib

    row_hash = hashlib.md5(
        "|".join("" if row.get(c) is None else str(row[c]) for c in sorted(row.keys())).encode("utf-8")
    ).hexdigest()
    keys = list(row.keys())
    placeholders = ",".join("?" * len(keys))
    ",".join(f'"{k}=excluded."{k}"' for k in keys if k != "row_hash")
    cols = ",".join(f'"{k}"' for k in keys)
    conn.execute(
        f'INSERT OR IGNORE INTO "{table}" ({cols}, row_hash) VALUES ({placeholders}, ?)',
        [row[k] for k in keys] + [row_hash],
    )
