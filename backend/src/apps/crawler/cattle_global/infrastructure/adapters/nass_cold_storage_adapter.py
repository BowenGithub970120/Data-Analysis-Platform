"""NASS Cold Storage 数据下载适配器。

数据来源：USDA NASS Quick Stats API。
拉取 Cold Storage（冻肉库存）月度数据。

写入 cattle_usa.db 的新建表 nass_cold_storage。

环境变量：
- USDA_NASS_API_KEY: USDA NASS Quick Stats API 密钥（必须，否则 WARNING 跳过）

修复说明（2026-07-16）：
  NASS Quick Stats API 的 short_desc 参数需要**精确匹配**，不能模糊搜索。
  Cold Storage 的正确 short_desc 格式为：
    "{COMMODITY}, COLD STORAGE, FROZEN - STOCKS, MEASURED IN LB"
  之前的代码使用 "COLD STORAGE" 作为 short_desc 导致返回空数据。
"""

from __future__ import annotations

import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

# ━━━ NASS API 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NASS_BASE_URL: str = "https://quickstats.nass.usda.gov/api/api_GET"

# Cold Storage 查询参数
# short_desc 必须精确匹配 NASS 中的字符串
COLD_STORAGE_COMMODITIES: list[dict[str, str]] = [
    {
        "commodity": "BEEF",
        "desc": "牛肉冻品库存",
        "short_desc": "BEEF, COLD STORAGE, FROZEN - STOCKS, MEASURED IN LB",
    },
    {
        "commodity": "PORK",
        "desc": "猪肉冻品库存",
        "short_desc": "PORK, COLD STORAGE, FROZEN - STOCKS, MEASURED IN LB",
    },
    {
        "commodity": "TURKEYS",
        "desc": "火鸡冻品库存",
        "short_desc": "TURKEYS, COLD STORAGE, FROZEN - STOCKS, MEASURED IN LB",
    },
    {
        "commodity": "CHICKENS",
        "desc": "鸡肉冻品库存",
        "short_desc": "CHICKENS, COLD STORAGE, FROZEN - STOCKS, MEASURED IN LB",
    },
]

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_NASS_COLD_STORAGE_DDL: str = """
CREATE TABLE IF NOT EXISTS nass_cold_storage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    year INTEGER NOT NULL,
    period_type TEXT NOT NULL DEFAULT 'MONTHLY',
    period_desc TEXT NOT NULL,
    commodity_desc TEXT NOT NULL,
    short_desc TEXT NOT NULL,
    statisticcat_desc TEXT NOT NULL DEFAULT 'STORAGE',
    unit_desc TEXT NOT NULL DEFAULT '',
    value REAL,
    state_name TEXT NOT NULL DEFAULT 'US TOTAL',
    state_alpha TEXT NOT NULL DEFAULT 'US',
    reference_period_desc TEXT NOT NULL DEFAULT '',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(year, period_desc, commodity_desc, short_desc, statisticcat_desc, state_name)
)
"""

