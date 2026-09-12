"""NASS Cattle Inventory 数据下载适配器。

数据来源：USDA NASS Quick Stats API。
拉取 Cattle Inventory 和 Calf Crop 数据。

写入 cattle_usa.db 的表 nass_cattle_inventory。

环境变量：
- USDA_NASS_API_KEY: USDA NASS Quick Stats API 密钥（必须，否则 WARNING 跳过）

迁移模式：遵循现有 adapter 的函数式模式（参考 nass_cold_storage_adapter.py）。

2026-07-15 修复：
- 移除 short_desc API 参数（NASS API 需要完全匹配，改为客户端过滤）
- 查询从 4 个合并为 2 个（INVENTORY + PRODUCTION）
- INVENTORY 查询改用 requests + asyncio.to_thread（NASS 服务器响应极慢，
  实测 aiohttp 600s total 仍超时；requests 的超时机制更可靠）
- 添加 year__GE=2000 + year__LE=2025 限制减少返回数据量
"""

from __future__ import annotations

import asyncio
import logging
import os as _os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp
import requests

from backend.core.ssrf import guard_url, guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_year,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

# ━━━ NASS API 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NASS_BASE_URL: str = "https://quickstats.nass.usda.gov/api/api_GET"

# Cattle Inventory 查询配置
# NASS API 的 short_desc 参数需要完全匹配，因此改为先拉取全量数据再客户端过滤。
# 只做 2 个 API 调用（INVENTORY + PRODUCTION），然后客户端按关键词过滤。
# filter_keywords 会在 short_desc 中进行子串匹配。
CATTLE_INVENTORY_QUERIES: list[dict[str, str]] = [
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "INVENTORY",
        "filter_keywords": "INVENTORY",
        "label": "牛只存栏 (Inventory)",
    },
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "PRODUCTION",
        "filter_keywords": "PRODUCTION",
        "label": "牛肉产量 (Production)",
    },
]

# v2.2 新增: Cattle on Feed 查询
# NASS Cattle on Feed 报告使用三个 statisticat_desc：
# - INVENTORY: 育肥牛存栏（月初/月末）
# - PLACED ON FEED: 投放育肥（本月新进入育肥场的牛）
# - MARKETINGS: 出栏销售（从育肥场售出屠宰的牛）
# 原先仅查 INVENTORY 导致 32 行全为抑制码 (D)/(Z)/(NA)，value=NULL
CATTLE_ON_FEED_QUERIES: list[dict[str, str]] = [
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "INVENTORY",
        "filter_keywords": "CATTLE, ON FEED",
        "label": "育肥牛存栏 (Cattle on Feed Inventory)",
    },
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "PLACED ON FEED",
        "filter_keywords": "CATTLE",
        "label": "育肥牛投放 (Cattle Placed on Feed)",
    },
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "MARKETINGS",
        "filter_keywords": "CATTLE, ON FEED",
        "label": "育肥牛出栏 (Cattle on Feed Marketings)",
    },
]

# NASS 抑制码集合 — 这些值表示数据被隐藏/不可用，不应写入 DB
# (D) = Withheld to avoid disclosing data for individual operations
# (Z) = Less than half the rounding unit
# (NA) = Not available
# (H) = Coefficient of variation >= 10% and < 15%
# (S) = Coefficient of variation >= 5% and < 10%
# (F) = Few reports, coefficient of variation >= 15%
NASS_SUPPRESSION_CODES: frozenset[str] = frozenset({
    "(D)", "(Z)", "(NA)", "(H)", "(S)", "(F)",
    "(D) ", "(Z) ", "(NA) ", "(H) ", "(S) ", "(F) ",
    "D", "Z", "NA", "H", "S", "F",
})

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_NASS_CATTLE_INVENTORY_DDL: str = """
CREATE TABLE IF NOT EXISTS nass_cattle_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    period_type TEXT NOT NULL DEFAULT 'ANNUAL',
    period_desc TEXT NOT NULL DEFAULT 'YEAR',
    commodity_desc TEXT NOT NULL DEFAULT 'CATTLE',
    short_desc TEXT NOT NULL,
    statisticcat_desc TEXT NOT NULL,
    unit_desc TEXT NOT NULL DEFAULT '',
    value REAL,
    state_name TEXT NOT NULL DEFAULT 'US TOTAL',
    state_alpha TEXT NOT NULL DEFAULT 'US',
    reference_period_desc TEXT NOT NULL DEFAULT '',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(year, period_desc, commodity_desc, short_desc, statisticcat_desc, state_name)
)
"""

