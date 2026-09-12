"""澳大利亚 MLA (Meat & Livestock Australia) Statistics API v2 数据获取适配器。

数据来源：MLA Statistics API v2。
API 方式：REST JSON，无需 API Key。
端点路径：/report/{id}（v2），/indicator，/saleyard。

v2 变更：
- URL 路径从 /statistics/api/report/{id} 迁移到 /report/{id}
- 参数体系从按年分片改为按日期范围查询（fromDate/toDate）
- 响应结构包含分页（每页100行），字段 "total number rows" 和 "data"
- report2 保留 year 参数
- report6 从 skip 改为按 indicator 逐个拉取
"""

from __future__ import annotations

import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator
from datetime import date, datetime, timedelta
from typing import Any

import aiohttp

from backend.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    record_fetch_meta,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 常量
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SOURCE = "australia_mla"
BASE_URL = "https://api-mlastatistics.mla.com.au"
DELAY = 1.5  # 请求间隔（避免限流）
MAX_RETRIES = 3


def _safe_identifier(name: Any, *, fallback: str = "col") -> str:
    """净化 SQL 标识符（列名/表名）：剔除注入字符 + 白名单校验，非法回退 fallback。

    与 base_collector._safe_identifier 等价实现（审计 #21）：动态建表/插入路径
    必须走白名单，禁止把上游列名直接拼进 CREATE TABLE / INSERT。
    """

    cleaned = str(name).replace('"', "").replace(";", "").replace("'", "").replace("`", "")
    cleaned = cleaned.strip()
    if not cleaned:
        return fallback
    if cleaned[0].isalpha() or cleaned[0] == "_":
        if all(c.isalnum() or c == "_" for c in cleaned):
            return cleaned
    return fallback


def _safe_table_name(name: Any) -> str:
    """净化表名并做白名单校验，非法直接抛错。"""

    cleaned = str(name).replace('"', "").replace(";", "").replace("'", "").replace("`", "")
    cleaned = cleaned.strip()
    if cleaned and (cleaned[0].isalpha() or cleaned[0] == "_") and all(c.isalnum() or c == "_" for c in cleaned):
        return cleaned
    raise ValueError(f"Invalid table name: {name!r}")


START_DATE = "2015-01-01"

# MLA API 对 toDate 有边界校验（审计 #23 实测）：
#   - report 5 / 6：toDate 必须 < today，否则 500
#     "Please provide date range before today!"
#   - report 10：toDate 必须 <= today-7，否则 500
#     "Please provide date range 7 days before today!"
# 统一把窗口末端回退 8 天以满足最严格约束；窗口随日期推进，滞后天数会被后续增量补齐。
TO_DATE_LAG_DAYS = 8

# 各 report 表的业务唯一键：建表时附加 UNIQUE，写入时作为 UPSERT 冲突目标。
# 审计 #29：mla_report6_indicators_by_saleyard 建表时无唯一约束，_batch_insert
# 的 INSERT OR IGNORE 因此完全失效（无冲突可忽略），重复写入累计 826 万行——
# 全列 DISTINCT 后仅 1,313,730 行，膨胀 6.3x，是 cattle_mla.db 涨到 848MB
# 的主因，也是本次全量采集写满磁盘的重要推手。
REPORT_UNIQUE_KEYS: dict[str, tuple[str, ...]] = {
    # 各 v1 表业务唯一键：建表时附加 UNIQUE，写入时作为 UPSERT 冲突目标。
    # 审计 #29：mla_report6_indicators_by_saleyard 建表时无唯一约束，_batch_insert
    # 的 INSERT OR IGNORE 因此完全失效（无冲突可忽略），重复写入累计 826 万行——
    # 全列 DISTINCT 后仅 1,313,730 行，膨胀 6.3x，是 cattle_mla.db 涨到 848MB
    # 的主因，也是本次全量采集写满磁盘的重要推手。
    "mla_report6_indicators_by_saleyard": (
        "calendar_date",
        "species_id",
        "saleyard_id",
        "indicator_id",
    ),
    # 2026-09-03：适配器写回 v1 表后，其余 v1 表同样需要唯一键，
    # 否则全量重采/窗口重叠会整批重复插入（v1 表此前无约束）。
    "mla_report1_exports": ("result_date", "country_desc", "meat_type_group_desc"),
    "mla_report3_slaughter_prod": ("report_date", "report_type", "category", "location_id"),
    "mla_report4_yardings": ("report_date", "category_desc", "state_id", "saleyard_id", "tranx_type_id"),
    "mla_report5_indicators_by_indicator": ("calendar_date", "species_id", "indicator_id"),
    "mla_report7_global_cattle": ("indicator_date", "species_id", "country_code", "indicator_desc"),
    "mla_report8_us_domestic": ("indicator_name", "indicator_date"),
    "mla_report9_us_import": ("indicator_name", "indicator_date"),
    "mla_report10_nlrs_slaughter": ("result_date", "contributor_state_id", "species_id"),
}

