"""MARS (My Market News API) 数据下载适配器。

数据来源：USDA AMS MARS API
- v3.1 Public: https://marsapi.ams.usda.gov/services/v3.1/public/ (无需 API Key)
- v1.2 Authenticated: https://marsapi.ams.usda.gov/services/v1.2/ (需要 API Key)

拉取 8 个 Slug（v2.1 从 4 个扩展到 8 个）：
- ams_2454: Boxed Beef Cutout (箱装牛肉切块价格)
- ams_2455: National Weekly Boxed Beef Cutout & Boxed Beef Cuts (按切块细分: Chuck/Round/Loin/Rib + Choice/Select)
- ams_2907: Feeder Cattle Auction (育肥牛拍卖价格)
- ams_2458: National Weekly Feeder & Stocker Cattle Summary (按体重段育肥牛)
- ams_2449: Weekly Slaughter (周度屠宰)
- ams_2495: National Weekly Direct Slaughter Cattle (直接屠宰牛交易)
- ams_2494: Feedlot Cost (育肥成本)
- ams_2460: National Daily Cattle & Beef Summary (每日活牛交易汇总)

写入 cattle_usa.db 的 mars_boxed_beef / mars_feeder_cattle /
mars_weekly_slaughter / mars_feedlot_cost + mars_direct_slaughter / mars_daily_summary。

环境变量（可选）：
- MARS_API_KEY: MARS API v1.2 密钥（不设置则仅使用 public v3.1 + ERS fallback）

数据源策略（优先级从高到低）：
1. MARS API v1.2 (需要 MARS_API_KEY) — 结构化 JSON 数据
2. MARS API v3.1 public — 报告元数据（仅列表，无结构化数据）
3. ERS XLSX fallback — 历史批发/活畜价格（2000-至今月度数据）

迁移模式：遵循现有 adapter 的函数式模式。
"""

from __future__ import annotations

import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# ━━━ MARS API 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# v1.2 (需要 API Key)
MARS_BASE_URL_V1: str = "https://mymarketnews.ams.usda.gov/api/v1"

# v3.1 public (无需 API Key)
MARS_PUBLIC_BASE_URL: str = "https://marsapi.ams.usda.gov/services/v3.1/public"

MARS_SLUGS: list[dict[str, str]] = [
    {
        "slug": "ams_2454",
        "name": "boxed_beef",
        "table": "mars_boxed_beef",
        "desc": "Boxed Beef Cutout (箱装牛肉切块)",
    },
    {
        "slug": "ams_2455",
        "name": "boxed_beef_cuts",
        "table": "mars_boxed_beef",
        "desc": "National Weekly Boxed Beef Cutout & Boxed Beef Cuts (按切块细分: Choice/Select + Chuck/Round/Loin/Rib)",
    },
    {
        "slug": "ams_2907",
        "name": "feeder_cattle",
        "table": "mars_feeder_cattle",
        "desc": "Feeder Cattle Auction (育肥牛拍卖)",
    },
    {
        "slug": "ams_2458",
        "name": "feeder_stocker",
        "table": "mars_feeder_cattle",
        "desc": "National Weekly Feeder & Stocker Cattle Summary (按体重段育肥牛)",
    },
    {
        "slug": "ams_2449",
        "name": "weekly_slaughter",
        "table": "mars_weekly_slaughter",
        "desc": "Weekly Slaughter (周度屠宰)",
    },
    {
        "slug": "ams_2495",
        "name": "direct_slaughter",
        "table": "mars_direct_slaughter",
        "desc": "National Weekly Direct Slaughter Cattle (直接屠宰牛交易)",
    },
    {
        "slug": "ams_2494",
        "name": "feedlot_cost",
        "table": "mars_feedlot_cost",
        "desc": "Feedlot Cost (育肥成本)",
    },
    {
        "slug": "ams_2460",
        "name": "daily_summary",
        "table": "mars_daily_summary",
        "desc": "National Daily Cattle & Beef Summary (每日活牛交易汇总)",
    },
]

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_MARS_BOXED_BEEF_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_boxed_beef (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2454',
    slug_name TEXT NOT NULL DEFAULT 'LM_XB459',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    cutout_name TEXT NOT NULL,
    cutout_type TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT 'cutout_value',
    price_dollars_per_cwt REAL,
    load_count INTEGER DEFAULT 0,
    change_prev_day REAL,
    change_week_ago REAL,
    change_year_ago REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, cutout_name, price_type)
)
"""

_MARS_FEEDER_CATTLE_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_feeder_cattle (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2907',
    slug_name TEXT NOT NULL DEFAULT 'LM_CT180',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    state TEXT NOT NULL DEFAULT '',
    weight_class TEXT NOT NULL,
    price_type TEXT NOT NULL DEFAULT 'weighted_avg',
    price_dollars_per_cwt REAL,
    head_count INTEGER DEFAULT 0,
    change_prev_week REAL,
    change_week_ago REAL,
    change_year_ago REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, state, weight_class, price_type)
)
"""

_MARS_WEEKLY_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_weekly_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2449',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    species TEXT NOT NULL DEFAULT 'Cattle',
    category TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, species, category)
)
"""

_MARS_FEEDLOT_COST_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_feedlot_cost (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2494',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    cost_type TEXT NOT NULL DEFAULT '',
    cost_category TEXT NOT NULL DEFAULT '',
    cost_dollars_per_head REAL,
    cost_dollars_per_cwt REAL,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, cost_type, cost_category)
)
"""