# v2.2 新增: Cattle on Feed 表
_NASS_CATTLE_ON_FEED_DDL: str = """
CREATE TABLE IF NOT EXISTS nass_cattle_on_feed (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    period_type TEXT NOT NULL DEFAULT 'ANNUAL',
    period_desc TEXT NOT NULL DEFAULT 'YEAR',
    commodity_desc TEXT NOT NULL DEFAULT 'CATTLE',
    short_desc TEXT NOT NULL,
    statisticcat_desc TEXT NOT NULL,
    unit_desc TEXT NOT NULL DEFAULT '',
    value REAL,
    state_name TEXT NOT NULL DEFAULT 'US TOTAL',
    state_alpha TEXT NOT NULL DEFAULT 'US',
    reference_period_desc TEXT NOT NULL DEFAULT '',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(year, period_desc, commodity_desc, short_desc, statisticcat_desc, state_name)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_nass_cattle_inventory(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA NASS Quick Stats API 拉取 Cattle Inventory 数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    # 确保 .env 已加载
    from backend.src.apps.crawler.cattle_global.infrastructure.shared.config import _load_env

    _load_env()

    api_key: str | None = _os.environ.get("USDA_NASS_API_KEY")
    if not api_key:
        logger.warning(
            "NASS Cattle Inventory: USDA_NASS_API_KEY environment variable not set, "
            "skipping download (graceful degradation)"
        )
        return {"inserted": 0, "skipped": 0, "errors": 0}

    db_path = Path(source_db_path)
    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.row_factory = sqlite3.Row

    try:
        conn.execute(_NASS_CATTLE_INVENTORY_DDL)
        conn.execute(_NASS_CATTLE_ON_FEED_DDL)
        conn.commit()

        # 增量：时间窗口检查（年度数据，24h 间隔）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "nass_cattle_inventory", min_interval_hours=24):
                    logger.info("NASS Cattle Inventory: skipped due to recent fetch within 24h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("NASS Cattle Inventory: time-window check failed, proceeding: %s", exc)

        # NASS INVENTORY 查询返回 2.7MB JSON，服务器响应极慢（实测 >300s）
        # 使用 total=600 + sock_read=300 确保有足够时间读取完整响应
        timeout = aiohttp.ClientTimeout(total=600, connect=60, sock_read=300)

        async with guarded_session(timeout=timeout) as session:
            for query_info in CATTLE_INVENTORY_QUERIES:
                label: str = query_info["label"]

                logger.info("NASS Cattle Inventory: fetching %s", label)

                try:
                    inserted, skipped, errors = await _fetch_cattle_inventory_query(
                        session=session,
                        api_key=api_key,
                        query_info=query_info,
                        conn=conn,
                        full_refresh=full_refresh,
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    total_errors += errors
                    logger.info(
                        "NASS Cattle Inventory %s: inserted=%d, skipped=%d, errors=%d",
                        label,
                        inserted,
                        skipped,
                        errors,
                    )
                except Exception as exc:
                    logger.exception("NASS Cattle Inventory %s: fetch failed: %s", label, exc)
                    total_errors += 1

            # v2.2: Cattle on Feed 查询
            for query_info in CATTLE_ON_FEED_QUERIES:
                label: str = query_info["label"]
                logger.info("NASS Cattle on Feed: fetching %s", label)
                try:
                    inserted, skipped, errors = await _fetch_cattle_on_feed_query(
                        session=session,
                        api_key=api_key,
                        query_info=query_info,
                        conn=conn,
                        full_refresh=full_refresh,
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    total_errors += errors
                    logger.info(
                        "NASS Cattle on Feed %s: inserted=%d, skipped=%d, errors=%d",
                        label, inserted, skipped, errors,
                    )
                except Exception as exc:
                    logger.exception("NASS Cattle on Feed %s: fetch failed: %s", label, exc)
                    total_errors += 1

        # 记录获取元数据
        try:
            last_year = get_last_year(conn, "nass_cattle_inventory", "year")
            record_fetch_meta(conn, "nass_cattle_inventory", last_date=str(last_year) if last_year else None)
        except Exception as exc:
            logger.debug("NASS Cattle Inventory: failed to record fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "NASS Cattle Inventory fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 单查询拉取 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_cattle_inventory_query(
    session: aiohttp.ClientSession,
    api_key: str,
    query_info: dict[str, str],
    conn: sqlite3.Connection,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """拉取单个 Cattle Inventory 查询的数据。

    不再使用 short_desc 参数（NASS API 需要完全匹配），
    而是拉取 commodity_desc + statisticcat_desc 的全量数据后客户端过滤。

    INVENTORY 查询返回 ~2.7MB JSON，NASS 服务器响应极慢（实测 >10min），
    使用 requests + asyncio.to_thread 替代 aiohttp 以避免超时。

    Returns:
        (inserted, skipped, errors)
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    commodity_desc: str = query_info["commodity_desc"]
    statisticcat_desc: str = query_info["statisticcat_desc"]
    filter_keywords: str = query_info["filter_keywords"]

    # 增量：查询已有最新年份，调整 year__GE 参数仅获取新数据
    min_year: int = 2000
    last_year: int | None = None
    if not full_refresh:
        try:
            last_year = get_last_year(conn, "nass_cattle_inventory", "year")
            if last_year is not None:
                min_year = last_year + 1
        except Exception:
            last_year = None

    params: dict[str, str] = {
        "key": api_key,
        "commodity_desc": commodity_desc,
        "statisticcat_desc": statisticcat_desc,
        "format": "JSON",
        "state_alpha": "US",
        "year__GE": str(min_year),
        "year__LE": str(datetime.now().year),
    }

    try:
        # INVENTORY 查询使用 requests（NASS 服务器响应极慢，aiohttp 超时）
        # PRODUCTION 等小查询继续使用 aiohttp
        if statisticcat_desc == "INVENTORY":
            data = await asyncio.to_thread(_fetch_nass_sync, NASS_BASE_URL, params)
        else:
            async with session.get(NASS_BASE_URL, params=params) as resp:
                if resp.status != 200:
                    logger.warning(
                        "NASS Cattle Inventory: HTTP %d for %s / %s",
                        resp.status,
                        commodity_desc,
                        statisticcat_desc,
                    )
                    errors += 1
                    return inserted, skipped, errors
                data = await resp.json()

        results: list[dict[str, Any]] = data.get("data", [])
        if not results:
            logger.info("NASS Cattle Inventory: no data for %s / %s", commodity_desc, statisticcat_desc)
            return inserted, skipped, errors

        # 客户端过滤：short_desc 中包含 filter_keywords
        filtered: list[dict[str, Any]] = [
            item for item in results if filter_keywords in str(item.get("short_desc", ""))
        ]

        logger.info(
            "NASS Cattle Inventory: %d total, %d after filter '%s'",
            len(results),
            len(filtered),
            filter_keywords,
        )

        for item in filtered:
            # 增量跳过：跳过已存在的年份
            if last_year is not None:
                item_year = _safe_int(item.get("year", 0))
                if item_year and item_year <= last_year:
                    skipped += 1
                    continue
            try:
                _insert_cattle_inventory(conn, item)
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.warning("NASS Cattle Inventory: insert error for item: %s", exc)
                errors += 1

        conn.commit()

    except aiohttp.ClientError as exc:
        logger.warning("NASS Cattle Inventory: HTTP error for %s/%s: %s", commodity_desc, statisticcat_desc, exc)
        errors += 1
    except Exception as exc:
        logger.warning("NASS Cattle Inventory: unexpected error for %s/%s: %s", commodity_desc, statisticcat_desc, exc)
        errors += 1

    return inserted, skipped, errors


