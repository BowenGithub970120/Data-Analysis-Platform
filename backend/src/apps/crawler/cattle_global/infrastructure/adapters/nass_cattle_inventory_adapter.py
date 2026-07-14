"""NASS Cattle Inventory 数据下载适配器。

数据来源：USDA NASS Quick Stats API。
拉取 Cattle Inventory 和 Calf Crop 数据。

写入 cattle_usa.db 的表 nass_cattle_inventory。

环境变量：
- USDA_NASS_API_KEY: USDA NASS Quick Stats API 密钥（必须，否则 WARNING 跳过）

迁移模式：遵循现有 adapter 的函数式模式（参考 nass_cold_storage_adapter.py）。
"""

from __future__ import annotations

import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# ━━━ NASS API 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

NASS_BASE_URL: str = "https://quickstats.nass.usda.gov/api/api_GET"

# Cattle Inventory 查询配置
CATTLE_INVENTORY_QUERIES: list[dict[str, str]] = [
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "INVENTORY",
        "short_desc_hint": "CATTLE, INVENTORY",
        "label": "牛只存栏 (Inventory)",
    },
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "PRODUCTION",
        "short_desc_hint": "CALF CROP",
        "label": "犊牛产量 (Calf Crop)",
    },
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "INVENTORY",
        "short_desc_hint": "COW INVENTORY",
        "label": "母牛存栏 (Cow Inventory)",
    },
    {
        "commodity_desc": "CATTLE",
        "statisticcat_desc": "INVENTORY",
        "short_desc_hint": "CATTLE ON FEED",
        "label": "育肥牛存栏 (Cattle on Feed)",
    },
]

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


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_nass_cattle_inventory(source_db_path: str) -> dict[str, int]:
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
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row

    try:
        conn.execute(_NASS_CATTLE_INVENTORY_DDL)
        conn.commit()

        timeout = aiohttp.ClientTimeout(total=60)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            for query_info in CATTLE_INVENTORY_QUERIES:
                label: str = query_info["label"]

                logger.info("NASS Cattle Inventory: fetching %s", label)

                try:
                    inserted, skipped, errors = await _fetch_cattle_inventory_query(
                        session=session,
                        api_key=api_key,
                        query_info=query_info,
                        conn=conn,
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
                    logger.exception(
                        "NASS Cattle Inventory %s: fetch failed: %s", label, exc
                    )
                    total_errors += 1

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
) -> tuple[int, int, int]:
    """拉取单个 Cattle Inventory 查询的数据。

    Returns:
        (inserted, skipped, errors)
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    commodity_desc: str = query_info["commodity_desc"]
    statisticcat_desc: str = query_info["statisticcat_desc"]
    short_desc_hint: str = query_info["short_desc_hint"]

    params: dict[str, str] = {
        "key": api_key,
        "commodity_desc": commodity_desc,
        "statisticcat_desc": statisticcat_desc,
        "short_desc": short_desc_hint,
        "format": "JSON",
        "state_alpha": "US",
    }

    try:
        async with session.get(NASS_BASE_URL, params=params) as resp:
            if resp.status != 200:
                logger.warning(
                    "NASS Cattle Inventory: HTTP %d for %s",
                    resp.status,
                    short_desc_hint,
                )
                errors += 1
                return inserted, skipped, errors

            data: dict[str, Any] = await resp.json()

        results: list[dict[str, Any]] = data.get("data", [])
        if not results:
            logger.info(
                "NASS Cattle Inventory: no data for %s", short_desc_hint
            )
            return inserted, skipped, errors

        for item in results:
            try:
                _insert_cattle_inventory(conn, item)
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.warning(
                    "NASS Cattle Inventory: insert error for item: %s", exc
                )
                errors += 1

        conn.commit()

    except aiohttp.ClientError as exc:
        logger.warning(
            "NASS Cattle Inventory: HTTP error for %s: %s", short_desc_hint, exc
        )
        errors += 1
    except Exception as exc:
        logger.warning(
            "NASS Cattle Inventory: unexpected error for %s: %s", short_desc_hint, exc
        )
        errors += 1

    return inserted, skipped, errors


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
        raise ValueError(
            f"Missing required fields: year={year}, period_desc={period_desc}"
        )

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
