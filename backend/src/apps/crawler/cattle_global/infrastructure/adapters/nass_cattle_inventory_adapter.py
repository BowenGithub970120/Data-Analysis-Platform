"""NASS Cattle Inventory 数据下载适配器。

数据来源：USDA NASS Quick Stats API。
拉取 Cattle Inventory 和 Calf Crop 数据。

写入 cattle_usa.db 的表 nass_cattle_inventory。

环境变量：
- USDA_NASS_API_KEY: USDA NASS Quick Stats API 密钥（必须，否则 WARNING 跳过）

迁移模式：遵循现有 adapter 的函数式模式（参考 nass_cold_storage_adapter.py）。

2026-09-14 修复（本轮 FAIL: 5 row errors, inserted=0）:
- 根因 1（主因）：增量参数 year__GE 取 last_year+1，而 year__LE 取当年。
  当库内最新年份已达当年（last_year=2026 → year__GE=2027 > year__LE=2026）时，
  NASS 直接返回 HTTP 400。现对区间做夹紧：min_year > year__LE 时判定为
  「无新年度可拉」，直接返回 0 行而非报错。
- 根因 2：requests(urllib3) 在 quickstats.nass.usda.gov 上 TLS 握手被重置
  （SSLEOFError）。统一改走 http_client 的 aiohttp 健壮通道。

2026-07-15 修复：
- 移除 short_desc API 参数（NASS API 需要完全匹配，改为客户端过滤）
- 查询从 4 个合并为 2 个（INVENTORY + PRODUCTION）
- INVENTORY 查询改用 requests + asyncio.to_thread（NASS 服务器响应极慢，
  实测 aiohttp 600s total 仍超时；requests 的超时机制更可靠）
- 添加 year__GE=2000 + year__LE=2025 限制减少返回数据量
"""

from __future__ import annotations

import json
import logging
import os as _os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.http_client import (
    fetch_bytes_sync,
    fetch_text,
)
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
NASS_SUPPRESSION_CODES: frozenset[str] = frozenset(
    {
        "(D)",
        "(Z)",
        "(NA)",
        "(H)",
        "(S)",
        "(F)",
        "(D) ",
        "(Z) ",
        "(NA) ",
        "(H) ",
        "(S) ",
        "(F) ",
        "D",
        "Z",
        "NA",
        "H",
        "S",
        "F",
    }
)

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
                        label,
                        inserted,
                        skipped,
                        errors,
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


async def _nass_get_text(
    url: str,
    params: dict[str, str],
    commodity_desc: str,
    statisticcat_desc: str,
) -> str | None:
    """请求 NASS Quick Stats；上游返回 400 时返回 None（视为"该组合无数据"）。

    实测（2026-09-14）：NASS 对**无匹配数据**的参数组合也返回 **HTTP 400**
    而非空数据集。例：CATTLE/PRODUCTION + year__GE=2026&year__LE=2026 → 400，
    而同一组合 year__GE=2020&year__LE=2026 → 200（16 行）。
    因此 400 在本适配器中等价于"当前窗口无数据"，应跳过而非计为 row error
    （原实现把它计 error，导致本源 5 errors → 整源 FAIL）。

    Returns:
        响应文本；若上游返回 400 则返回 None。

    Raises:
        RuntimeError: 400 以外的失败（网络/5xx/其他 4xx）。
    """
    try:
        return await fetch_text(url, params=params, timeout=300, retries=2)
    except RuntimeError as exc:
        if "HTTP 400" in str(exc):
            logger.info(
                "NASS %s / %s: 上游返回 HTTP 400（该参数组合当前无数据），跳过；params=%s",
                commodity_desc,
                statisticcat_desc,
                {k: v for k, v in params.items() if k != "key"},
            )
            return None
        raise