# v2 report 名 → v1 目标表名（mla_ 前缀）。
# 采集器 _TABLES / 仓库 / 新鲜度扫描 / 前端均以 mla_ 前缀 v1 表为权威数据源，
# 适配器必须写回 v1 表，否则 v1 表停更、前端展示滞后（2026-09-03 修复）。
REPORT_V1_TABLE: dict[str, str] = {
    "report1_exports": "mla_report1_exports",
    "report3_slaughter_prod": "mla_report3_slaughter_prod",
    "report4_saleyard_arrivals": "mla_report4_yardings",
    "report5_indicator_prices": "mla_report5_indicators_by_indicator",
    "report6_prices_by_market": "mla_report6_indicators_by_saleyard",
    "report7_global_prices": "mla_report7_global_cattle",
    "report8_us_domestic": "mla_report8_us_domestic",
    "report9_us_import": "mla_report9_us_import",
    "report10_nlrs_slaughter": "mla_report10_nlrs_slaughter",
}

# v2 API 返回列 → v1 表列名重映射（仅列名不一致的 report）。
# report4：API 返回 result_date，v1 表 mla_report4_yardings 用 report_date。
REPORT_COL_REMAP: dict[str, dict[str, str]] = {
    "report4_saleyard_arrivals": {"result_date": "report_date"},
}

# 澳大利亚州列表
STATES = ["NSW", "SA", "VIC", "QLD", "WA", "TAS"]

# 各 report 需要的枚举值
REPORT2_CATEGORIES = ["Cattle", "Sheep", "Goats", "Pigs"]
REPORT4_CATEGORIES = ["Cattle", "Sheep", "Goats", "Pigs"]
REPORT7_COUNTRIES = ["AUS", "USA"]
REPORT10_SPECIES = ["Cattle", "Sheep"]

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Report 配置（v2）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

