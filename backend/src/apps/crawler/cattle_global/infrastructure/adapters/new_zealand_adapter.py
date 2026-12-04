"""新西兰数据获取适配器（两个独立数据源）。

1. Stats NZ (New Zealand Statistics) —— 存栏量 nz_livestock
   API 方式：SDMX REST API，需要 API Key (Ocp-Apim-Subscription-Key)。
   数据集：AGR_AGR_003 (新西兰牲畜统计) + 自动发现的牛相关数据流。
   迁移自 cattle_global/src/new_zealand/fetch_all_cattle.py + fetch_nz.py。

2. New Zealand Meat Board —— 周度出口屠宰 nz_weekly_slaughter
   来源：https://www.nzmeatboard.org/the-industry/production-data
   每统计周一个 period id，提供 CSV 下载端点 /production-data/csv/{period_id}；
   上游声明"处理周数据发布后 21 天在本页公布"，故天然滞后约 3-4 周。
"""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import re
import sqlite3
from typing import Any

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import get_api_key
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
)
from backend.src.apps.crawler.cattle_global.infrastructure.state_store import (
    is_completed,
    migrate_fetch_state,
    write_fetch_state_v2,
)
from backend.src.shared.core.ssrf import guarded_session

logger = logging.getLogger(__name__)

SOURCE = "new_zealand"
# Stats NZ 有两个 API 版本：
#   /rest/v1/ — 新版，但限制仅返回 2 个年份
#   /rest/     — 旧版 SDMX JSON，返回全部历史年份（需 ?format=jsondata）
#   /rest/v1/  — 新版 JSON API，仅返回近 2 年数据，但 catalog 发现可靠
# 数据流发现用 v1，数据抓取用旧版以获取完整历史。
BASE_URL = "https://api.data.stats.govt.nz/rest/"
V1_BASE_URL = "https://api.data.stats.govt.nz/rest/v1/"
# Stats NZ Cloudflare Bot Management 拦截非浏览器 UA
_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# 牛/畜牧相关关键词（用于从 SDMX catalog 中筛选数据流）
CATTLE_KEYWORDS = [
    "cattle",
    "livestock",
    "slaughter",
    "meat",
    "beef",
    "bovine",
    "dairy",
    "milk",
    "stock",
    "herd",
    "calf",
    "calve",
    "red meat",
    "agricultural production",
]

# 年度普查源：completed=1 不应阻断增量重查（见 fetch_new_zealand 内增量跳过逻辑）。
# 这类源按自然年发布，新数据 = 新年份；写入走 INSERT OR IGNORE（幂等），
# 故每次增量都重拉即可自动纳入新年份，无需 full_refresh。
# 新增年度源时在此追加数据集 ID 即可。
_ANNUAL_DATASETS: frozenset[str] = frozenset({"AGR_AGR_003"})


