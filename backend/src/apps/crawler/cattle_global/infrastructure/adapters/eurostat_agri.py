"""欧盟 Eurostat 农业数据获取适配器。

API: https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data
无需 API Key。

迁移自 cattle_global/src/europe/fetch_agri.py。
"""

from __future__ import annotations

import logging
from datetime import datetime

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import HttpClient
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    migrate_fetch_state,
    write_fetch_state_v2,
)

logger = logging.getLogger(__name__)

EUROSTAT_API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

# 牛肉相关 meat 编码
BEEF_MEATS = {"B1000", "B1100", "B1110", "B1120", "B1200", "B1210_1220", "B1210", "B1220", "B1230", "B1240"}

# 中文翻译
MEAT_ZH = {
    "B1000": "牛肉总计",
    "B1100": "犊牛肉",
    "B1110": "小牛肉",
    "B1120": "青年牛肉",
    "B1200": "成年牛肉",
    "B1210_1220": "公牛",
    "B1210": "骟牛",
    "B1220": "公牛",
    "B1230": "母牛",
    "B1240": "小母牛",
    "B3100": "猪肉",
    "B4000": "羊肉",
}

ANIMALS_ZH = {
    "A2000": "活牛总计",
    "A2010": "1岁以下",
    "A2010B": "1岁以下(屠宰)",
    "A2010C": "1岁以下(非屠宰)",
    "A2020": "1-2岁",
    "A2030": "2岁以上",
    "A2110C": "公犊(非屠宰)",
    "A2120": "1-2岁公牛",
    "A2130": "2岁以上公牛",
    "A2230_2330": "2岁以上母牛",
}

DAIRY_ZH = {
    "D1110D": "生牛乳(交奶)",
    "D2100": "饮用奶",
    "D2200V": "奶油(直消)",
    "D3100_X_3113": "全脂奶粉",
    "D3113": "脱脂奶粉",
    "D3200": "浓缩奶",
    "D4100": "酸奶及发酵乳",
    "D6000": "黄油",
    "D7121": "奶酪(牛乳)",
}

FATPROT_ZH = {
    "FAT": "脂肪含量",
    "PRO": "蛋白含量",
    "FATPRO": "脂+蛋白",
    "BUTTERFAT": "乳脂",
}


def _sfloat(val) -> float | None:
    try:
        import math

        v = float(val)
        return None if math.isnan(v) else v
    except (ValueError, TypeError):
        return None


def _parse_dims(payload: dict) -> tuple:
    """解析 Eurostat SDMX-JSON 维度结构。"""
    dims = payload.get("dimension", {})
    order = list(dims.keys())
    codes = {}
    labels = {}
    sizes = {}
    for dim_id in order:
        dm = dims[dim_id]
        cat = dm.get("category", {})
        idx_map = cat.get("index", {})
        lbl_map = cat.get("label", {})
        codes[dim_id] = {str(v): k for k, v in idx_map.items()}
        labels[dim_id] = {str(v): lbl_map.get(k, k) for k, v in idx_map.items()}
        sizes[dim_id] = len(idx_map)
    return order, codes, labels, sizes