# v2.1 新增表: Direct Slaughter (直接屠宰牛交易)
_MARS_DIRECT_SLAUGHTER_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_direct_slaughter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2495',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    category TEXT NOT NULL DEFAULT '',
    price_type TEXT NOT NULL DEFAULT '',
    price_dollars_per_cwt REAL,
    head_count INTEGER DEFAULT 0,
    avg_weight_lbs REAL,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, category, price_type)
)
"""

# v2.1 新增表: Daily Summary (每日活牛交易汇总)
_MARS_DAILY_SUMMARY_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_daily_summary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2460',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    category TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL DEFAULT '',
    head_count INTEGER DEFAULT 0,
    avg_price_dollars_per_cwt REAL,
    avg_weight_lbs REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, category, state)
)
"""

# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_mars(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA MARS API 拉取全部 6 个 Slug 数据并写入源 DB。

    策略：
    1. 如果有 MARS_API_KEY → 使用 v1.2 获取结构化数据
    2. 如果没有 key → 尝试 v3.1 public（仅报告列表，无结构化数据）
    3. 无论如何都运行 ERS XLSX fallback 填充缺失数据

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    # 确保 .env 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    api_key: str | None = _os.environ.get("MARS_API_KEY")
    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    # 连接源 DB
    conn = connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row

    # full_refresh: 清空所有 MARS 表，强制重新写入
    if full_refresh:
        _MARS_TABLES = (
            "mars_boxed_beef",
            "mars_feeder_cattle",
            "mars_weekly_slaughter",
            "mars_feedlot_cost",
            "mars_direct_slaughter",
            "mars_daily_summary",
        )
        for tbl in _MARS_TABLES:
            conn.execute(f"DELETE FROM {tbl}")  # nosec: tbl from hardcoded whitelist
        conn.commit()
        logger.info("MARS: full_refresh enabled, cleared all tables")

    try:
        # 确保全部表存在（含 v2.1 新增表）
        conn.execute(_MARS_BOXED_BEEF_DDL)
        conn.execute(_MARS_FEEDER_CATTLE_DDL)
        conn.execute(_MARS_WEEKLY_SLAUGHTER_DDL)
        conn.execute(_MARS_FEEDLOT_COST_DDL)
        conn.execute(_MARS_DIRECT_SLAUGHTER_DDL)
        conn.execute(_MARS_DAILY_SUMMARY_DDL)
        conn.commit()

        # 增量：时间窗口检查（避免短时间内重复调用）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "mars", min_interval_hours=6):
                    logger.info("MARS: skipped due to recent fetch within 6h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("MARS: time-window check failed, proceeding: %s", exc)

        # ━━ 阶段 1: MARS API (v1.2 with key or v3.1 public) ━━━━━━━━━━━━━━
        mars_inserted: int = 0
        mars_skipped: int = 0
        mars_errors: int = 0

        if api_key:
            logger.info("MARS: API key found, using v1.2 authenticated endpoint")
            mars_result = await _fetch_v1_with_key(api_key, conn, full_refresh=full_refresh)
            mars_inserted = mars_result["inserted"]
            mars_skipped = mars_result["skipped"]
            mars_errors = mars_result["errors"]
        else:
            logger.info(
                "MARS: No MARS_API_KEY set. v1.2 structured data unavailable. "
                "Trying v3.1 public endpoint for report metadata..."
            )
            # v3.1 public only provides report lists, not structured data
            pub_inserted, pub_skipped, pub_errors = await _fetch_v3_public_metadata(conn)
            mars_inserted += pub_inserted
            mars_skipped += pub_skipped
            mars_errors += pub_errors

        total_inserted += mars_inserted
        total_skipped += mars_skipped
        total_errors += mars_errors

        # ━━ 阶段 2: ERS XLSX Fallback（始终运行以补全数据）━━━━━━━━━━
        # 检查哪些表仍然为空，只对空表运行 ERS
        empty_tables: list[str] = []
        for slug_info in MARS_SLUGS:
            table = slug_info["table"]
            count_row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            if count_row and count_row[0] == 0:
                empty_tables.append(table)

        if empty_tables:
            logger.info(
                "MARS: %d tables still empty after API fetch: %s. Falling back to ERS XLSX data.",
                len(empty_tables),
                ", ".join(empty_tables),
            )
            try:
                from backend.src.apps.crawler.cattle_global.infrastructure.adapters.ers_adapter import fetch_ers

                ers_result = await fetch_ers(source_db_path)
                total_inserted += ers_result["inserted"]
                total_skipped += ers_result["skipped"]
                total_errors += ers_result["errors"]
                logger.info("MARS: ERS fallback complete — inserted=%d", ers_result["inserted"])
            except Exception as exc:
                logger.exception("MARS: ERS fallback failed: %s", exc)
                total_errors += 1
        else:
            logger.info("MARS: All tables have data, skipping ERS fallback")

        # ━━ 阶段 3: LMR Data Conversion Fallback（免费，从 ams_lmr_cattle_prices 转换）━━━
        # AMS LMR API 是免费公开 API，LM_CT100/154/155 报告包含直接屠宰牛交易数据。
        # ERS XLSX fallback 不覆盖 mars_direct_slaughter 和 mars_daily_summary，
        # 因此从已有 LMR 数据转换填充这两个表。
        still_empty: list[str] = []
        for target_table in ("mars_direct_slaughter", "mars_daily_summary"):
            count_row = conn.execute(f"SELECT COUNT(*) FROM {target_table}").fetchone()
            if count_row and count_row[0] == 0:
                still_empty.append(target_table)

        if still_empty:
            logger.info(
                "MARS: %d tables still empty after ERS fallback: %s. Trying free LMR data conversion.",
                len(still_empty),
                ", ".join(still_empty),
            )
            try:
                lmr_result = _fill_from_lmr_data(conn)
                total_inserted += lmr_result["inserted"]
                total_skipped += lmr_result["skipped"]
                total_errors += lmr_result["errors"]
                logger.info("MARS: LMR conversion complete — inserted=%d", lmr_result["inserted"])
            except Exception as exc:
                logger.exception("MARS: LMR conversion failed: %s", exc)
                total_errors += 1

        # ━━ 阶段 4: SJ_LS712 周度肉类产量报告 ━━━━━━━━━━━━━━━━━━━━━━━━━━━
        # USDA AMS Market News 发布的 SJ_LS712 报告（Estimated Weekly Meat
        # Production Under Federal Inspection），包含 3 周数据（当周、上周、
        # 去年同期）。使用 INSERT OR REPLACE 按 week_ending 累积历史数据。
        try:
            sj_result = await _fetch_sj_ls712(conn)
            total_inserted += sj_result["inserted"]
            total_skipped += sj_result["skipped"]
            total_errors += sj_result["errors"]
            logger.info("MARS: SJ_LS712 fetch — inserted=%d", sj_result["inserted"])
        except Exception as exc:
            logger.exception("MARS: SJ_LS712 fetch failed: %s", exc)
            total_errors += 1

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "mars_boxed_beef", "report_date")
            record_fetch_meta(conn, "mars", last_date=last_date)
        except Exception as exc:
            logger.debug("MARS: failed to record fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "MARS fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ MARS v1.2 (需要 API Key) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_v1_with_key(
    api_key: str,
    conn: sqlite3.Connection,
    full_refresh: bool = False,
) -> dict[str, int]:
    """使用 API Key 从 v1.2 拉取结构化数据。"""
    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    timeout = aiohttp.ClientTimeout(total=60)
    headers: dict[str, str] = {
        "User-Agent": "cattle-global/1.0",
        "x-api-key": api_key,
        "Accept": "application/json",
    }

    async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
        for slug_info in MARS_SLUGS:
            slug: str = slug_info["slug"]
            table: str = slug_info["table"]
            desc: str = slug_info["desc"]

            logger.info("MARS v1.2: fetching %s (%s) — %s", slug, table, desc)

            try:
                inserted, skipped, errors = await _fetch_single_slug(
                    session=session,
                    slug=slug,
                    slug_info=slug_info,
                    table=table,
                    conn=conn,
                    full_refresh=full_refresh,
                )
                total_inserted += inserted
                total_skipped += skipped
                total_errors += errors
                logger.info(
                    "MARS v1.2 %s: inserted=%d, skipped=%d, errors=%d",
                    slug,
                    inserted,
                    skipped,
                    errors,
                )
            except Exception as exc:
                logger.exception("MARS v1.2 %s: fetch failed: %s", slug, exc)
                total_errors += 1

    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ MARS v3.1 Public (无需 API Key) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_v3_public_metadata(conn: sqlite3.Connection) -> tuple[int, int, int]:
    """从 MARS v3.1 public 端点获取报告元数据（仅报告列表）。

    v3.1 public 只提供报告列表（ID、标题、发布日期），不提供结构化数据。
    我们至少可以记录可用的报告，并记录插入时间为证据。

    Returns:
        (inserted, skipped, errors)
    """
    timeout = aiohttp.ClientTimeout(total=30)
    headers: dict[str, str] = {
        "User-Agent": "cattle-global/1.0",
        "Accept": "application/json",
    }

    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            url = f"{MARS_PUBLIC_BASE_URL}/listPublishedReports?format=json"
            async with session.get(url) as resp:
                if resp.status != 200:
                    logger.warning("MARS v3.1 public: HTTP %d — public API unavailable", resp.status)
                    return 0, 0, 1

                data: dict[str, Any] = await resp.json()

            reports: list[dict[str, Any]] = data.get("reports", [])
            logger.info("MARS v3.1 public: found %d reports in today's listing", len(reports))

            # 检查我们关心的 slug 是否出现在今日报告中
            our_slugs: set[str] = {s["slug"] for s in MARS_SLUGS}
            found_slugs: set[str] = set()

            for report in reports:
                file_name = report.get("fileName", "")
                report_id = str(report.get("id", ""))
                if file_name in our_slugs or report_id in our_slugs:
                    found_slugs.add(file_name or report_id)
                    logger.info(
                        "MARS v3.1: found %s — %s (published %s)",
                        file_name,
                        report.get("reportTitle", "")[:80],
                        report.get("publishedDate", ""),
                    )

            not_found = our_slugs - found_slugs
            if not_found:
                logger.info(
                    "MARS v3.1: %d slugs not in today's listing: %s",
                    len(not_found),
                    ", ".join(sorted(not_found)),
                )

            logger.info(
                "MARS v3.1: structured data not available without API key. Will use ERS XLSX fallback for actual data."
            )

    except aiohttp.ClientError as exc:
        logger.warning("MARS v3.1 public: HTTP error: %s", exc)
        errors += 1
    except Exception as exc:
        logger.warning("MARS v3.1 public: unexpected error: %s", exc)
        errors += 1

    return inserted, skipped, errors


# ━━━ 单 Slug 拉取（v1.2）━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_single_slug(
    session: aiohttp.ClientSession,
    slug: str,
    slug_info: dict[str, str],
    table: str,
    conn: sqlite3.Connection,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """拉取单个 MARS slug 的所有数据页并写入 DB。

    增量逻辑：非 full_refresh 时查询已有最新 report_date，跳过已存在的记录。

    Returns:
        (inserted, skipped, errors)
    """
    slug_name: str = slug_info.get("slug_name", slug)
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # 增量：查询已有最新 report_date，跳过已存在的记录
    last_date: str | None = None
    if not full_refresh:
        try:
            last_date = get_last_date(conn, table, "report_date")
        except Exception:
            last_date = None

    # MARS API 分页参数
    offset: int = 0
    limit: int = 1000
    max_pages: int = 100  # 安全上限

    for _page in range(max_pages):
        url: str = f"{MARS_BASE_URL_V1}/slugs/{slug}"
        params: dict[str, int] = {"offset": offset, "limit": limit}

        try:
            async with session.get(url, params=params) as resp:
                if resp.status == 401:
                    logger.error("MARS %s: HTTP 401 — API key may be invalid", slug)
                    errors += 1
                    break
                if resp.status != 200:
                    logger.warning("MARS %s: HTTP %d at offset=%d", slug, resp.status, offset)
                    errors += 1
                    break

                data: dict[str, Any] = await resp.json()

            # MARS API 返回格式: {"results": [...], "count": N, ...}
            results: list[dict[str, Any]] = data.get("results", [])
            if not results:
                break

            # 写入 DB（增量：跳过 report_date <= last_date 的记录）
            for item in results:
                if last_date:
                    item_date = _normalize_date(item.get("report_date", ""))
                    if item_date and item_date <= last_date:
                        skipped += 1
                        continue
                try:
                    _insert_by_table(conn, item, table, slug, slug_name)
                    inserted += 1
                except sqlite3.IntegrityError:
                    skipped += 1
                except Exception as exc:
                    logger.warning("MARS %s: insert error for item: %s", slug, exc)
                    errors += 1

            conn.commit()

            # 检查是否还有更多数据
            total_count: int = data.get("count", 0)
            if offset + limit >= total_count:
                break
            offset += limit

        except aiohttp.ClientError as exc:
            logger.warning("MARS %s: HTTP error at offset=%d: %s", slug, offset, exc)
            errors += 1
            break
        except Exception as exc:
            logger.warning("MARS %s: unexpected error at offset=%d: %s", slug, offset, exc)
            errors += 1
            break

    return inserted, skipped, errors


# ━━━ 表路由 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_by_table(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    table: str,
    slug_id: str,
    slug_name: str,
) -> None:
    """按表名路由到对应的插入函数。"""
    if table == "mars_boxed_beef":
        _insert_boxed_beef(conn, item, slug_id, slug_name)
    elif table == "mars_feeder_cattle":
        _insert_feeder_cattle(conn, item, slug_id, slug_name)
    elif table == "mars_weekly_slaughter":
        _insert_weekly_slaughter(conn, item, slug_id, slug_name)
    elif table == "mars_feedlot_cost":
        _insert_feedlot_cost(conn, item, slug_id, slug_name)
    elif table == "mars_direct_slaughter":
        _insert_direct_slaughter(conn, item, slug_id, slug_name)
    elif table == "mars_daily_summary":
        _insert_daily_summary(conn, item, slug_id, slug_name)
    else:
        logger.warning("MARS: unknown table %s, skipping insert", table)