async def fetch_new_zealand(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 Stats NZ 拉取牛相关数据并写入源 DB。

    流程：
    1. 从 SDMX dataflow catalog 发现牛相关数据流
    2. 逐数据流拉取 SDMX-JSON 数据
    3. 解析并写入 SQLite 源 DB
    增量模式：通过 fetch_state 表跳过已完成的数据流；
    但年度普查源（_ANNUAL_DATASETS，如 AGR_AGR_003）例外，
    每次增量都重拉以纳入新年份（写入幂等，INSERT OR IGNORE）。

    Args:
        source_db_path: 源 DB 路径（cattle_new_zealand.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    try:
        api_key = get_api_key("new_zealand")
    except RuntimeError as exc:
        logger.warning("Stats NZ API key not configured: %s", exc)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    headers = {
        "Ocp-Apim-Subscription-Key": api_key,
        "Accept": "application/json",
        "User-Agent": _BROWSER_UA,
    }

    total_inserted = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA foreign_keys=ON")

    # v2 迁移（Q3）：v1 fetch_state 只读拷贝到 fetch_state_v2（幂等；
    # 运行期不再 ALTER RENAME，v1 表保留不 DROP；迁移经 UoW 自提交）。
    migrate_fetch_state(source_db_path)

    timeout = aiohttp.ClientTimeout(total=120)

    try:
        async with guarded_session(headers=headers, timeout=timeout) as session:
            # 阶段 1: 发现牛相关数据流（v1 JSON catalog 做发现）
            logger.info("Stats NZ: fetching v1 dataflow catalog...")
            async with session.get(f"{V1_BASE_URL}dataflow/all?format=json") as resp:
                if resp.status != 200:
                    logger.error("Stats NZ catalog: HTTP %d", resp.status)
                    return {"inserted": 0, "skipped": 0, "errors": 1}
                catalog = await resp.json()

            # v1 JSON 格式: {"resources": [], "references": {"urn:...": {"id": "...", "name": "...", ...}}}
            references = catalog.get("references", {})
            logger.info("Stats NZ: %d dataflows total", len(references))

            cattle_flows: list[tuple[str, str]] = []
            for ref_key, ref_val in references.items():
                df_id = ref_val.get("id", "")
                name = ref_val.get("name", "")
                if not name:
                    continue
                name_lower = name.lower()
                for kw in CATTLE_KEYWORDS:
                    if kw in name_lower:
                        cattle_flows.append((df_id, name.strip()))
                        break

            logger.info("Stats NZ: %d cattle-related dataflows found", len(cattle_flows))

            # 已知数据流 → 业务表名映射（避免 SDMX 数据集 ID 泄露到表名）
            _DF_TABLE_MAP: dict[str, str] = {
                "AGR_AGR_003": "nz_livestock",
            }

            # 阶段 2: 逐数据流拉取（使用 SDMX JSON 格式，获取完整历史年份）
            for df_id, desc in cattle_flows:
                tname = _DF_TABLE_MAP.get(df_id, "nz_" + re.sub(r"[^a-z0-9_]", "_", df_id.lower()))

                # 检查增量（full_refresh 时跳过）。
                # 年度普查源（_ANNUAL_DATASETS）每次增量都重查新年份：
                # completed=1 不再跳过，写入走 INSERT OR IGNORE（幂等）。
                if not full_refresh and df_id not in _ANNUAL_DATASETS:
                    # v2（Q3）：report_id = dataset（df_id）
                    if is_completed(conn, SOURCE, df_id):
                        logger.debug("Stats NZ %s: already fetched, skip", df_id)
                        continue

                logger.info("Stats NZ: fetching %s - %s", df_id, desc[:60])
                # 2026-12-04 修复：Stats NZ SDMX dataflow URL 不需要版本号。
                # 旧 URL: data/STATSNZ,AGR_AGR_003,1.0/all → 404（dataset 不存在该版本）
                # 新 URL: data/STATSNZ,AGR_AGR_003/all → 200 ✅
                # format=jsondata 在 Stats NZ v8.19 超时/500，format=json 返回正确 SDMX JSON
                url = f"{BASE_URL}data/STATSNZ,{df_id}/all?format=json"

                try:
                    async with session.get(url) as resp2:
                        if resp2.status != 200:
                            logger.warning("Stats NZ %s: HTTP %d", df_id, resp2.status)
                            # v2（Q3）：追加型窗口（v1 哨兵 → 占位空串）
                            write_fetch_state_v2(
                                source_db_path,
                                SOURCE,
                                report_id=df_id,
                                from_date="",
                                to_date="",
                                completed=1,
                                row_count=0,
                                last_data_date="",
                            )
                            continue

                        j: dict[str, Any] = await resp2.json()

                    if j.get("errors"):
                        logger.warning("Stats NZ %s: API error %s", df_id, j["errors"])
                        # v2（Q3）：追加型窗口（v1 哨兵 → 占位空串）
                        write_fetch_state_v2(
                            source_db_path,
                            SOURCE,
                            report_id=df_id,
                            from_date="",
                            to_date="",
                            completed=1,
                            row_count=0,
                            last_data_date="",
                        )
                        continue

                    # SDMX JSON 响应结构: {data: {structures, dataSets}}
                    data = j["data"]
                    struct = data["structures"][0]
                    obs_dims = struct["dimensions"]["observation"]

                    # 维度列名（SDMX dimension id → 业务列名映射，保持与旧表兼容）
                    _DIM_COL_MAP: dict[str, str] = {
                        "LIVESTOCK_AGR_AGR_003": "livestock",
                        "AREA_AGR_AGR_003": "area",
                        "YEAR_AGR_AGR_003": "year",
                    }
                    dim_order = [d["id"] for d in obs_dims]
                    col_order = [_DIM_COL_MAP.get(d, d.lower().replace("-", "_")[:30]) for d in dim_order] + ["value"]

                    # 年度源增量重查：completed=1 不再跳过（见上方增量跳过逻辑），
                    # 但写回必须幂等——否则无唯一约束的 INSERT OR IGNORE 会逐次追加重复行。
                    # 故 annual 增量走「同事务清空旧行 + 重插」的 replace 语义（原子、无 DROP、不触发备份）。
                    replace = full_refresh or df_id in _ANNUAL_DATASETS
                    # 非 full_refresh 时先确保表存在（首次建表自动提交；之后为 no-op）
                    if not full_refresh:
                        _ensure_table(conn, tname, col_order, full_refresh=False, source_db_path=source_db_path)
                    if replace:
                        conn.execute("BEGIN IMMEDIATE")
                        if full_refresh:
                            # full_refresh：DROP 旧表重建 schema（写前备份在 _ensure_table 内处理）
                            _ensure_table(conn, tname, col_order, full_refresh=True, source_db_path=source_db_path)
                        else:
                            # annual 增量：表已存在，事务内清空旧行后重插（幂等、原子）
                            conn.execute(f'DELETE FROM "{tname}"')

                    # 解析观测值
                    ds = data.get("dataSets", [{}])[0]
                    observations = ds.get("observations", {})

                    # 预解析维度值标签（索引 → 名称）
                    dim_labels: list[dict[int, str]] = []
                    for d in obs_dims:
                        vals = d.get("values", [])
                        labels: dict[int, str] = {}
                        for vi, v in enumerate(vals):
                            labels[vi] = v.get("name", str(v.get("id", vi)))
                        dim_labels.append(labels)

                    count = 0
                    batch: list[tuple] = []
                    for obs_key, obs_val in observations.items():
                        idx_parts = obs_key.split(":")
                        row_data: dict[str, Any] = {}
                        for i, dim_id in enumerate(dim_order):
                            col = _DIM_COL_MAP.get(dim_id, dim_id.lower().replace("-", "_")[:30])
                            idx = int(idx_parts[i]) if i < len(idx_parts) else 0
                            row_data[col] = dim_labels[i].get(idx, str(idx))

                        val = obs_val[0] if isinstance(obs_val, list) else obs_val
                        row_data["value"] = val
                        batch.append(tuple(row_data.get(c) for c in col_order))
                        count += 1

                        if len(batch) >= 5000:
                            _batch_insert(conn, tname, col_order, batch)
                            batch.clear()

                    if batch:
                        _batch_insert(conn, tname, col_order, batch)

                    # 释放 conn 写锁：write_fetch_state_v2 经 SqliteUoW 另开连接写 fetch_state_v2，
                    # 若 conn 仍持有 BEGIN IMMEDIATE（annual 增量）或隐式写事务会触发 database is locked。
                    # 数据表（nz_livestock）的 DELETE+重插已在本事务内完成，此刻提交即原子落盘。
                    conn.commit()

                    # v2（Q3）：追加型窗口（v1 哨兵 → 占位空串）
                    write_fetch_state_v2(
                        source_db_path,
                        SOURCE,
                        report_id=df_id,
                        from_date="",
                        to_date="",
                        completed=1,
                        row_count=count,
                        last_data_date="",
                    )
                    total_inserted += count
                    logger.info("Stats NZ %s: done, %d rows", tname, count)

                except Exception as exc:
                    # replace（full_refresh 或 annual 增量）已开启 BEGIN IMMEDIATE：
                    # 回滚撤销 DROP/DELETE，保留旧数据（铁律）
                    if replace:
                        try:
                            conn.rollback()
                        except Exception:
                            pass
                    logger.error("Stats NZ %s: %s", df_id, exc)
                    total_errors += 1

    finally:
        try:
            _last = get_last_date(conn, "fetch_state_v2", "updated_at")
            record_fetch_meta(conn, "new_zealand", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        conn.close()

    logger.info(
        "Stats NZ fetch complete: inserted=%d, errors=%d",
        total_inserted,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


# ━━━ New Zealand Meat Board 周度出口屠宰 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NZMB_BASE = "https://www.nzmeatboard.org/the-industry/production-data"
NZMB_TABLE = "nz_weekly_slaughter"
# CSV 表头 → 库表列（库表列名为历史小写形式，保持兼容不重命名）
_NZMB_COL_MAP: dict[str, str] = {
    "Season": "season",
    "Week": "week",
    "Category": "category",
    "Type": "type",
    "Area": "area",
    "LastPeriod": "lastperiod",
    "ThisPeriod": "thisperiod",
    "PeriodChange": "periodchange",
    "LastCumulative": "lastcumulative",
    "ThisCumulative": "thiscumulative",
    "CumulativeChange": "cumulativechange",
}
_NZMB_COLUMNS: tuple[str, ...] = tuple(_NZMB_COL_MAP.values())
# 业务唯一键：一个统计周内 (类别, 畜种, 地区) 唯一
_NZMB_UNIQUE_COLS: tuple[str, ...] = ("season", "week", "category", "type", "area")
# 上游 period id 存在空洞（部分 id 返回 HTTP 500，如 409/411-415），
# 故不能按 week 线性推算 id，必须递减遍历探测；连续这么多个空洞后判定已到序列尾部。
_NZMB_MAX_CONSECUTIVE_GAPS = 12
# 单次回溯上限（周），防止首次冷启动无限回溯；一个屠宰季约 52 周。
_NZMB_MAX_BACKFILL = 60


async def _nzmb_fetch_csv(session: aiohttp.ClientSession, period_id: int) -> list[dict[str, str]] | None:
    """抓取指定 period id 的 CSV 并解析为行字典列表。

    Returns:
        解析出的行列表；该 period id 不存在（HTTP 500/404）返回 None。
    """
    url = f"{NZMB_BASE}/csv/{period_id}"
    try:
        async with session.get(url) as resp:
            if resp.status != 200:
                logger.debug("NZMB csv/%d: HTTP %d", period_id, resp.status)
                return None
            raw = await resp.read()
    except (aiohttp.ClientError, TimeoutError, asyncio.TimeoutError) as exc:
        logger.warning("NZMB csv/%d: %s", period_id, exc)
        return None

    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, str]] = []
    for raw_row in reader:
        mapped: dict[str, str] = {}
        for src, dst in _NZMB_COL_MAP.items():
            val = raw_row.get(src)
            mapped[dst] = "" if val is None else str(val).strip()
        # season/week 是唯一键核心，缺失则该行无法定位到统计周，丢弃（不写占位值）
        if not mapped["season"] or not mapped["week"]:
            continue
        rows.append(mapped)
    return rows


async def _nzmb_discover_latest_period(session: aiohttp.ClientSession) -> int | None:
    """从 production-data 主页解析当前最新 period id（Download CSV 链接）。"""
    try:
        async with session.get(NZMB_BASE) as resp:
            if resp.status != 200:
                logger.error("NZMB production-data page: HTTP %d", resp.status)
                return None
            html = await resp.text()
    except (aiohttp.ClientError, TimeoutError, asyncio.TimeoutError) as exc:
        logger.error("NZMB production-data page: %s", exc)
        return None

    ids = [int(m) for m in re.findall(r"/production-data/csv/(\d+)", html)]
    if ids:
        return max(ids)
    # 兜底：主页含 "Previous period" 链接 /production-data/period/{id}，最新 = 该 id + 1
    prev_ids = [int(m) for m in re.findall(r"/production-data/period/(\d+)", html)]
    if prev_ids:
        return max(prev_ids) + 1
    logger.error("NZMB: cannot discover latest period id from page")
    return None


def _nzmb_ensure_table(conn: sqlite3.Connection) -> None:
    """确保 nz_weekly_slaughter 表存在且具备业务唯一索引。

    历史表无 UNIQUE 约束 → INSERT OR IGNORE 完全失效会导致整批重复写入，
    故必须先建唯一索引。建索引前清理无业务含义的全空占位行（season 为空），
    否则重复的全空键会让 CREATE UNIQUE INDEX 失败。
    """
    conn.execute(f'CREATE TABLE IF NOT EXISTS "{NZMB_TABLE}" (' + ", ".join(f'"{c}" TEXT' for c in _NZMB_COLUMNS) + ")")
    existing = {r[1] for r in conn.execute(f'PRAGMA table_info("{NZMB_TABLE}")').fetchall()}
    for col in _NZMB_COLUMNS:
        if col not in existing:
            conn.execute(f'ALTER TABLE "{NZMB_TABLE}" ADD COLUMN "{col}" TEXT')

    idx_name = f"idx_{NZMB_TABLE}_unique"
    has_idx = conn.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name=?", (idx_name,)).fetchone()
    if has_idx:
        return

    deleted = conn.execute(f"DELETE FROM \"{NZMB_TABLE}\" WHERE season IS NULL OR TRIM(season) = ''").rowcount
    if deleted:
        logger.info("NZMB: removed %d blank placeholder rows before unique index", deleted)
    cols = ", ".join(f'"{c}"' for c in _NZMB_UNIQUE_COLS)
    conn.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS "{idx_name}" ON "{NZMB_TABLE}" ({cols})')
    conn.commit()


async def fetch_nz_weekly_slaughter(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 New Zealand Meat Board 拉取周度出口屠宰数据。

    策略：从主页发现最新 period id，向下递减遍历抓 CSV，命中库内已有统计周即停
    （full_refresh 时不早停，回溯至 _NZMB_MAX_BACKFILL 周）。
    period id 存在空洞（HTTP 500），连续 _NZMB_MAX_CONSECUTIVE_GAPS 个空洞判定到尾部。

    纯增量 upsert（INSERT OR IGNORE + 唯一索引），不做任何 DELETE / 整表刷新。

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    inserted = skipped = errors = 0

    try:
        _nzmb_ensure_table(conn)
        have_weeks: set[tuple[str, str]] = {
            (str(s), str(w)) for s, w in conn.execute(f'SELECT DISTINCT season, week FROM "{NZMB_TABLE}"').fetchall()
        }
        logger.info("NZMB: %d statistical weeks already in DB", len(have_weeks))

        timeout = aiohttp.ClientTimeout(total=90)
        headers = {"User-Agent": _BROWSER_UA, "Accept": "text/csv,text/html,*/*"}
        async with guarded_session(headers=headers, timeout=timeout) as session:
            latest = await _nzmb_discover_latest_period(session)
            if latest is None:
                return {"inserted": 0, "skipped": 0, "errors": 1}
            logger.info("NZMB: latest period id = %d", latest)

            gaps = 0
            fetched_weeks = 0
            pid = latest
            while pid > 0 and fetched_weeks < _NZMB_MAX_BACKFILL:
                rows = await _nzmb_fetch_csv(session, pid)
                if rows is None:
                    gaps += 1
                    if gaps >= _NZMB_MAX_CONSECUTIVE_GAPS:
                        logger.info("NZMB: %d consecutive gaps at pid=%d, stop", gaps, pid)
                        break
                    pid -= 1
                    continue
                gaps = 0
                fetched_weeks += 1

                key = (rows[0]["season"], rows[0]["week"])
                if key in have_weeks and not full_refresh:
                    logger.info("NZMB: reached existing week %s w%s, stop", key[0], key[1])
                    break

                placeholders = ", ".join("?" for _ in _NZMB_COLUMNS)
                quoted = ", ".join(f'"{c}"' for c in _NZMB_COLUMNS)
                sql = f'INSERT OR IGNORE INTO "{NZMB_TABLE}" ({quoted}) VALUES ({placeholders})'
                before = conn.total_changes
                conn.executemany(sql, [tuple(r[c] for c in _NZMB_COLUMNS) for r in rows])
                conn.commit()
                got = conn.total_changes - before
                inserted += got
                skipped += len(rows) - got
                logger.info(
                    "NZMB pid=%d %s w%s: inserted=%d skipped=%d",
                    pid,
                    key[0],
                    key[1],
                    got,
                    len(rows) - got,
                )
                have_weeks.add(key)
                pid -= 1

        try:
            record_fetch_meta(conn, SOURCE, last_date=None, row_count=inserted)
        except Exception as exc:  # noqa: BLE001
            logger.warning("NZMB record_fetch_meta failed (non-fatal): %s", exc, exc_info=True)
    except sqlite3.Error as exc:
        logger.exception("NZMB fetch DB error: %s", exc)
        errors += 1
    finally:
        conn.close()

    logger.info(
        "NZMB weekly slaughter complete: inserted=%d, skipped=%d, errors=%d",
        inserted,
        skipped,
        errors,
    )
    return {"inserted": inserted, "skipped": skipped, "errors": errors}


def _ensure_table(
    conn: sqlite3.Connection,
    table_name: str,
    columns: list[str],
    full_refresh: bool = False,
    source_db_path: str | None = None,
) -> None:
    """确保表存在，列 schema 正确。

    full_refresh 时 DROP 旧表重建（破坏性写前备份）。DROP 不在本函数内提交：
    必须与后续 INSERT 在同一事务内原子提交（由调用方 BEGIN IMMEDIATE + COMMIT/ROLLBACK），
    保证「清表后灌数失败」时旧数据原样保留。
    """
    if full_refresh:
        if source_db_path:
            backup_db(source_db_path, "nz_ensure_table_drop")
        conn.execute(f'DROP TABLE IF EXISTS "{table_name}"')
        # 不在此提交 —— DROP 与后续 INSERT 同事务，失败整体回滚

    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = [f'"{c}" TEXT' for c in columns[:-1]] + [f'"{columns[-1]}" REAL']
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    # 非 full_refresh 的新建表需要立即提交；full_refresh 时由调用方统一提交
    if not full_refresh:
        conn.commit()


def _batch_insert(conn: sqlite3.Connection, table: str, cols: list[str], rows: list[tuple]) -> None:
    """批量插入行。"""
    quoted = ", ".join(f'"{c}"' for c in cols)
    placeholders = ", ".join("?" for _ in cols)
    conn.executemany(
        f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
        rows,
    )