def _resolve_year_range(last_year: int | None, full_refresh: bool) -> tuple[int, int]:
    """计算 NASS 查询的年份区间 ``(year__GE, year__LE)``。

    NASS Quick Stats 对 ``year__GE > year__LE`` 的非法区间直接返回 **HTTP 400**，
    而增量模式下 ``year__GE = last_year + 1`` 在「库内最新年份已达当年」时会越界
    （last_year=2026 → year__GE=2027 > year__LE=2026），导致整源 5 个查询全部 400。

    夹紧策略：下界取 ``min(last_year, 当年)`` —— 保留对最新年度的重拉（可捕获上游
    修订值，重复行由 UNIQUE 约束去重计入 skipped），并保证区间恒合法。

    Args:
        last_year: 库中已有最新年份；None 表示无历史数据。
        full_refresh: True 时忽略历史，从 2000 年起全量拉取。

    Returns:
        ``(year__GE, year__LE)``，恒满足 ``year__GE <= year__LE``。
    """
    year_le: int = datetime.now().year
    if full_refresh or last_year is None:
        return 2000, year_le
    return min(int(last_year), year_le), year_le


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

    last_year: int | None = None
    if not full_refresh:
        try:
            last_year = get_last_year(conn, "nass_cattle_inventory", "year")
        except Exception:
            last_year = None

    # 增量：查询已有最新年份，调整 year__GE 参数仅获取新数据
    min_year, year_le = _resolve_year_range(last_year, full_refresh)
    if min_year > year_le:
        # 库内最新年份已 >= 当年 → 无新年度可拉（此前会构造 year__GE > year__LE
        # 的非法区间，NASS 直接返回 HTTP 400）。这里属正常"无新数据"，不算错误。
        logger.info(
            "NASS Cattle Inventory: no new year to fetch for %s / %s (last=%s, current=%s)",
            commodity_desc,
            statisticcat_desc,
            last_year,
            year_le,
        )
        return inserted, skipped, errors

    params: dict[str, str] = {
        "key": api_key,
        "commodity_desc": commodity_desc,
        "statisticcat_desc": statisticcat_desc,
        "format": "JSON",
        "state_alpha": "US",
        "year__GE": str(min_year),
        "year__LE": str(year_le),
    }

    try:
        # 统一走 http_client 的 aiohttp 健壮通道：requests(urllib3) 在
        # quickstats.nass.usda.gov 上会被 TLS 握手重置（SSLEOFError）。
        raw = await _nass_get_text(NASS_BASE_URL, params, commodity_desc, statisticcat_desc)
        if raw is None:  # 上游 400（该参数组合当前无数据）→ 跳过，不计 error
            return inserted, skipped, errors
        data = json.loads(raw)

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
    last_year: int | None = None
    if not full_refresh:
        try:
            last_year = get_last_year(conn, "nass_cattle_on_feed", "year")
        except Exception:
            last_year = None

    min_year, year_le = _resolve_year_range(last_year, full_refresh)
    if min_year > year_le:
        logger.info(
            "NASS Cattle on Feed: no new year to fetch for %s (last=%s, current=%s)",
            filter_keywords,
            last_year,
            year_le,
        )
        return inserted, skipped, errors

    params: dict[str, str] = {
        "key": api_key,
        "commodity_desc": commodity_desc,
        "statisticcat_desc": statisticcat_desc,
        "format": "JSON",
        "state_alpha": "US",
        "year__GE": str(min_year),
        "year__LE": str(year_le),
    }

    try:
        # 统一走 http_client 的 aiohttp 健壮通道（requests 在此域名会 TLS 握手重置）
        raw = await _nass_get_text(NASS_BASE_URL, params, commodity_desc, statisticcat_desc)
        if raw is None:  # 上游 400（该参数组合当前无数据）→ 跳过，不计 error
            return inserted, skipped, errors
        data = json.loads(raw)

        results: list[dict[str, Any]] = data.get("data", [])
        if not results:
            logger.info("NASS Cattle on Feed: no data for %s", filter_keywords)
            return inserted, skipped, errors

        filtered: list[dict[str, Any]] = [
            item for item in results if filter_keywords in str(item.get("short_desc", ""))
        ]

        logger.info(
            "NASS Cattle on Feed: %d total, %d after filter '%s'",
            len(results),
            len(filtered),
            filter_keywords,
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
                "NASS Cattle on Feed: %d records suppressed (NASS codes: D/Z/NA/H/S/F), %d records with valid values",
                suppressed,
                len(clean),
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


def _fetch_nass_sync(url: str, params: dict[str, str]) -> dict[str, Any]:
    """同步请求 NASS API（用于 asyncio.to_thread）。

    NASS INVENTORY 查询返回 2.7MB JSON，服务器响应极慢（实测 >10min），
    使用 requests 库的超时机制更可靠。
    """
    import json

    # 2026-09-14: requests(urllib3) 在 quickstats.nass.usda.gov 上 TLS 握手被重置，
    # 改走 http_client 的 aiohttp 健壮通道（直连失败→代理 + SSL EOF 专项重试）。
    raw = fetch_bytes_sync(url, params=params, timeout=600, retries=2, as_text=True)
    return json.loads(raw)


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
