"""MARS (My Market News API) 数据下载适配器。

数据来源：USDA AMS MARS API (https://mymarketnews.ams.usda.gov/api/v1)。
拉取 6 个 Slug：
- ams_2454: Boxed Beef Cutout (箱装牛肉切块价格)
- ams_2907: Feeder Cattle (育肥牛拍卖价格)
- ams_2885: Hay Prices (干草价格)
- ams_2449: Weekly Slaughter (周度屠宰)
- ams_3235: Packer Margins (包装厂利润)
- ams_2494: Feedlot Cost (育肥成本)

写入 cattle_usa.db 的新建表 mars_boxed_beef / mars_feeder_cattle / mars_hay_prices /
mars_weekly_slaughter / mars_packer_margins / mars_feedlot_cost。

环境变量：
- MARS_API_KEY: MARS API 密钥（必须，否则 WARNING 跳过）

迁移模式：遵循现有 adapter 的函数式模式（参考 usa_adapter.py）。
"""

from __future__ import annotations

import logging
import os as _os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# ━━━ MARS API 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

MARS_BASE_URL: str = "https://mymarketnews.ams.usda.gov/api/v1"
MARS_SLUGS: list[dict[str, str]] = [
    {
        "slug": "ams_2454",
        "name": "boxed_beef",
        "table": "mars_boxed_beef",
        "desc": "Boxed Beef Cutout (箱装牛肉切块)",
    },
    {
        "slug": "ams_2907",
        "name": "feeder_cattle",
        "table": "mars_feeder_cattle",
        "desc": "Feeder Cattle Auction (育肥牛拍卖)",
    },
    {
        "slug": "ams_2885",
        "name": "hay_prices",
        "table": "mars_hay_prices",
        "desc": "Hay Prices (干草价格)",
    },
    {
        "slug": "ams_2449",
        "name": "weekly_slaughter",
        "table": "mars_weekly_slaughter",
        "desc": "Weekly Slaughter (周度屠宰)",
    },
    {
        "slug": "ams_3235",
        "name": "packer_margins",
        "table": "mars_packer_margins",
        "desc": "Packer Margins (包装厂利润)",
    },
    {
        "slug": "ams_2494",
        "name": "feedlot_cost",
        "table": "mars_feedlot_cost",
        "desc": "Feedlot Cost (育肥成本)",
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

_MARS_HAY_PRICES_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_hay_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_2885',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    hay_type TEXT NOT NULL DEFAULT '',
    hay_class TEXT NOT NULL DEFAULT '',
    region TEXT NOT NULL DEFAULT '',
    price_dollars_per_ton REAL,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, hay_type, hay_class, region)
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

_MARS_PACKER_MARGINS_DDL: str = """
CREATE TABLE IF NOT EXISTS mars_packer_margins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    slug_id TEXT NOT NULL DEFAULT 'ams_3235',
    slug_name TEXT NOT NULL DEFAULT '',
    report_title TEXT,
    published_at TEXT,
    report_begin_date TEXT,
    report_end_date TEXT,
    margin_type TEXT NOT NULL DEFAULT '',
    price_dollars_per_head REAL,
    change_prev_week REAL,
    change_prev_year REAL,
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(report_date, margin_type)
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

# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_mars(source_db_path: str) -> dict[str, int]:
    """从 USDA MARS API 拉取全部 6 个 Slug 数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    # 确保 .env 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    api_key: str | None = _os.environ.get("MARS_API_KEY")
    if not api_key:
        logger.warning(
            "MARS: MARS_API_KEY environment variable not set, "
            "skipping all MARS downloads (graceful degradation)"
        )
        return {"inserted": 0, "skipped": len(MARS_SLUGS), "errors": 0}

    db_path = Path(source_db_path)
    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    # 连接源 DB
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row

    try:
        # 确保全部 6 张表存在
        conn.execute(_MARS_BOXED_BEEF_DDL)
        conn.execute(_MARS_FEEDER_CATTLE_DDL)
        conn.execute(_MARS_HAY_PRICES_DDL)
        conn.execute(_MARS_WEEKLY_SLAUGHTER_DDL)
        conn.execute(_MARS_PACKER_MARGINS_DDL)
        conn.execute(_MARS_FEEDLOT_COST_DDL)
        conn.commit()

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

                logger.info("MARS: fetching %s (%s) — %s", slug, table, desc)

                try:
                    inserted, skipped, errors = await _fetch_single_slug(
                        session=session,
                        slug=slug,
                        slug_info=slug_info,
                        table=table,
                        conn=conn,
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    total_errors += errors
                    logger.info(
                        "MARS %s: inserted=%d, skipped=%d, errors=%d",
                        slug,
                        inserted,
                        skipped,
                        errors,
                    )
                except Exception as exc:
                    logger.exception("MARS %s: fetch failed: %s", slug, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info(
        "MARS fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 单 Slug 拉取 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_single_slug(
    session: aiohttp.ClientSession,
    slug: str,
    slug_info: dict[str, str],
    table: str,
    conn: sqlite3.Connection,
) -> tuple[int, int, int]:
    """拉取单个 MARS slug 的所有数据页并写入 DB。

    Returns:
        (inserted, skipped, errors)
    """
    slug_name: str = slug_info.get("slug_name", slug)
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # MARS API 分页参数
    offset: int = 0
    limit: int = 1000
    max_pages: int = 100  # 安全上限，防止无限循环

    for _page in range(max_pages):
        url: str = f"{MARS_BASE_URL}/slugs/{slug}"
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

            # 写入 DB
            for item in results:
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
    elif table == "mars_hay_prices":
        _insert_hay_prices(conn, item, slug_id, slug_name)
    elif table == "mars_weekly_slaughter":
        _insert_weekly_slaughter(conn, item, slug_id, slug_name)
    elif table == "mars_packer_margins":
        _insert_packer_margins(conn, item, slug_id, slug_name)
    elif table == "mars_feedlot_cost":
        _insert_feedlot_cost(conn, item, slug_id, slug_name)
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
            change_prev_day, change_week_ago, change_year_ago
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            change_prev_week, change_week_ago, change_year_ago
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def _insert_hay_prices(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Hay Prices 记录。

    MARS API ams_2885 返回格式示例:
    {
        "report_date": "2025-01-03",
        "hay_type": "Alfalfa",
        "hay_class": "Premium",
        "region": "Midwest",
        "price_dollars_per_ton": 210.00,
        "change_prev_week": -5.00,
        "change_prev_year": 15.00,
        ...
    }
    """
    report_date: str = _safe_str(item.get("report_date", ""))
    hay_type: str = _safe_str(item.get("hay_type", ""))
    hay_class: str = _safe_str(item.get("hay_class", ""))
    region: str = _safe_str(item.get("region", ""))
    price: float | None = _safe_float(item.get("price_dollars_per_ton") or item.get("price"))
    change_prev_week: float | None = _safe_float(item.get("change_prev_week"))
    change_prev_year: float | None = _safe_float(item.get("change_prev_year"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date:
        raise ValueError("Missing required field: report_date")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_hay_prices (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            hay_type, hay_class, region,
            price_dollars_per_ton,
            change_prev_week, change_prev_year
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            hay_type,
            hay_class,
            region,
            price,
            change_prev_week,
            change_prev_year,
        ),
    )


def _insert_weekly_slaughter(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Weekly Slaughter 记录。

    MARS API ams_2449 返回格式示例:
    {
        "report_date": "2025-01-04",
        "species": "Cattle",
        "category": "Steers",
        "head_count": 450000,
        "change_prev_week": 5000,
        "change_prev_year": -12000,
        ...
    }
    """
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
            change_prev_week, change_prev_year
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
            species,
            category,
            head_count,
            change_prev_week,
            change_prev_year,
        ),
    )


def _insert_packer_margins(
    conn: sqlite3.Connection,
    item: dict[str, Any],
    slug_id: str,
    slug_name: str,
) -> None:
    """插入一条 Packer Margins 记录。

    MARS API ams_3235 返回格式示例:
    {
        "report_date": "2025-01-03",
        "margin_type": "Live-to-Cutout",
        "price_dollars_per_head": 125.50,
        "change_prev_week": 10.25,
        "change_prev_year": -5.00,
        ...
    }
    """
    report_date: str = _safe_str(item.get("report_date", ""))
    margin_type: str = _safe_str(item.get("margin_type", ""))
    price: float | None = _safe_float(item.get("price_dollars_per_head") or item.get("price"))
    change_prev_week: float | None = _safe_float(item.get("change_prev_week"))
    change_prev_year: float | None = _safe_float(item.get("change_prev_year"))

    report_title: str = _safe_str(item.get("report_title", ""))
    published_at: str = _safe_str(item.get("published_at", ""))
    report_begin_date: str = _safe_str(item.get("report_begin_date", ""))
    report_end_date: str = _safe_str(item.get("report_end_date", ""))

    if not report_date or not margin_type:
        raise ValueError(f"Missing required fields: report_date={report_date}, margin_type={margin_type}")

    conn.execute(
        """
        INSERT OR IGNORE INTO mars_packer_margins (
            report_date, slug_id, slug_name, report_title, published_at,
            report_begin_date, report_end_date,
            margin_type, price_dollars_per_head,
            change_prev_week, change_prev_year
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_date,
            slug_id,
            slug_name,
            report_title,
            published_at,
            report_begin_date,
            report_end_date,
            margin_type,
            price,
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
    """插入一条 Feedlot Cost 记录。

    MARS API ams_2494 返回格式示例:
    {
        "report_date": "2025-01-03",
        "cost_type": "Total Cost of Gain",
        "cost_category": "Feed",
        "cost_dollars_per_head": 450.00,
        "cost_dollars_per_cwt": 85.50,
        "change_prev_week": 2.00,
        "change_prev_year": 12.00,
        ...
    }
    """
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
            change_prev_week, change_prev_year
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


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