# ━━━ 数据插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_boxed_beef(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Boxed Beef Cutout 记录。"""
    report_date: str = _safe_str(item.get("report_date", ""))
    cutout_name: str = _safe_str(item.get("cutout_name", "") or item.get("cutout", ""))
    cutout_type: str = _safe_str(item.get("cutout_type", "") or item.get("type", ""))
    price_type: str = _safe_str(item.get("price_type", "cutout_value"))
    price: float | None = _safe_float(item.get("price_dollars_per_cwt") or item.get("price"))
    load_count: int = _safe_int(item.get("load_count", 0))

    change_prev_day: float | None = _safe_float(item.get("change_prev_day"))
    change_week_ago: float | None = _safe_float(item.get("change_week_ago"))
    change_year_ago: float | None = _safe_float(item.get("change_year_ago"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date or not cutout_name:
        raise ValueError(f"Missing required fields: report_date={report_date}, cutout_name={cutout_name}")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_boxed_beef (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            cutout_name, cutout_type, price_type,
            price_dollars_per_cwt, load_count,
            change_prev_day, change_week_ago, change_year_ago, source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MARS')
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            cutout_name,
            cutout_type,
            price_type,
            price,
            load_count,
            change_prev_day,
            change_week_ago,
            change_year_ago,
        ),
    )


def _insert_feeder_cattle(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Feeder Cattle 记录。"""
    report_date: str = _safe_str(item.get("report_date", ""))
    state: str = _safe_str(item.get("state", ""))
    weight_class: str = _safe_str(item.get("weight_class", ""))
    price_type: str = _safe_str(item.get("price_type", "weighted_avg"))
    price: float | None = _safe_float(item.get("price_dollars_per_cwt") or item.get("price"))
    head_count: int = _safe_int(item.get("head_count", 0))

    change_prev_week: float | None = _safe_float(item.get("change_prev_week"))
    change_week_ago: float | None = _safe_float(item.get("change_week_ago"))
    change_year_ago: float | None = _safe_float(item.get("change_year_ago"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date or not weight_class:
        raise ValueError(f"Missing required fields: report_date={report_date}, weight_class={weight_class}")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_feeder_cattle (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            state, weight_class, price_type,
            price_dollars_per_cwt, head_count,
            change_prev_week, change_week_ago, change_year_ago, source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MARS')
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            state,
            weight_class,
            price_type,
            price,
            head_count,
            change_prev_week,
            change_week_ago,
            change_year_ago,
        ),
    )


def _insert_weekly_slaughter(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Weekly Slaughter 记录。"""
    report_date: str = _safe_str(item.get("report_date", ""))
    species: str = _safe_str(item.get("species", "Cattle"))
    category: str = _safe_str(item.get("category", ""))
    head_count: int = _safe_int(item.get("head_count", 0))
    change_prev_week: float | None = _safe_float(item.get("change_prev_week"))
    change_prev_year: float | None = _safe_float(item.get("change_prev_year"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date or not category:
        raise ValueError(f"Missing required fields: report_date={report_date}, category={category}")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_weekly_slaughter (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            species, category, head_count,
            change_prev_week, change_prev_year, source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MARS')
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            species,
            category,
            head_count,
            change_prev_week,
            change_prev_year,
        ),
    )


def _insert_feedlot_cost(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Feedlot Cost 记录。"""
    report_date: str = _safe_str(item.get("report_date", ""))
    cost_type: str = _safe_str(item.get("cost_type", ""))
    cost_category: str = _safe_str(item.get("cost_category", ""))
    cost_per_head: float | None = _safe_float(item.get("cost_dollars_per_head") or item.get("cost_per_head"))
    cost_per_cwt: float | None = _safe_float(item.get("cost_dollars_per_cwt") or item.get("cost_per_cwt"))
    change_prev_week: float | None = _safe_float(item.get("change_prev_week"))
    change_prev_year: float | None = _safe_float(item.get("change_prev_year"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date or not cost_type:
        raise ValueError(f"Missing required fields: report_date={report_date}, cost_type={cost_type}")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_feedlot_cost (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            cost_type, cost_category,
            cost_dollars_per_head, cost_dollars_per_cwt,
            change_prev_week, change_prev_year, source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MARS')
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            cost_type,
            cost_category,
            cost_per_head,
            cost_per_cwt,
            change_prev_week,
            change_prev_year,
        ),
    )


# v2.1 新增: Direct Slaughter 插入
def _insert_direct_slaughter(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Direct Slaughter Cattle 记录。"""
    report_date: str = _safe_str(item.get("report_date", ""))
    category: str = _safe_str(item.get("category", "") or item.get("class", ""))
    price_type: str = _safe_str(item.get("price_type", "") or item.get("type", ""))
    price: float | None = _safe_float(item.get("price_dollars_per_cwt") or item.get("price"))
    head_count: int = _safe_int(item.get("head_count", 0))
    avg_weight: float | None = _safe_float(item.get("avg_weight_lbs") or item.get("avg_weight"))
    change_prev_week: float | None = _safe_float(item.get("change_prev_week"))
    change_prev_year: float | None = _safe_float(item.get("change_prev_year"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date or not category:
        raise ValueError(f"Missing required fields: report_date={report_date}, category={category}")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_direct_slaughter (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            category, price_type,
            price_dollars_per_cwt, head_count, avg_weight_lbs,
            change_prev_week, change_prev_year
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            category,
            price_type,
            price,
            head_count,
            avg_weight,
            change_prev_week,
            change_prev_year,
        ),
    )


# v2.1 新增: Daily Summary 插入
def _insert_daily_summary(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Daily Cattle & Beef Summary 记录。"""
    report_date: str = _safe_str(item.get("report_date", ""))
    category: str = _safe_str(item.get("category", "") or item.get("report_type", ""))
    state: str = _safe_str(item.get("state", ""))
    head_count: int = _safe_int(item.get("head_count", 0))
    avg_price: float | None = _safe_float(item.get("avg_price_dollars_per_cwt") or item.get("avg_price"))
    avg_weight: float | None = _safe_float(item.get("avg_weight_lbs") or item.get("avg_weight"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date or not category:
        raise ValueError(f"Missing required fields: report_date={report_date}, category={category}")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_daily_summary (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            category, state,
            head_count, avg_price_dollars_per_cwt, avg_weight_lbs
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            category,
            state,
            head_count,
            avg_price,
            avg_weight,
        ),
    )


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _normalize_date(value: str) -> str:
    """标准化 MARS report_date 为 YYYY-MM-DD。

    MARS API 的 report_date 通常为 ISO 格式（YYYY-MM-DD 或带时间/时区），
    截取前 10 个字符得到可比较的日期字符串；无法解析则返回空串。
    """
    value = (value or "").strip()
    if not value:
        return ""
    return value[:10]


def _safe_str(val: Any) -> str:
    """安全转换为字符串。"""
    if val is None:
        return ""
    return str(val).strip()


def _safe_float(val: Any) -> float | None:
    """安全转换为浮点数。"""
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> int:
    """安全转换为整数。"""
    if val is None:
        return 0
    try:
        return int(val)
    except (TypeError, ValueError):
        return 0


# ━━━ LMR Data Conversion ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _fill_from_lmr_data(conn: sqlite3.Connection) -> dict[str, int]:
    """从 ams_lmr_cattle_prices 表转换数据填充 mars_direct_slaughter 和 mars_daily_summary。

    ERS XLSX fallback 不覆盖这两张表，因此从已有的 LMR API 数据（免费获取）转换。
    优先使用 LM_CT100（每日）和 LM_CT154（每周）的 report_slug。
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # --- 1. mars_direct_slaughter: 逐行转换 ---
    rows = conn.execute("""
        SELECT report_date, published_at, report_end_date,
               category, trade_type, price_type,
               price_dollars_per_cwt, head_count, avg_weight_lbs
        FROM ams_lmr_cattle_prices
        WHERE report_slug IN ('LM_CT100', 'LM_CT154', 'LM_CT155')
          AND category IS NOT NULL AND category != ''
          AND report_date IS NOT NULL AND report_date != ''
    """).fetchall()

    before: int = conn.total_changes
    for row in rows:
        item: dict[str, Any] = {
            "report_date": row[0],
            "published_at": row[1],
            "report_end_date": row[2],
            "category": row[3],
            "price_type": row[4] or row[5] or "",
            "price_dollars_per_cwt": row[6],
            "head_count": row[7],
            "avg_weight_lbs": row[8],
            # 2026-08-24 数据治理：补充可读元数据（LMR 源无 report_title/begin_date，
            # 用固定可读名，避免空字符串元数据）
            "report_title": "Direct Slaughter (LMR)",
            "report_begin_date": row[0],
        }
        try:
            _insert_direct_slaughter(conn, item, "ams_2495", "LMR Direct Slaughter")
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception:
            errors += 1
    inserted += conn.total_changes - before

    # --- 2. mars_daily_summary: 按 (report_date, category) 聚合 ---
    agg_rows = conn.execute("""
        SELECT report_date, published_at, report_end_date,
               category,
               SUM(head_count) AS total_head,
               AVG(price_dollars_per_cwt) AS avg_price,
               AVG(avg_weight_lbs) AS avg_weight
        FROM ams_lmr_cattle_prices
        WHERE report_slug IN ('LM_CT100', 'LM_CT154', 'LM_CT155')
          AND category IS NOT NULL AND category != ''
          AND report_date IS NOT NULL AND report_date != ''
        GROUP BY report_date, category
    """).fetchall()

    before = conn.total_changes
    for row in agg_rows:
        item = {
            "report_date": row[0],
            "published_at": row[1],
            "report_end_date": row[2],
            "category": row[3],
            "state": "",
            "head_count": row[4],
            "avg_price_dollars_per_cwt": row[5],
            "avg_weight_lbs": row[6],
            # 2026-08-24 数据治理：补充可读元数据
            "report_title": "Daily Summary (LMR)",
            "report_begin_date": row[0],
        }
        try:
            _insert_daily_summary(conn, item, "ams_2460", "LMR Daily Summary")
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception:
            errors += 1
    inserted += conn.total_changes - before

    conn.commit()
    return {"inserted": inserted, "skipped": skipped, "errors": errors}


# ━━━ SJ_LS712 Weekly Meat Production ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


_SJ_LS712_DDL: str = """
CREATE TABLE IF NOT EXISTS usda_weekly_meat_production (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    crawled_at TEXT,
    week_ending TEXT NOT NULL,
    report_date TEXT,
    beef_million_lbs REAL,
    pork_million_lbs REAL,
    red_meat_total_million_lbs REAL,
    cattle_slaughter_head INTEGER DEFAULT 0,
    raw_report TEXT,
    UNIQUE(week_ending)
)
"""


def _migrate_sj_ls712_schema(conn: sqlite3.Connection) -> None:
    """迁移旧表结构：添加 cattle_slaughter_head 列 + week_ending 唯一索引。

    Args:
        conn: SQLite 连接
    """
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='usda_weekly_meat_production'")
    if not cur.fetchone():
        return  # 表不存在，由 DDL 创建

    cur = conn.execute("PRAGMA table_info(usda_weekly_meat_production)")
    cols = [r[1] for r in cur.fetchall()]

    if "cattle_slaughter_head" not in cols:
        conn.execute("ALTER TABLE usda_weekly_meat_production ADD COLUMN cattle_slaughter_head INTEGER DEFAULT 0")
        logger.info("SJ_LS712: added cattle_slaughter_head column")

    # 创建唯一索引（INSERT OR REPLACE 依赖此索引实现 UPSERT）
    cur = conn.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_weekly_week_ending'")
    if not cur.fetchone():
        conn.execute("CREATE UNIQUE INDEX idx_weekly_week_ending ON usda_weekly_meat_production(week_ending)")
        logger.info("SJ_LS712: created unique index on week_ending")

    conn.commit()


async def _fetch_sj_ls712(conn: sqlite3.Connection) -> dict[str, int]:
    """获取 SJ_LS712 周度肉类产量报告并更新 usda_weekly_meat_production 表。

    报告来源：USDA AMS Market News
    URL: https://www.ams.usda.gov/mnreports/sj_ls712.txt
    格式：纯文本，包含肉品产量表和屠宰头数表

    每期报告包含 3 周数据（当周、上周、去年同期）。
    使用 INSERT OR REPLACE 按 week_ending 去重，累积历史数据。

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    import re
    from datetime import datetime

    url = "https://www.ams.usda.gov/mnreports/sj_ls712.txt"
    timeout = aiohttp.ClientTimeout(total=30)
    headers: dict[str, str] = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "text/plain",
    }

    # 读取代理配置（中国大陆需代理访问 USDA）
    proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None
    # MARS v1.2 API Key（可选；不设置则历史周度产量数据按周累积）
    api_key: str | None = _os.environ.get("MARS_API_KEY")

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            async with session.get(url, proxy=proxy_url) as resp:
                if resp.status != 200:
                    logger.warning("SJ_LS712: HTTP %d, skipping", resp.status)
                    return {"inserted": 0, "skipped": 0, "errors": 1}
                raw_text: str = await resp.text()
    except Exception as exc:
        logger.warning("SJ_LS712: fetch failed: %s", exc)
        return {"inserted": 0, "skipped": 0, "errors": 1}

    if not raw_text or len(raw_text) < 100:
        logger.warning("SJ_LS712: report too short (%d chars), skipping", len(raw_text))
        return {"inserted": 0, "skipped": 0, "errors": 1}

    # 解析报告日期（header 行： "Fri Jun 26, 2026"）
    date_match = re.search(r"(\w{3})\s+(\d{1,2}),\s+(\d{4})", raw_text)
    report_date: str = ""
    if date_match:
        report_date = f"{date_match.group(1)} {date_match.group(2)}, {date_match.group(3)}"

    # 解析所有产量数据行（当周、上周、去年同期）
    # 格式: "  25-Jul-26       467.3          1.1        486.9         1.9     957.2"
    # YTD 行年份为 4 位（2026 YTD），不会匹配 \d{2} 模式
    prod_pattern = re.compile(r"(\d{1,2}-[A-Za-z]{3}-\d{2})\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)")

    # 解析所有屠宰头数行
    # 格式: "  25-Jul-26     528,000        5,000    2,268,000      32,000"
    slaughter_pattern = re.compile(r"(\d{1,2}-[A-Za-z]{3}-\d{2})\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)")

    # 收集产量数据（报告中的第一行数据 = 当周 = 最新）
    prod_map: dict[str, dict[str, float]] = {}
    latest_week: str = ""
    for m in prod_pattern.finditer(raw_text):
        week_ending = m.group(1)
        if not latest_week:
            latest_week = week_ending  # 第一行是当周
        prod_map[week_ending] = {
            "beef": float(m.group(2)),
            "pork": float(m.group(4)),
            "total": float(m.group(6)),
        }

    # 收集屠宰头数
    slaughter_map: dict[str, int] = {}
    for m in slaughter_pattern.finditer(raw_text):
        week_ending = m.group(1)
        slaughter_map[week_ending] = int(m.group(2).replace(",", ""))

    if not prod_map:
        logger.warning("SJ_LS712: could not parse production data from report")
        return {"inserted": 0, "skipped": 0, "errors": 1}

    # 确保表存在并迁移旧 schema
    conn.execute(_SJ_LS712_DDL)
    _migrate_sj_ls712_schema(conn)

    # UPSERT 每周数据（按 week_ending 去重，累积历史）
    inserted = 0
    now_iso = datetime.now().isoformat()

    all_weeks = set(prod_map.keys()) | set(slaughter_map.keys())
    for week in all_weeks:
        prod = prod_map.get(week, {})
        cattle_head = slaughter_map.get(week, 0)

        conn.execute(
            """
            INSERT OR REPLACE INTO usda_weekly_meat_production
                (crawled_at, week_ending, report_date, beef_million_lbs,
                 pork_million_lbs, red_meat_total_million_lbs,
                 cattle_slaughter_head, raw_report)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now_iso,
                week,
                report_date,
                prod.get("beef", 0.0),
                prod.get("pork", 0.0),
                prod.get("total", 0.0),
                cattle_head,
                raw_text if week == latest_week else None,
            ),
        )
        inserted += 1

    conn.commit()

    logger.info(
        "SJ_LS712: upserted %d weeks into usda_weekly_meat_production "
        "(latest week_ending=%s, beef=%.1fM lbs, total=%.1fM lbs)",
        inserted,
        latest_week,
        prod_map.get(latest_week, {}).get("beef", 0.0),
        prod_map.get(latest_week, {}).get("total", 0.0),
    )

    # ── 尝试从 MARS v1.2 API 获取历史周度产量数据 ──
    # SJ_LS712 是 USDA AMS 发布的周度报告, 每期仅含 3 周数据.
    # 历史数据通过 MARS API 的 weekly slaughter slug 获取补充.
    if api_key:
        hist_result = await _fetch_sj_ls712_history(conn, api_key)
    else:
        hist_result = {"inserted": 0, "skipped": 0, "errors": 0}
        logger.debug("SJ_LS712 history: no MARS_API_KEY, historical data will accumulate weekly")

    return {
        "inserted": inserted + hist_result["inserted"],
        "skipped": hist_result["skipped"],
        "errors": hist_result["errors"],
    }


async def _fetch_sj_ls712_history(conn: sqlite3.Connection, api_key: str) -> dict[str, int]:
    """尝试从 MARS v1.2 API 获取历史周度肉产量数据.

    SJ_LS712 每期报告仅含 3 周（当周/上周/去年同期）, 需多次运行累积历史.
    此函数尝试使用 MARS API 获取更多历史数据. 若 API 不支持此 slug,
    静默降级（数据将随每周运行逐步累积）.
    """
    from datetime import datetime

    proxy_url: str | None = _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTP_PROXY") or None

    headers: dict[str, str] = {
        "x-api-key": api_key,
        "User-Agent": "cattle-global/1.0",
        "Accept": "application/json",
    }

    timeout = aiohttp.ClientTimeout(total=60)
    inserted = 0
    skipped = 0
    errors = 0

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            # 使用 MARS API 的 weekly_slaughter slug (ams_2449) 获取历史数据
            # 该 slug 包含周度屠宰头数, 可用于推算周度肉产量
            url = f"{MARS_BASE_URL_V1}/slugs/ams_2449"
            params: dict[str, int] = {"offset": 0, "limit": 1000}

            async with session.get(url, params=params, proxy=proxy_url) as resp:
                if resp.status == 404:
                    logger.info("SJ_LS712 history: MARS slug ams_2449 not found, skipping")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
                if resp.status == 401:
                    logger.warning("SJ_LS712 history: API key unauthorized")
                    return {"inserted": 0, "skipped": 0, "errors": 1}
                if resp.status != 200:
                    logger.debug("SJ_LS712 history: HTTP %d", resp.status)
                    return {"inserted": 0, "skipped": 0, "errors": 0}

                data: dict[str, Any] = await resp.json()

            results: list[dict[str, Any]] = data.get("results", [])
            if not results:
                logger.info("SJ_LS712 history: no results from MARS API")
                return {"inserted": 0, "skipped": 0, "errors": 0}

            logger.info("SJ_LS712 history: received %d records from MARS API", len(results))

            # 查询 DB 中已有的 week_ending 列表, 避免重复插入
            cur = conn.execute("SELECT week_ending FROM usda_weekly_meat_production")
            existing_weeks: set[str] = {row[0] for row in cur.fetchall()}

            now_iso = datetime.now().isoformat()

            for item in results:
                try:
                    report_date = str(item.get("report_date", "")).strip()
                    if not report_date:
                        continue

                    # 提取周结束日期
                    week_ending = str(item.get("report_end_date", report_date)).strip()
                    if not week_ending:
                        continue

                    # 跳过已存在的周
                    if week_ending in existing_weeks:
                        skipped += 1
                        continue

                    # 提取屠宰头数和产量数据
                    cattle_head = 0
                    try:
                        cattle_head = int(float(item.get("cattle_slaughter_head", 0)))
                    except (ValueError, TypeError):
                        pass

                    beef_mlbs = 0.0
                    try:
                        beef_mlbs = float(item.get("beef_production_million_lbs", 0))
                    except (ValueError, TypeError):
                        pass

                    pork_mlbs = 0.0
                    try:
                        pork_mlbs = float(item.get("pork_production_million_lbs", 0))
                    except (ValueError, TypeError):
                        pass

                    total_mlbs = beef_mlbs + pork_mlbs
                    if total_mlbs == 0 and cattle_head == 0:
                        skipped += 1
                        continue

                    conn.execute(
                        """
                        INSERT OR REPLACE INTO usda_weekly_meat_production
                            (crawled_at, week_ending, report_date, beef_million_lbs,
                             pork_million_lbs, red_meat_total_million_lbs,
                             cattle_slaughter_head, raw_report)
                        VALUES (?, ?, ?, ?, ?, ?, ?, NULL)
                        """,
                        (
                            now_iso,
                            week_ending,
                            report_date,
                            beef_mlbs,
                            pork_mlbs,
                            total_mlbs,
                            cattle_head,
                        ),
                    )
                    inserted += 1
                    existing_weeks.add(week_ending)

                except (sqlite3.IntegrityError, ValueError, TypeError) as exc:
                    skipped += 1
                    logger.debug("SJ_LS712 history: skip item: %s", exc)

            conn.commit()

    except Exception as exc:
        logger.warning("SJ_LS712 history: fetch failed: %s", exc)
        errors += 1

    logger.info(
        "SJ_LS712 history: inserted=%d, skipped=%d, errors=%d",
        inserted,
        skipped,
        errors,
    )
    return {"inserted": inserted, "skipped": skipped, "errors": errors}