# v2.2: Cattle on Feed 查询
async def _fetch_cattle_on_feed_query(
    session: aiohttp.ClientSession,
    api_key: str,
    query_info: dict[str, str],
    conn: sqlite3.Connection,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """拉取 Cattle on Feed 数据并写入 nass_cattle_on_feed 表。"""
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    commodity_desc: str = query_info["commodity_desc"]
    statisticcat_desc: str = query_info["statisticcat_desc"]
    filter_keywords: str = query_info["filter_keywords"]

    # 增量：查询已有最新年份，调整 year__GE 参数仅获取新数据
    min_year: int = 2000
    last_year: int | None = None
    if not full_refresh:
        try:
            last_year = get_last_year(conn, "nass_cattle_on_feed", "year")
            if last_year is not None:
                min_year = last_year + 1
        except Exception:
            last_year = None

    params: dict[str, str] = {
        "key": api_key,
        "commodity_desc": commodity_desc,
        "statisticcat_desc": statisticcat_desc,
        "format": "JSON",
        "state_alpha": "US",
        "year__GE": str(min_year),
        "year__LE": str(datetime.now().year),
    }

    try:
        data = await asyncio.to_thread(_fetch_nass_sync, NASS_BASE_URL, params)

        results: list[dict[str, Any]] = data.get("data", [])
        if not results:
            logger.info("NASS Cattle on Feed: no data for %s", filter_keywords)
            return inserted, skipped, errors

        filtered: list[dict[str, Any]] = [
            item for item in results if filter_keywords in str(item.get("short_desc", ""))
        ]

        logger.info(
            "NASS Cattle on Feed: %d total, %d after filter '%s'",
            len(results), len(filtered), filter_keywords,
        )

        # 过滤 NASS 抑制码记录（(D)/(Z)/(NA)/(H) 等 → value=NULL 无意义）
        clean: list[dict[str, Any]] = []
        suppressed: int = 0
        for item in filtered:
            raw_value = str(item.get("Value", "")).strip()
            if raw_value in NASS_SUPPRESSION_CODES:
                suppressed += 1
                continue
            clean.append(item)

        if suppressed > 0:
            logger.warning(
                "NASS Cattle on Feed: %d records suppressed (NASS codes: D/Z/NA/H/S/F), "
                "%d records with valid values",
                suppressed, len(clean),
            )

        for item in clean:
            # 增量跳过：跳过已存在的年份
            if last_year is not None:
                item_year = _safe_int(item.get("year", 0))
                if item_year and item_year <= last_year:
                    skipped += 1
                    continue
            try:
                _insert_cattle_on_feed(conn, item)
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.warning("NASS Cattle on Feed: insert error: %s", exc)
                errors += 1

        conn.commit()

    except Exception as exc:
        logger.warning("NASS Cattle on Feed: error for %s: %s", filter_keywords, exc)
        errors += 1

    return inserted, skipped, errors


def _insert_cattle_on_feed(
    conn: sqlite3.Connection,
    item: dict[str, Any],
) -> None:
    """插入一条 Cattle on Feed 记录。"""
    year: int = _safe_int(item.get("year", 0))
    period_type: str = _safe_str(item.get("period_type", "ANNUAL"))
    period_desc: str = _safe_str(item.get("period_desc", "YEAR"))
    commodity_desc: str = _safe_str(item.get("commodity_desc", "CATTLE"))
    short_desc: str = _safe_str(item.get("short_desc", ""))
    statisticcat_desc: str = _safe_str(item.get("statisticcat_desc", ""))
    unit_desc: str = _safe_str(item.get("unit_desc", ""))
    value: float | None = _safe_float(item.get("Value"))
    state_name: str = _safe_str(item.get("state_name", "US TOTAL"))
    state_alpha: str = _safe_str(item.get("state_alpha", "US"))
    reference_period_desc: str = _safe_str(item.get("reference_period_desc", ""))

    if not year or not period_desc:
        raise ValueError(f"Missing required fields: year={year}, period_desc={period_desc}")

    conn.execute(
        """
        INSERT OR IGNORE INTO nass_cattle_on_feed (
            year, period_type, period_desc,
            commodity_desc, short_desc, statisticcat_desc,
            unit_desc, value,
            state_name, state_alpha,
            reference_period_desc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            year, period_type, period_desc,
            commodity_desc, short_desc, statisticcat_desc,
            unit_desc, value,
            state_name, state_alpha,
            reference_period_desc,
        ),
    )


def _fetch_nass_sync(url: str, params: dict[str, str]) -> dict[str, Any]:
    """同步请求 NASS API（用于 asyncio.to_thread）。

    NASS INVENTORY 查询返回 2.7MB JSON，服务器响应极慢（实测 >10min），
    使用 requests 库的超时机制更可靠。
    """
    import json

    resp = requests.get(guard_url(url), params=params, timeout=600)
    resp.raise_for_status()
    return json.loads(resp.text)


# ━━━ 数据插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_cattle_inventory(
    conn: sqlite3.Connection,
    item: dict[str, Any],
) -> None:
    """插入一条 Cattle Inventory 记录。

    NASS Quick Stats API 返回格式示例:
    {
        "year": "2024",
        "period_type": "ANNUAL",
        "period_desc": "YEAR",
        "commodity_desc": "CATTLE",
        "short_desc": "CATTLE, INVENTORY - NUMBER OF HEAD",
        "statisticcat_desc": "INVENTORY",
        "unit_desc": "HEAD",
        "Value": "89000000",
        "state_name": "US TOTAL",
        "state_alpha": "US",
        "reference_period_desc": "JAN 1",
        ...
    }
    """
    year: int = _safe_int(item.get("year", 0))
    period_type: str = _safe_str(item.get("period_type", "ANNUAL"))
    period_desc: str = _safe_str(item.get("period_desc", "YEAR"))
    commodity_desc: str = _safe_str(item.get("commodity_desc", "CATTLE"))
    short_desc: str = _safe_str(item.get("short_desc", ""))
    statisticcat_desc: str = _safe_str(item.get("statisticcat_desc", ""))
    unit_desc: str = _safe_str(item.get("unit_desc", ""))
    value: float | None = _safe_float(item.get("Value"))
    state_name: str = _safe_str(item.get("state_name", "US TOTAL"))
    state_alpha: str = _safe_str(item.get("state_alpha", "US"))
    reference_period_desc: str = _safe_str(item.get("reference_period_desc", ""))

    if not year or not period_desc:
        raise ValueError(f"Missing required fields: year={year}, period_desc={period_desc}")

    conn.execute(
        """
        INSERT OR IGNORE INTO nass_cattle_inventory (
            year, period_type, period_desc,
            commodity_desc, short_desc, statisticcat_desc,
            unit_desc, value,
            state_name, state_alpha,
            reference_period_desc
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            year,
            period_type,
            period_desc,
            commodity_desc,
            short_desc,
            statisticcat_desc,
            unit_desc,
            value,
            state_name,
            state_alpha,
            reference_period_desc,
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