REPORTS_V2 = [
    {
        "id": 1,
        "name": "report1_exports",
        "desc": "红肉出口",
        "param_mode": "date_range",
        "date_field": "result_date",
    },
    {
        "id": 2,
        "name": "report2_herd",
        "desc": "畜群存栏",
        "param_mode": "year_state",
        "date_field": "financial_year",
    },
    {
        "id": 3,
        "name": "report3_slaughter_prod",
        "desc": "屠宰与产量",
        "param_mode": "date_range",
        "date_field": "report_date",
    },
    {
        "id": 4,
        "name": "report4_saleyard_arrivals",
        "desc": "交易市场到货",
        "param_mode": "date_range_category",
        "date_field": "report_date",
    },
    {
        "id": 5,
        "name": "report5_indicator_prices",
        "desc": "指标价格-按指标",
        "param_mode": "date_range_indicator",
        "date_field": "calendar_date",
    },
    {
        "id": 6,
        "name": "report6_prices_by_market",
        "desc": "指标价格-按市场",
        "param_mode": "indicator_saleyard",
        "date_field": "calendar_date",
    },
    {
        "id": 7,
        "name": "report7_global_prices",
        "desc": "全球牛价(AUS/USA)",
        "param_mode": "date_range_country",
        "date_field": "indicator_date",
    },
    {
        "id": 8,
        "name": "report8_us_domestic",
        "desc": "美国国内牛价",
        "param_mode": "date_range",
        "date_field": "indicator_date",
    },
    {
        "id": 9,
        "name": "report9_us_import",
        "desc": "美国进口肉价",
        "param_mode": "date_range",
        "date_field": "indicator_date",
    },
    {
        "id": 10,
        "name": "report10_nlrs_slaughter",
        "desc": "NLRS屠宰",
        "param_mode": "date_range_state_species",
        "date_field": "result_date",
    },
]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 主入口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_australia_mla(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 MLA Statistics API v2 拉取全部数据并写入源 DB。

    按日期范围查询并分页获取，增量模式通过 fetch_state_v2 表跳过已完成窗口。

    Args:
        source_db_path: 源 DB 路径（cattle_australia.db，已并入）

    Returns:
        {"inserted": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    _migrate_fetch_state(conn)
    _ensure_mla_tables(conn)
    _migrate_report_unique_keys(conn, source_db_path)

    today_str = (date.today() - timedelta(days=TO_DATE_LAG_DAYS)).isoformat()
    timeout = aiohttp.ClientTimeout(total=120)

    try:
        async with guarded_session(timeout=timeout) as session:
            # 先拉取元数据（indicators、saleyards、reports_index）
            await _fetch_metadata(session, conn, source_db_path)

            for report in REPORTS_V2:
                report_id = report["id"]
                report_name = report["name"]
                report_desc = report["desc"]
                param_mode = report["param_mode"]
                date_field = report["date_field"]

                logger.info("MLA v2 report %d: %s (mode=%s)", report_id, report_desc, param_mode)

                from_date, to_date = _resolve_date_window(conn, report_id, param_mode, today_str)

                if from_date > to_date:
                    logger.info(
                        "MLA v2 report %d: no new data (from=%s > to=%s), skip",
                        report_id,
                        from_date,
                        to_date,
                    )
                    continue

                agg_last_date: str | None = None
                async for params, label in _iter_report_params(report, conn, from_date, to_date, session):
                    result = await _fetch_report_pages(
                        session,
                        conn,
                        report_id,
                        report_name,
                        params,
                        label,
                        date_field,
                    )
                    total_inserted += result["inserted"]
                    total_errors += result["errors"]
                    # 聚合 last_data_date（跨所有 param 组合取最大值）
                    if result.get("last_data_date"):
                        if agg_last_date is None or result["last_data_date"] > agg_last_date:
                            agg_last_date = result["last_data_date"]

                # 所有 param 组合完成后，写入一条聚合 fetch_state（用于 _resolve_date_window 增量边界）
                _write_fetch_state_aggregated(
                    conn,
                    report_id,
                    from_date,
                    to_date,
                    total_inserted,
                    total_errors,
                    agg_last_date,
                )

    finally:
        try:
            # australia_mla 整体新鲜度 = 各 report 切片 last_data_date 的最大值
            # （来源 fetch_state_v2，由本适配器自身维护）。
            # 历史写法：get_last_date(conn, "mla_report10_nlrs_slaughter", "date") —
            # 但该表日期列名为 result_date，"date" 列缺失时被 SQLite 当作字符串
            # 字面量，MAX("date") 直接返回字面量 'date'，污染 _fetch_state.last_date。
            # 改为读取 v2 切片最大值（当前为 2026-08-29），自洽且对单表列名变更免疫。
            cur = conn.execute(
                "SELECT MAX(last_data_date) FROM fetch_state_v2 "
                "WHERE source='australia_mla' AND completed=1 AND last_data_date IS NOT NULL"
            )
            row = cur.fetchone()
            _last = row[0] if row and row[0] else None
            record_fetch_meta(conn, "australia_mla", last_date=_last, row_count=total_inserted)
        except Exception as _e:
            logger.warning(
                "Swallowed exception (non-fatal, observability added): %s",
                _e,
                exc_info=True,
            )
        conn.close()

    logger.info("MLA v2 fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库迁移
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _migrate_fetch_state(conn: sqlite3.Connection) -> None:
    """迁移 fetch_state 表：旧表改名备份，创建新表 fetch_state_v2。

    Args:
        conn: SQLite 连接
    """
    # 检查 v2 表是否已存在
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state_v2'")
    if cur.fetchone():
        logger.info("fetch_state_v2 already exists, skip migration")
        return

    # 检查旧表是否存在，存在则重命名
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fetch_state'")
    if cur.fetchone():
        logger.info("Renaming fetch_state to fetch_state_v1_backup")
        conn.execute("ALTER TABLE fetch_state RENAME TO fetch_state_v1_backup")
        conn.commit()

    # 创建 v2 表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state_v2 (
            source      TEXT NOT NULL DEFAULT 'australia_mla',
            report_id   INTEGER NOT NULL,
            from_date   TEXT,
            to_date     TEXT,
            completed   INTEGER DEFAULT 0,
            row_count   INTEGER DEFAULT 0,
            last_data_date TEXT,
            updated_at  TEXT,
            PRIMARY KEY (source, report_id, from_date, to_date)
        )
    """)
    conn.commit()
    logger.info("fetch_state_v2 created")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 日期窗口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _resolve_date_window(
    conn: sqlite3.Connection,
    report_id: int,
    param_mode: str,
    today_str: str,
) -> tuple[str, str]:
    """根据增量状态解析日期窗口。

    - 无历史记录：返回 (START_DATE, today_str) 首次全量
    - 有历史记录：返回 (last_data_date + 1 day, today_str) 增量
    - year_state 模式（report2）：永远返回 (START_DATE, today_str)，不参与日期增量

    Args:
        conn: SQLite 连接
        report_id: report ID
        param_mode: 参数模式
        today_str: 今天的 ISO 日期字符串

    Returns:
        (from_date, to_date) 元组
    """
    if param_mode == "year_state":
        return (START_DATE, today_str)

    cur = conn.execute(
        "SELECT MAX(last_data_date) FROM fetch_state_v2 "
        "WHERE report_id=? AND completed=1 AND last_data_date IS NOT NULL",
        (report_id,),
    )
    row = cur.fetchone()
    last_date = row[0] if row and row[0] else None

    if last_date is None:
        logger.info("MLA v2 report %d: no prior data, full fetch from %s", report_id, START_DATE)
        return (START_DATE, today_str)

    # 从最后日期 + 1 天开始增量
    try:
        last_dt = datetime.strptime(last_date, "%Y-%m-%d")
        next_dt = last_dt + timedelta(days=1)
        from_date = next_dt.strftime("%Y-%m-%d")
    except ValueError:
        logger.warning("MLA v2 report %d: invalid last_data_date=%r, fallback to full", report_id, last_date)
        return (START_DATE, today_str)

    logger.info(
        "MLA v2 report %d: incremental fetch from %s to %s",
        report_id,
        from_date,
        today_str,
    )
    return (from_date, today_str)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 参数迭代器
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _iter_report_params(
    report_config: dict,
    conn: sqlite3.Connection,
    from_date: str,
    to_date: str,
    session: aiohttp.ClientSession,
) -> AsyncIterator[tuple[dict, str]]:
    """根据 param_mode 生成 (params_dict, label) 元组的异步迭代器。

    Args:
        report_config: report 配置字典
        conn: SQLite 连接
        from_date: 起始日期
        to_date: 结束日期
        session: aiohttp 会话（用于 indicator 列表拉取）

    Yields:
        (params_dict, label) 元组
    """
    report_id = report_config["id"]
    param_mode = report_config["param_mode"]

    if param_mode == "date_range":
        # report 1, 3, 8, 9: 只用 fromDate/toDate
        yield ({"fromDate": from_date, "toDate": to_date}, f"fromDate={from_date}")

    elif param_mode == "date_range_category":
        # report 4: category 必填 + fromDate/toDate 可选
        for category in REPORT4_CATEGORIES:
            yield (
                {"category": category, "fromDate": from_date, "toDate": to_date},
                f"cat={category}",
            )

    elif param_mode == "date_range_indicator":
        # report 5: indicatorID 必填 + fromDate/toDate 可选
        indicator_ids = await _get_indicator_ids(conn, session)
        for ind_id in indicator_ids:
            yield (
                {"indicatorID": str(ind_id), "fromDate": from_date, "toDate": to_date},
                f"ind={ind_id}",
            )

    elif param_mode == "date_range_country":
        # report 7: countryID 必填 + fromDate/toDate 可选
        for country in REPORT7_COUNTRIES:
            yield (
                {"countryID": country, "fromDate": from_date, "toDate": to_date},
                f"ctry={country}",
            )

    elif param_mode == "date_range_state_species":
        # report 10: stateID 必填 + species 必填 + fromDate/toDate 可选
        for state in STATES:
            for species in REPORT10_SPECIES:
                yield (
                    {"stateID": state, "species": species, "fromDate": from_date, "toDate": to_date},
                    f"{state}_{species}",
                )

    elif param_mode == "year_state":
        # report 2: 仍用 year+stateID（不参与日期增量）
        current_year = date.today().year
        for year in range(2015, current_year + 1):
            for state in STATES:
                yield (
                    {"year": year, "stateID": state},
                    f"y{year}_{state}",
                )

    elif param_mode == "indicator_saleyard":
        # report 6: indicatorID 必填 + fromDate/toDate 可选
        indicator_ids = await _get_indicator_ids(conn, session)
        for ind_id in indicator_ids:
            yield (
                {"indicatorID": str(ind_id), "fromDate": from_date, "toDate": to_date},
                f"ind={ind_id}",
            )

    else:
        logger.warning("MLA v2 report %d: unknown param_mode=%r", report_id, param_mode)


async def _get_indicator_ids(
    conn: sqlite3.Connection,
    session: aiohttp.ClientSession,
) -> list[int]:
    """从 indicators 表读取 indicator_id 列表；表为空则从 API 拉取。

    Args:
        conn: SQLite 连接
        session: aiohttp 会话

    Returns:
        indicator_id 整数列表
    """
    # 优先读 mla_indicators（v1 遗留），兼容 indicators（v2 新建）
    cur = conn.execute("SELECT indicator_id FROM mla_indicators ORDER BY indicator_id")
    rows = cur.fetchall()
    if not rows:
        cur = conn.execute("SELECT indicator_id FROM indicators ORDER BY indicator_id")
        rows = cur.fetchall()
    if rows:
        return [int(r[0]) for r in rows]

    # 表为空，从 API 拉取
    logger.info("indicators table empty, fetching from API")
    url = f"{BASE_URL}/indicator"
    try:
        async with session.get(url) as resp:
            if resp.status == 200:
                raw = await resp.json()
                if isinstance(raw, dict) and "data" in raw:
                    records: list[dict[str, Any]] = raw["data"]
                elif isinstance(raw, list):
                    records = raw
                else:
                    records = []
                if records:
                    _insert_report_data(conn, "indicators", records)
                    conn.commit()
                    return [int(row.get("indicator_id", 0)) for row in records]
            else:
                logger.warning("Failed to fetch indicators: HTTP %d", resp.status)
    except Exception as exc:
        logger.error("Failed to fetch indicators: %s", exc)

    return []


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 核心分页函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_report_pages(
    session: aiohttp.ClientSession,
    conn: sqlite3.Connection,
    report_id: int,
    report_name: str,
    params: dict,
    label: str,
    date_field: str,
) -> dict:
    """分页拉取单个参数组合的全部数据。

    每页100行，循环翻页直到数据不足一页或达到 total_rows。

    Args:
        session: aiohttp 会话
        conn: SQLite 连接
        report_id: report ID
        report_name: report 表名
        params: 查询参数字典（不含 page）
        label: 日志标签
        date_field: 响应数据中日期字段名

    Returns:
        {"inserted": int, "errors": int, "last_data_date": str|None}
    """
    page = 1
    total_inserted = 0
    errors = 0
    all_data: list[dict[str, Any]] = []

    url = f"{BASE_URL}/report/{report_id}"

    while True:
        params_with_page: dict[str, Any] = {**params, "page": page}

        # 分页级别重试（处理 HTTP 504/502/503 等临时错误，Cody 审查 #8）
        response: dict[str, Any] | None = None
        for retry_attempt in range(MAX_RETRIES + 1):
            try:
                async with session.get(url, params=params_with_page) as resp:
                    if resp.status == 200:
                        response = await resp.json()
                        break
                    elif resp.status in (502, 503, 504):
                        if retry_attempt < MAX_RETRIES:
                            wait = 2**retry_attempt
                            logger.warning(
                                "MLA v2 r%d %s page=%d: HTTP %d, retry %d/%d in %ds",
                                report_id,
                                label,
                                page,
                                resp.status,
                                retry_attempt + 1,
                                MAX_RETRIES,
                                wait,
                            )
                            await asyncio.sleep(wait)
                            continue
                    # 非临时错误或重试耗尽
                    logger.warning(
                        "MLA v2 r%d %s page=%d: HTTP %d",
                        report_id,
                        label,
                        page,
                        resp.status,
                    )
                    errors += 1
                    break
            except aiohttp.ClientError as exc:
                if retry_attempt < MAX_RETRIES:
                    wait = 2**retry_attempt
                    logger.warning(
                        "MLA v2 r%d %s page=%d: network error, retry %d/%d in %ds: %s",
                        report_id,
                        label,
                        page,
                        retry_attempt + 1,
                        MAX_RETRIES,
                        wait,
                        exc,
                    )
                    await asyncio.sleep(wait)
                    continue
                logger.error("MLA v2 r%d %s page=%d: network error: %s", report_id, label, page, exc)
                errors += 1
                break
            except Exception as exc:
                logger.error("MLA v2 r%d %s page=%d: %s", report_id, label, page, exc)
                errors += 1
                break

        # 重试耗尽或非 200 且非临时错误
        if response is None:
            break

        data: list[dict[str, Any]] = response.get("data", [])
        total_rows: int = response.get("total number rows", 0)

        if not data:
            break

        # 列名重映射（v2 API → v1 表），再写入 v1 目标表（前端/扫描权威表）
        remap = REPORT_COL_REMAP.get(report_name, {})
        if remap:
            data = [{remap.get(k, k): v for k, v in row.items()} for row in data]
        table = REPORT_V1_TABLE.get(report_name, report_name)
        count = _insert_report_data(conn, table, data)
        total_inserted += count
        all_data.extend(data)

        logger.debug(
            "MLA v2 r%d %s page=%d: %d rows (total_rows=%d)",
            report_id,
            label,
            page,
            len(data),
            total_rows,
        )

        # 判断是否拉完
        if len(data) < 100 or page * 100 >= total_rows:
            break

        page += 1
        await asyncio.sleep(DELAY)

    # 计算 last_data_date
    last_data_date: str | None = None
    for row in all_data:
        val = row.get(date_field)
        if val is not None and str(val).strip():
            val_str = str(val).strip()
            if last_data_date is None or val_str > last_data_date:
                last_data_date = val_str

    # fetch_state 由调用方聚合写入（多参数 report 需合并所有 param 组合结果后统一记录）
    return {"inserted": total_inserted, "errors": errors, "last_data_date": last_data_date}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 元数据拉取
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_metadata(
    session: aiohttp.ClientSession,
    conn: sqlite3.Connection,
    source_db_path: str,
) -> None:
    """拉取辅助元数据端点：indicators、saleyards、reports_index。

    Args:
        session: aiohttp 会话
        conn: SQLite 连接
        source_db_path: 源 DB 路径（cattle_australia.db，已并入），用于破坏性写入前备份
    """
    metadata_endpoints = [
        ("/indicator", "mla_indicators"),
        ("/saleyard", "mla_saleyards"),
        ("/report", "mla_reports_index"),
    ]

    for endpoint, table in metadata_endpoints:
        url = f"{BASE_URL}{endpoint}"
        try:
            async with session.get(url) as resp:
                if resp.status == 200:
                    raw = await resp.json()
                    # API 返回 {\"message\": ..., \"data\": [...]} 格式，提取 data 数组
                    if isinstance(raw, dict) and "data" in raw:
                        records: list[dict[str, Any]] = raw["data"]
                    elif isinstance(raw, list):
                        records = raw
                    else:
                        records = []
                    if records:
                        # 对于 reports_index，把嵌套的 parameter 序列化为 JSON 字符串
                        if table == "reports_index":
                            import json as _json

                            for rec in records:
                                if "parameter" in rec and rec["parameter"] is not None:
                                    rec["parameter"] = _json.dumps(rec["parameter"])
                        # 先确保表结构存在（_insert_report_data 会动态建表）
                        sample = records[0]
                        cols = list(sample.keys())
                        _ensure_table_dynamic(conn, table, cols, sample)
                        # 使用 BEGIN IMMEDIATE 事务包裹 DELETE + INSERT，防止并发锁冲突
                        backup_db(source_db_path, "mla_metadata_delete_insert")
                        conn.execute("BEGIN IMMEDIATE")
                        try:
                            conn.execute(f'DELETE FROM "{table}"')  # nosec: table from hardcoded endpoint map
                            _insert_report_data(conn, table, records)
                            conn.commit()
                        except Exception:
                            conn.rollback()
                            raise
                        logger.info("MLA v2 metadata %s: %d rows", table, len(records))
                else:
                    logger.warning("MLA v2 metadata %s: HTTP %d", endpoint, resp.status)
        except Exception as exc:
            logger.error("MLA v2 metadata %s: %s", endpoint, exc)

        await asyncio.sleep(DELAY)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据写入（保持与旧版兼容）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_report_data(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """将 MLA API 返回的行写入 SQLite 表。

    自动建表（基于第一行结构），批量 INSERT。

    Args:
        conn: SQLite 连接
        table: 目标表名
        rows: 数据行列表

    Returns:
        实际写入的行数
    """
    if not rows:
        return 0

    sample = rows[0]
    cols = list(sample.keys())
    _ensure_table_dynamic(conn, table, cols, sample)

    count = 0
    batch: list[tuple] = []
    for row in rows:
        values = tuple(row.get(c) for c in cols)
        batch.append(values)
        count += 1

        if len(batch) >= 1000:
            _batch_insert(conn, table, cols, batch)
            batch.clear()

    if batch:
        _batch_insert(conn, table, cols, batch)

    return count


def _ensure_mla_tables(conn: sqlite3.Connection) -> None:
    """确保 MLA 元数据表存在。"""
    # 审计 #21：如果 reports_index 结构陈旧（缺少 parameter 列），则重建。
    # 审计 #29：探测方式由 `SELECT parameter ...` + except Exception 改为
    # PRAGMA table_info——后者对不存在的表返回空而不抛异常，且不会被
    # 磁盘 I/O 错误、database is locked 等非 schema 故障误触发 DROP。
    existing_cols = [row[1] for row in conn.execute("PRAGMA table_info(reports_index)")]
    if existing_cols and "parameter" not in existing_cols:
        logger.info("reports_index schema outdated %s, dropping to rebuild", existing_cols)
        conn.execute("DROP TABLE IF EXISTS reports_index")

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS reports_index (
            name TEXT, endpoint TEXT, source TEXT, parameter TEXT
        );
        CREATE TABLE IF NOT EXISTS saleyards (
            saleyard_id TEXT PRIMARY KEY, saleyard_desc TEXT,
            state_id TEXT, nrmr_desc TEXT
        );
        CREATE TABLE IF NOT EXISTS indicators (
            indicator_id INTEGER PRIMARY KEY, indicator_desc TEXT,
            species_id TEXT, indicator_units TEXT
        );
        -- v1 元数据表（mla_ 前缀）：采集器 _TABLES / 仓库 / 前端读取的权威表，
        -- 与 v2 无前缀表并存，_fetch_metadata 现写入 v1 表。
        CREATE TABLE IF NOT EXISTS mla_reports_index (
            name TEXT, endpoint TEXT, source TEXT, parameter TEXT
        );
        CREATE TABLE IF NOT EXISTS mla_saleyards (
            saleyard_id TEXT PRIMARY KEY, saleyard_desc TEXT,
            state_id TEXT, nrmr_desc TEXT
        );
        CREATE TABLE IF NOT EXISTS mla_indicators (
            indicator_id INTEGER PRIMARY KEY, indicator_desc TEXT,
            species_id TEXT, indicator_units TEXT
        );
        -- v2.2 曾规划 mla_saleyard_prices（拍卖市场价格明细），但从未有任何写路径
        -- 接入（2026-08-29 确认全仓仅此 DDL + collector/repository 登记，0 消费方；
        -- 同类数据已由 mla_report6_indicators_by_saleyard 承载）→ 废弃移除。
    """)


def _migrate_report_unique_keys(conn: sqlite3.Connection, source_db_path: str) -> None:
    """为已存在的 report 表补齐业务唯一键，并顺带去重清理历史重复行。

    审计 #29：report6 建表时没有 UNIQUE，存量库里已累积 826 万行重复数据；
    而 _ensure_table_dynamic 对已存在的表直接 return、不会补约束，
    因此存量库必须一次性迁移：

        备份 → 建带 UNIQUE 的新表 → INSERT OR IGNORE 回填（靠约束自动去重）
        → DROP 旧表 → RENAME 新表 → 重建索引

    Args:
        conn: SQLite 连接
        source_db_path: 数据库路径（迁移前备份用）
    """
    for table, keys in REPORT_UNIQUE_KEYS.items():
        safe_table = _safe_table_name(table)
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
            (safe_table,),
        ).fetchone()
        if row is None:
            continue  # 表尚不存在，建表时自然带上 UNIQUE
        if "UNIQUE(" in (row[0] or "").upper().replace(" ", ""):
            continue  # 已有唯一约束

        info = list(conn.execute(f'PRAGMA table_info("{safe_table}")'))
        cols = [r[1] for r in info]
        missing = [k for k in keys if k not in cols]
        if missing:
            logger.warning("MLA migrate %s: 缺唯一键列 %s，跳过", safe_table, missing)
            continue

        indexes = list(
            conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name=? AND sql IS NOT NULL",
                (safe_table,),
            )
        )

        before = conn.execute(f'SELECT COUNT(*) FROM "{safe_table}"').fetchone()[0]
        logger.info("MLA migrate %s: 补齐唯一键 %s，迁移前 %d 行", safe_table, keys, before)
        # 铁律：破坏性写入前必须备份成功。backup_db 失败时返回 None
        # （磁盘满等场景），此时必须中止而不是继续 DROP。
        backup_dest = backup_db(source_db_path, f"mla_{safe_table}_unique_migration")
        if backup_dest is None:
            logger.error("MLA migrate %s: 备份失败，中止迁移", safe_table)
            continue

        safe_tmp = _safe_table_name(f"{safe_table}__uniq_new")
        conn.execute(f'DROP TABLE IF EXISTS "{safe_tmp}"')

        col_defs = [f'"{_safe_identifier(r[1])}" {r[2] or "TEXT"}' for r in info]
        safe_keys = [_safe_identifier(k) for k in keys]
        col_defs.append(f"UNIQUE({', '.join(safe_keys)})")
        col_defs_sql = ", ".join(col_defs)
        conn.execute(f'CREATE TABLE "{safe_tmp}" ({col_defs_sql})')

        col_list = ", ".join(f'"{_safe_identifier(c)}"' for c in cols)
        conn.execute(f'INSERT OR IGNORE INTO "{safe_tmp}" ({col_list}) SELECT {col_list} FROM "{safe_table}"')
        conn.execute(f'DROP TABLE "{safe_table}"')
        conn.execute(f'ALTER TABLE "{safe_tmp}" RENAME TO "{safe_table}"')
        for (idx_sql,) in indexes:
            conn.execute(idx_sql)  # RENAME 后表名已恢复，原索引 SQL 可直接执行
        conn.commit()

        after = conn.execute(f'SELECT COUNT(*) FROM "{safe_table}"').fetchone()[0]
        logger.info(
            "MLA migrate %s: 完成 %d → %d 行（去重 %d 行）",
            safe_table,
            before,
            after,
            before - after,
        )