# Migration: if the table was created with an old schema, drop and recreate it.
_NASS_COLD_STORAGE_MIGRATION: str = """
DROP TABLE IF EXISTS nass_cold_storage;
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_cold_storage(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA NASS Quick Stats API 拉取 Cold Storage 数据并写入源 DB。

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
            "NASS Cold Storage: USDA_NASS_API_KEY environment variable not set, "
            "skipping cold storage download (graceful degradation)"
        )
        return {"inserted": 0, "skipped": 0, "errors": 0}

    db_path = Path(source_db_path)
    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    # 连接源 DB
    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.row_factory = sqlite3.Row

    try:
        # Check if the table has the old schema (no period_type column).
        # If so, drop and recreate with the correct schema.
        cursor = conn.execute("PRAGMA table_info('nass_cold_storage')")
        columns = [row[1] for row in cursor.fetchall()]
        if columns and "period_type" not in columns:
            logger.info("NASS Cold Storage: old table schema detected, migrating...")
            backup_db(str(db_path), "nass_cold_storage_migration")
            conn.execute(_NASS_COLD_STORAGE_MIGRATION)
            conn.commit()

        # 确保表存在（正确 schema）
        conn.execute(_NASS_COLD_STORAGE_DDL)
        conn.commit()

        # 增量：时间窗口检查（避免短时间内重复调用）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "nass_cold_storage", min_interval_hours=12):
                    logger.info("NASS Cold Storage: skipped due to recent fetch within 12h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("NASS Cold Storage: time-window check failed, proceeding: %s", exc)

        timeout = aiohttp.ClientTimeout(total=60)

        async with guarded_session(timeout=timeout) as session:
            for commodity_info in COLD_STORAGE_COMMODITIES:
                commodity: str = commodity_info["commodity"]
                desc: str = commodity_info["desc"]
                short_desc: str = commodity_info["short_desc"]

                logger.info("NASS Cold Storage: fetching %s (%s)", commodity, desc)

                try:
                    inserted, skipped, errors = await _fetch_cold_storage_commodity(
                        session=session,
                        api_key=api_key,
                        commodity=commodity,
                        short_desc=short_desc,
                        conn=conn,
                        full_refresh=full_refresh,
                    )
                    total_inserted += inserted
                    total_skipped += skipped
                    total_errors += errors
                    logger.info(
                        "NASS Cold Storage %s: inserted=%d, skipped=%d, errors=%d",
                        commodity,
                        inserted,
                        skipped,
                        errors,
                    )
                except Exception as exc:
                    logger.exception("NASS Cold Storage %s: fetch failed: %s", commodity, exc)
                    total_errors += 1

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "nass_cold_storage", "year")
            record_fetch_meta(conn, "nass_cold_storage", last_date=last_date)
        except Exception as exc:
            logger.debug("NASS Cold Storage: failed to record fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "NASS Cold Storage fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 单商品拉取 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _fetch_cold_storage_commodity(
    session: aiohttp.ClientSession,
    api_key: str,
    commodity: str,
    short_desc: str,
    conn: sqlite3.Connection,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """拉取单个 commodity 的 Cold Storage 数据。

    Returns:
        (inserted, skipped, errors)
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # 增量：查询已有最新年份，添加 year__GE 参数仅获取新数据
    min_year: int | None = None
    if not full_refresh:
        try:
            _last = get_last_date(conn, "nass_cold_storage", "year")
            if _last:
                min_year = int(_last)
        except Exception:
            min_year = None

    # NASS Quick Stats 参数（short_desc 必须精确匹配）
    params: dict[str, str] = {
        "key": api_key,
        "source_desc": "SURVEY",
        "sector_desc": "ANIMALS & PRODUCTS",
        "commodity_desc": commodity,
        "short_desc": short_desc,
        "format": "JSON",
    }
    if min_year is not None:
        params["year__GE"] = str(min_year)

    try:
        async with session.get(NASS_BASE_URL, params=params) as resp:
            if resp.status != 200:
                logger.warning(
                    "NASS Cold Storage: HTTP %d for commodity %s",
                    resp.status,
                    commodity,
                )
                errors += 1
                return inserted, skipped, errors

            data: dict[str, Any] = await resp.json()

        # NASS API 返回格式: {"data": [...]}
        results: list[dict[str, Any]] = data.get("data", [])
        if not results:
            logger.info("NASS Cold Storage: no data for commodity %s", commodity)
            return inserted, skipped, errors

        for item in results:
            # 增量跳过：跳过早于已有最新年份的记录（安全网）
            if min_year is not None:
                item_year = _safe_int(item.get("year", 0))
                if item_year and item_year < min_year:
                    skipped += 1
                    continue
            try:
                _insert_cold_storage(conn, item)
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.warning("NASS Cold Storage: insert error for item: %s", exc)
                errors += 1

        conn.commit()

    except aiohttp.ClientError as exc:
        logger.warning("NASS Cold Storage: HTTP error for commodity %s: %s", commodity, exc)
        errors += 1
    except Exception as exc:
        logger.warning("NASS Cold Storage: unexpected error for commodity %s: %s", commodity, exc)
        errors += 1

    return inserted, skipped, errors


# ━━━ 数据插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_cold_storage(
    conn: sqlite3.Connection,
    item: dict[str, Any],
) -> None:
    """插入一条 Cold Storage 记录。

    NASS Quick Stats API 实际返回格式（Cold Storage 数据集）:
    {
        "year": 2026,
        "freq_desc": "POINT IN TIME",
        "reference_period_desc": "END OF JAN",   # 实际周期描述
        "begin_code": "01",                        # 月份编码
        "commodity_desc": "BEEF",
        "short_desc": "BEEF, COLD STORAGE, FROZEN - STOCKS, MEASURED IN LB",
        "statisticcat_desc": "STOCKS",             # 实际值为 STOCKS 不是 STORAGE
        "unit_desc": "LB",
        "Value": "427,337,000",                    # 逗号分隔数字
        "state_name": "US TOTAL",
        "state_alpha": "US",
        "location_desc": "US TOTAL",
        ...
    }

    注意：NASS Cold Storage API 的 period_desc 字段始终为空字符串，
    实际周期信息存储在 reference_period_desc（如 "END OF JAN"）和 begin_code 中。
    """
    year: int = _safe_int(item.get("year", 0))
    # NASS Cold Storage API: period_desc is always empty; use reference_period_desc
    period_type: str = _safe_str(item.get("freq_desc", "POINT IN TIME"))
    period_desc: str = _safe_str(item.get("period_desc", ""))
    reference_period_desc: str = _safe_str(item.get("reference_period_desc", ""))
    # Use reference_period_desc as the effective period descriptor
    effective_period: str = period_desc if period_desc else reference_period_desc
    if not effective_period:
        effective_period = _safe_str(item.get("begin_code", ""))

    commodity_desc: str = _safe_str(item.get("commodity_desc", ""))
    short_desc: str = _safe_str(item.get("short_desc", ""))
    statisticcat_desc: str = _safe_str(item.get("statisticcat_desc", "STOCKS"))
    unit_desc: str = _safe_str(item.get("unit_desc", ""))
    value: float | None = _safe_float(item.get("Value"))
    state_name: str = _safe_str(item.get("state_name", "US TOTAL"))
    state_alpha: str = _safe_str(item.get("state_alpha", "US"))

    if not year:
        raise ValueError(f"Missing required field: year={year}")

    conn.execute(
        """
        INSERT OR IGNORE INTO nass_cold_storage (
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
            effective_period,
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
    """安全转换为浮点数，支持逗号分隔的数字格式（如 "427,337,000"）。"""
    if val is None:
        return None
    try:
        # Remove commas from formatted numbers (e.g., "427,337,000" → 427337000.0)
        cleaned = str(val).replace(",", "").strip()
        return float(cleaned)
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