def _decode_flat(flat_idx: int, order: list, sizes: dict) -> dict:
    """将平面索引解码为维度坐标。"""
    result = {}
    divisor = 1
    for dim_id in reversed(order):
        sz = sizes[dim_id]
        result[dim_id] = (flat_idx // divisor) % sz
        divisor *= sz
    return result


def _code(idx_dict: dict, codes: dict, dim_id: str) -> str:
    return codes.get(dim_id, {}).get(str(idx_dict.get(dim_id, 0)), "?")


def _label(idx_dict: dict, labels: dict, dim_id: str) -> str:
    return labels.get(dim_id, {}).get(str(idx_dict.get(dim_id, 0)), "?")


async def fetch_eurostat_agri(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Eurostat API 拉取牛肉/屠宰/乳制品数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_europe.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import asyncio as _asyncio
    import sqlite3

    # 部分数据集（如 apri_pi_outa）维度组合大，响应体可达数 MB，
    # Eurostat 服务端计算 + 跨国传输耗时可能超过默认 600s。
    # 提升至 900s 提高成功率，同时保留 max_retries=3 应对瞬时网络波动。
    client = HttpClient(delay=1.0, max_retries=3, timeout=900)
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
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
            logger.info("Eurostat Agri: migrated fetch_state to add last_data_date column")
    except Exception:
        pass
    conn.commit()

    # v2 迁移（Q3）：v1 fetch_state 只读拷贝到 fetch_state_v2（幂等；
    # 运行期不再 ALTER RENAME，v1 表保留不 DROP；迁移经 UoW 自提交）。
    migrate_fetch_state(source_db_path)

    SOURCE = "europe_agri"
    total_inserted = 0
    total_skipped = 0

    datasets = [
        ("apro_mt_pwgtm", "euro_meat_prod", 30),
        ("apro_mt_lscatl", "euro_slaughter", 30),
        ("apro_mk_cola", "euro_milk", 30),
        ("apro_mk_fatprot", "euro_fatprot", 30),
        ("agr_r_milkpr", "euro_milk_price", 30),
        # v2.1 新增: 价格指数 — am_item(118)×p_adj(2)×unit(10) 维度组合大，需极小 lastTimePeriod 避免 HTTP 413
        ("apri_pi_outa", "euro_price_idx", 3),  # 农产品价格指数 (含牛肉/饲料，am_item 维度)
        ("apri_ap_crpouta", "euro_crop_price", 30),  # 农作物价格 (玉米/小麦/大豆等饲料原料)
        # v2.2 新增: 肉类供需平衡表 — meat/meatitem 维度多，需减少 lastTimePeriod 避免 HTTP 413
        ("apro_mt_pann", "euro_meat_balance", 5),  # 肉类供需平衡 (产量+国内使用+自给率)
    ]

    for ds, table, ltp in datasets:
        # full_refresh: 原「清除 v1 fetch_state 增量状态」已废弃（Q3 v2 改走 fetch_state_v2
        # 幂等 upsert，v1 表保留不 DROP）；full_refresh 仅使下方 _slice_done 检查被跳过。
        if full_refresh:
            logger.info("eurostat_agri %s: full_refresh enabled, upsert overwrite", ds)

        if not full_refresh and _slice_done(conn, SOURCE, ds, ds):
            logger.debug("eurostat %s: skip", ds)
            total_skipped += 1
            continue

        try:
            # 对维度组合大的数据集（ltp 较小），API 响应可能超时。
            # 若超时则用更小的 lastTimePeriod 重试一次，牺牲数据覆盖度换取采集成功。
            _ltp = ltp
            _max_ltp_retries = 2
            data = None
            for _ltp_attempt in range(_max_ltp_retries):
                try:
                    data = await client.get_json(f"{EUROSTAT_API}/{ds}?format=JSON&lang=en&lastTimePeriod={_ltp}")
                    break
                except (_asyncio.TimeoutError, RuntimeError):
                    # HttpClient 内部捕获 TimeoutError 并重试，耗尽后抛 RuntimeError；
                    # 此处兜底：减小 lastTimePeriod 重试一次
                    if _ltp_attempt < _max_ltp_retries - 1 and _ltp > 1:
                        _ltp = max(1, _ltp // 2)
                        logger.warning(
                            "eurostat %s: timeout with ltp=%d, retrying with ltp=%d",
                            ds,
                            ltp if _ltp_attempt == 0 else _ltp * 2,
                            _ltp,
                        )
                        # 重建 client 以避免共享 session 状态残留
                        await client.close()
                        client = HttpClient(delay=1.0, max_retries=3, timeout=900)
                    else:
                        raise

            if data is None:
                raise RuntimeError(f"eurostat {ds}: failed after {_max_ltp_retries} attempts")

            # 检查 Eurostat 错误响应（有时 HTTP 200 但 body 含 error 字段）
            if isinstance(data, dict) and "error" in data and "dimension" not in data:
                err_msg = data.get("error", "")
                if isinstance(err_msg, list):
                    err_msg = err_msg[0].get("label", str(err_msg)) if err_msg else ""
                logger.warning("eurostat %s: API error — %s, skipping", ds, err_msg)
                continue

            order, codes, labels, sizes = _parse_dims(data)

            n = 0
            for flat_key, v in data.get("value", {}).items():
                idxs = _decode_flat(int(flat_key), order, sizes)
                geo = _code(idxs, codes, "geo")
                if geo.startswith("EU") and geo != "EU27_2020":
                    continue

                if ds == "apro_mt_pwgtm":
                    meat = _code(idxs, codes, "meat")
                    if meat not in BEEF_MEATS:
                        continue
                    ts = _label(idxs, labels, "time")
                    year = int(ts.split("-")[0].split("M")[0]) if ts else 0
                    if year < 1960 or year > 2026:
                        continue
                    record = {
                        "meat_es": meat,
                        "meat_zh": MEAT_ZH.get(meat, meat),
                        "unit": _code(idxs, codes, "unit"),
                        "geo_es": geo,
                        "period": ts,
                        "year": year,
                        "value": _sfloat(v),
                    }

                elif ds == "apro_mt_lscatl":
                    animal = _code(idxs, codes, "animals")
                    ts = _label(idxs, labels, "time")
                    mp = _label(idxs, labels, "month")
                    record = {
                        "animals_es": animal,
                        "animals_zh": ANIMALS_ZH.get(animal, animal),
                        "geo_es": geo,
                        "month_period": mp,
                        "year": int(ts) if ts.isdigit() else 0,
                        "value": _sfloat(v),
                    }

                elif ds == "apro_mk_cola":
                    mi = _code(idxs, codes, "milkitem")
                    dp = _code(idxs, codes, "dairyprod")
                    ts = _label(idxs, labels, "time")
                    record = {
                        "milkitem_es": mi,
                        "dairyprod_es": dp,
                        "dairyprod_zh": DAIRY_ZH.get(dp, dp),
                        "unit": _code(idxs, codes, "unit"),
                        "geo_es": geo,
                        "year": int(ts) if ts.isdigit() else 0,
                        "value": _sfloat(v),
                    }

                elif ds == "apro_mk_fatprot":
                    pm = _code(idxs, codes, "prodmilk")
                    mi = _code(idxs, codes, "milkitem")
                    ts = _label(idxs, labels, "time")
                    record = {
                        "prodmilk_es": pm,
                        "prodmilk_zh": FATPROT_ZH.get(pm, pm),
                        "milkitem_es": mi,
                        "geo_es": geo,
                        "year": int(ts) if ts.isdigit() else 0,
                        "value": _sfloat(v),
                    }

                elif ds == "agr_r_milkpr":
                    mi = _code(idxs, codes, "milkitem")
                    dp = _code(idxs, codes, "dairyprod")
                    ts = _label(idxs, labels, "time")
                    year = month = 0
                    if "M" in ts:
                        parts = ts.split("M")
                        year = int(parts[0])
                        month = int(parts[1])
                    elif ts.isdigit():
                        year = int(ts)
                    record = {
                        "milkitem_es": mi,
                        "dairyprod_es": dp,
                        "unit": _code(idxs, codes, "unit"),
                        "geo_es": geo,
                        "year": year,
                        "month": month,
                        "period": ts,
                        "value": _sfloat(v),
                    }

                # v2.1 新增: 农产品价格指数 (apri_pi_outa)
                # 维度: freq, am_item(118类农产品), p_adj(NI=名义/RI=实际), unit(基期), geo, time
                elif ds == "apri_pi_outa":
                    price_item = _code(idxs, codes, "am_item")
                    p_adj = _code(idxs, codes, "p_adj")  # NI=名义指数, RI=实际指数
                    ts = _label(idxs, labels, "time")
                    year = month = 0
                    if "M" in ts:
                        parts = ts.split("M")
                        year = int(parts[0])
                        month = int(parts[1])
                    elif ts.isdigit():
                        year = int(ts)
                    record = {
                        "price_item_es": price_item,
                        "price_adj": p_adj,
                        "unit": _code(idxs, codes, "unit"),
                        "geo_es": geo,
                        "year": year,
                        "month": month,
                        "period": ts,
                        "value": _sfloat(v),
                    }

                # v2.1 新增: 农作物价格 (apri_ap_crpouta) — 饲料原料
                elif ds == "apri_ap_crpouta":
                    crop_item = _code(idxs, codes, "crop") if "crop" in codes else _code(idxs, codes, "prod_agr")
                    ts = _label(idxs, labels, "time")
                    year = month = 0
                    if "M" in ts:
                        parts = ts.split("M")
                        year = int(parts[0])
                        month = int(parts[1])
                    elif ts.isdigit():
                        year = int(ts)
                    record = {
                        "crop_item_es": crop_item,
                        "unit": _code(idxs, codes, "unit"),
                        "geo_es": geo,
                        "year": year,
                        "month": month,
                        "period": ts,
                        "value": _sfloat(v),
                    }

                # v2.2 新增: 肉类供需平衡 (apro_mt_pann)
                # 维度: freq, meatitem(SLAUGHT/IMP/EXP等8类), meat(B1000/B1100等29类), unit, geo, time
                elif ds == "apro_mt_pann":
                    meat_code = _code(idxs, codes, "meat")  # B1000/B1100 等
                    # 仅关注牛肉相关
                    if meat_code not in BEEF_MEATS:
                        continue
                    balance_item = _code(idxs, codes, "meatitem")  # SLAUGHT/IMP/EXP 等
                    ts = _label(idxs, labels, "time")
                    year = int(ts) if ts.isdigit() else 0
                    if year < 2000 or year > 2026:
                        continue
                    record = {
                        "meat_item_es": meat_code,
                        "balance_item_es": balance_item,
                        "unit": _code(idxs, codes, "unit"),
                        "geo_es": geo,
                        "year": year,
                        "period": ts,
                        "value": _sfloat(v),
                    }

                # 首行时自动建表（避免 INSERT 到不存在的表）
                if n == 0:
                    _ensure_eurostat_table(conn, table, record)

                _upsert_row(conn, table, record)
                n += 1

            # 仅当实际写入数据时才标记 completed=1，避免「0 行中毒」永久阻塞
            if n > 0:
                _mark_slice(conn, SOURCE, ds, ds, n)
            else:
                logger.warning("eurostat %s: 0 rows fetched, NOT marking as completed", ds)
            total_inserted += n
            logger.info("eurostat %s: %d rows", ds, n)

        except (_asyncio.TimeoutError, RuntimeError):
            logger.error(
                "eurostat %s: timeout after all retries (dataset may be too large), skipping",
                ds,
            )
            # 不标记 completed，允许下次重试
        except Exception as e:
            err_str = str(e)
            if "404" in err_str or "HTTP 4" in err_str:
                logger.warning("eurostat %s: HTTP error — %s, skipping dataset", ds, e)
            else:
                logger.exception("eurostat %s failed: %s", ds, e)
            # 不标记 completed，允许下次重试（404 的数据集会被跳过但不阻塞其他数据集）

    try:
        _last = get_last_date(conn, "euro_meat_prod", "year")
        record_fetch_meta(conn, "eurostat_agri", last_date=str(_last) if _last else None, row_count=total_inserted)
    except Exception as _e:
        logger.warning(
            "Swallowed exception (non-fatal, observability added): %s",
            _e,
            exc_info=True,
        )

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": 0}


def _slice_done(conn, source: str, dataset: str, slice_key: str, ttl_days: int = 30) -> bool:
    """检查切片是否已完成且仍在新鲜度 TTL 内。

    仅当 completed=1 且 updated_at 距今 < ttl_days 才视为「已完成」而跳过；
    超过 TTL 视为过期，允许重新抓取——以捕获上游迟到修订/恢复（遵循项目
    ADR「数据应始终可重新抓取」，对应 argentina_mag 已取消 completed 永久阻塞开关）。
    空数据不标记 completed，故 cur[0]=0 时永远返回 False（允许重试）。
    """
    cur = conn.execute(
        "SELECT completed, updated_at FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
        (source, dataset, slice_key),
    ).fetchone()
    if not cur or not cur[0]:
        return False
    updated = cur[1]
    if not updated:
        return False
    try:
        updated_dt = datetime.strptime(updated, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return False
    return (datetime.now() - updated_dt).days < ttl_days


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
    # Q3 v2：状态追踪改走公共层 write_fetch_state_v2（fetch_state_v2 表，UoW 自提交；
    # 运行期不再直写 v1 fetch_state）。db_path 由 conn 推导（避免改签名导致单测断裂）。
    # _mark_slice 仅在有数据时被调用，completed 记 1；幂等 upsert。
    write_fetch_state_v2(
        _source_db_path(conn),
        source=source,
        report_id=dataset,
        from_date="",
        to_date="",
        completed=1 if row_count > 0 else 0,
        row_count=row_count,
        last_data_date=None,
    )
    # 业务写入靠此 commit 落盘；v1 fetch_state 已迁移到 v2，此处不再直写。
    conn.commit()


def _ensure_eurostat_table(conn, table: str, sample_row: dict) -> None:
    """根据首行记录的列自动创建表（如果不存在）。

    所有列按类型推断：year/month → INTEGER，value → REAL，其余 → TEXT。
    额外添加 row_hash TEXT UNIQUE 列用于去重。
    """
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
    if cur.fetchone():
        return

    int_cols = {"year", "month"}
    real_cols = {"value"}
    col_defs = []
    for key in sample_row.keys():
        if key in int_cols:
            col_defs.append(f'"{key}" INTEGER')
        elif key in real_cols:
            col_defs.append(f'"{key}" REAL')
        else:
            col_defs.append(f'"{key}" TEXT')
    col_defs.append('"row_hash" TEXT UNIQUE')

    create_sql = f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()
    logger.info("Created table %s with %d columns", table, len(col_defs))


def _upsert_row(conn, table: str, row: dict) -> None:
    import hashlib

    row_hash = hashlib.md5(
        "|".join("" if row.get(c) is None else str(row[c]) for c in sorted(row.keys())).encode("utf-8")
    ).hexdigest()
    keys = list(row.keys())
    placeholders = ",".join("?" * len(keys))
    cols = ",".join(f'"{k}"' for k in keys)
    conn.execute(
        f'INSERT OR IGNORE INTO "{table}" ({cols}, row_hash) VALUES ({placeholders}, ?)',
        [row[k] for k in keys] + [row_hash],
    )