def _ensure_table_dynamic(
    conn: sqlite3.Connection,
    table_name: str,
    cols: list[str],
    sample: dict,
) -> None:
    """基于样本数据动态建表。

    Args:
        conn: SQLite 连接
        table_name: 表名
        cols: 列名列表
        sample: 样本行（用于推断列类型）
    """
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    # 审计 #21：动态建表列名白名单净化（与 _batch_insert 一致）
    safe_table = _safe_table_name(table_name)
    safe_cols = [_safe_identifier(c) for c in cols]
    col_defs = []
    for c, raw in zip(safe_cols, cols, strict=False):
        val = sample.get(raw) if raw in sample else sample.get(c)
        if isinstance(val, (int, float)):
            col_defs.append(f'"{c}" REAL')
        else:
            col_defs.append(f'"{c}" TEXT')

    # 审计 #29：命中 REPORT_UNIQUE_KEYS 的表附加业务唯一键。
    # 没有它，_batch_insert 的 OR IGNORE / ON CONFLICT 就无从判断冲突，
    # 每次采集都会整批重复插入（report6 已因此累积 826 万行）。
    unique_keys = REPORT_UNIQUE_KEYS.get(table_name)
    if unique_keys:
        safe_keys = [_safe_identifier(k) for k in unique_keys]
        col_defs.append(f"UNIQUE({', '.join(safe_keys)})")

    create_sql = f'CREATE TABLE IF NOT EXISTS "{safe_table}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _batch_insert(
    conn: sqlite3.Connection,
    table: str,
    cols: list[str],
    rows: list[tuple],
) -> None:
    """批量插入数据行。

    Args:
        conn: SQLite 连接
        table: 目标表名
        cols: 列名列表
        rows: 值元组列表
    """
    # 审计 #21：插入列名白名单净化（与 _ensure_table_dynamic 一致）
    safe_cols = [_safe_identifier(c) for c in cols]
    placeholders = ", ".join("?" for _ in safe_cols)
    safe_table = _safe_table_name(table)
    quoted = ", ".join(f'"{c}"' for c in safe_cols)

    sql = f'INSERT OR IGNORE INTO "{safe_table}" ({quoted}) VALUES ({placeholders})'
    unique_keys = REPORT_UNIQUE_KEYS.get(table)
    if unique_keys:
        safe_keys = [_safe_identifier(k) for k in unique_keys]
        updates = ", ".join(f'"{c}"=excluded."{c}"' for c in safe_cols if c not in safe_keys)
        if updates:
            # 审计 #29：有业务唯一键的表走 UPSERT——上游修订历史值时应覆盖旧值，
            # 而不是像 OR IGNORE 那样把修订后的新数据静默丢掉。
            conflict_target = ", ".join(safe_keys)
            sql = (
                f'INSERT INTO "{safe_table}" ({quoted}) VALUES ({placeholders}) '
                f"ON CONFLICT({conflict_target}) DO UPDATE SET {updates}"
            )

    conn.executemany(sql, rows)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# fetch_state_v2 聚合写入（多参数 report 修复）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _write_fetch_state_aggregated(
    conn: sqlite3.Connection,
    report_id: int,
    from_date: str,
    to_date: str,
    total_inserted: int,
    total_errors: int,
    last_data_date: str | None,
) -> None:
    """聚合写入 fetch_state_v2（所有 param 组合结果合并为一条记录）。

    修复 Bug #3：多参数 report（report5/6/10）的 fetch_state 不再被后续
    组合互相覆盖。last_data_date 取所有组合中的最大值。
    """
    completed = 1 if (total_errors == 0) else 0
    conn.execute(
        "INSERT OR REPLACE INTO fetch_state_v2 "
        "(source, report_id, from_date, to_date, completed, row_count, last_data_date, updated_at) "
        "VALUES (?,?,?,?,?,?,?,datetime('now'))",
        (SOURCE, report_id, from_date, to_date, completed, total_inserted, last_data_date),
    )
    conn.commit()
