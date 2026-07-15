"""USDA ERS Feed Grains Yearbook 数据下载适配器。

数据来源：USDA ERS Feed Grains Yearbook (CSV/XLSX)。
拉取玉米、大豆、小麦的 Feed Use, Production, Stocks 数据。

写入 cattle_usa.db 的表 ers_feed_grains。

环境变量：
- 无需额外 API Key（公开 CSV/XLSX 下载）

迁移模式：遵循现有 adapter 的函数式模式（参考 nass_cold_storage_adapter.py）。
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

# ━━━ 数据源配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA ERS Feed Grains Yearbook 公开 CSV 端点
ERS_FEED_GRAINS_BASE_URL: str = "https://www.ers.usda.gov/webdocs/DataFiles/48748/FeedGrainsYearbookTables.csv"

# 关注的商品 + 指标
FEED_GRAIN_COMMODITIES: list[str] = ["Corn", "Sorghum", "Barley", "Oats", "Wheat"]

# 关注的指标关键词（CSV 列名中的匹配）
FEED_GRAIN_METRICS: list[str] = [
    "Feed and residual use",
    "Production",
    "Ending stocks",
    "Supply, total",
    "Exports",
    "Imports",
]

HTTP_TIMEOUT: int = 60

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_ERS_FEED_GRAINS_DDL: str = """
CREATE TABLE IF NOT EXISTS ers_feed_grains (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    commodity TEXT NOT NULL,
    metric TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    year INTEGER NOT NULL,
    value REAL,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(commodity, metric, year)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_ers_feed_grains(source_db_path: str) -> dict[str, int]:
    """从 USDA ERS Feed Grains Yearbook CSV 拉取饲料谷物数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    db_path = Path(source_db_path)
    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row

    try:
        conn.execute(_ERS_FEED_GRAINS_DDL)
        conn.commit()

        timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            logger.info("ERS Feed Grains: fetching CSV from %s", ERS_FEED_GRAINS_BASE_URL)

            try:
                async with session.get(ERS_FEED_GRAINS_BASE_URL) as resp:
                    if resp.status != 200:
                        logger.warning(
                            "ERS Feed Grains: HTTP %d from %s",
                            resp.status,
                            ERS_FEED_GRAINS_BASE_URL,
                        )
                        total_errors += 1
                        return {
                            "inserted": 0,
                            "skipped": 0,
                            "errors": total_errors,
                        }
                    csv_text: str = await resp.text()

                inserted, skipped, errors = _parse_and_insert_feed_grains(
                    conn=conn,
                    csv_text=csv_text,
                    source_url=ERS_FEED_GRAINS_BASE_URL,
                )
                total_inserted += inserted
                total_skipped += skipped
                total_errors += errors

            except aiohttp.ClientError as exc:
                logger.warning("ERS Feed Grains: HTTP error: %s", exc)
                total_errors += 1
            except Exception as exc:
                logger.exception("ERS Feed Grains: unexpected error: %s", exc)
                total_errors += 1

    finally:
        conn.close()

    logger.info(
        "ERS Feed Grains fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ CSV 解析与插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_and_insert_feed_grains(
    conn: sqlite3.Connection,
    csv_text: str,
    source_url: str,
) -> tuple[int, int, int]:
    """解析 CSV 文本并逐行插入 ers_feed_grains 表。

    解析 USDA ERS Feed Grains Yearbook CSV 格式：
    - 第一行为列头
    - 每行可能包含年份、商品、指标组合

    Returns:
        (inserted, skipped, errors)
    """
    import csv
    from io import StringIO

    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    reader = csv.reader(StringIO(csv_text))
    rows: list[list[str]] = list(reader)

    if len(rows) < 2:
        logger.warning("ERS Feed Grains: CSV has fewer than 2 rows, skipping")
        return inserted, skipped, errors

    # 尝试解析列头，找到年份列和指标列
    header: list[str] = [h.strip() for h in rows[0]]
    year_col_indices: list[int] = []
    for idx, col_name in enumerate(header):
        col_lower = col_name.lower()
        if col_lower.startswith("20") or col_lower.startswith("19"):
            # 列名本身是年份
            try:
                int(col_name[:4])
                year_col_indices.append(idx)
            except ValueError:
                pass
        elif "year" in col_lower or "marketing year" in col_lower:
            year_col_indices.append(idx)

    commodity_col_idx: int = -1
    metric_col_idx: int = -1
    unit_col_idx: int = -1

    for idx, col_name in enumerate(header):
        col_lower = col_name.lower()
        if "commodity" in col_lower or "item" in col_lower or "crop" in col_lower:
            commodity_col_idx = idx
        elif (
            "metric" in col_lower or "attribute" in col_lower or "description" in col_lower or "unit_desc" in col_lower
        ):
            if metric_col_idx == -1:
                metric_col_idx = idx
        elif "unit" in col_lower:
            unit_col_idx = idx

    # 如果找不到年份列，假设第一列为描述列，后续为年份
    if not year_col_indices:
        for idx in range(1, len(header)):
            try:
                int(header[idx][:4])
                year_col_indices.append(idx)
            except (ValueError, IndexError):
                pass

    fetched_at: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for row in rows[1:]:
        if not row or all(cell.strip() == "" for cell in row):
            continue

        # 填充到与 header 等长
        padded_row: list[str] = list(row)
        while len(padded_row) < len(header):
            padded_row.append("")

        commodity: str = (
            padded_row[commodity_col_idx].strip()
            if commodity_col_idx >= 0 and commodity_col_idx < len(padded_row)
            else ""
        )
        metric: str = (
            padded_row[metric_col_idx].strip() if metric_col_idx >= 0 and metric_col_idx < len(padded_row) else ""
        )

        # 如果只有一列描述列，尝试从中解析
        if not commodity and not metric and len(padded_row) > 0:
            first_col = padded_row[0].strip()
            # 尝试从描述列中拆分 commodity 和 metric
            for comm in FEED_GRAIN_COMMODITIES:
                if comm.lower() in first_col.lower():
                    commodity = comm
                    # 其余部分作为 metric
                    remaining = first_col.lower().replace(comm.lower(), "").strip(" ,-;:")
                    if remaining:
                        metric = remaining
                    break
            if not commodity:
                # 回退：整个第一列作为 metric
                metric = first_col
                commodity = "Feed Grains"

        unit: str = padded_row[unit_col_idx].strip() if unit_col_idx >= 0 and unit_col_idx < len(padded_row) else ""
        if not unit:
            unit = "Million bushels"

        # 遍历年份列
        for year_idx in year_col_indices:
            if year_idx >= len(padded_row):
                continue

            try:
                year: int = int(header[year_idx][:4])
            except (ValueError, IndexError):
                continue

            value_str: str = padded_row[year_idx].strip()
            if not value_str or value_str in ("NA", "N/A", "-", ""):
                continue

            value: float | None = _safe_float(value_str)
            if value is None:
                continue

            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ers_feed_grains (
                        commodity, metric, unit, year, value, source_url, fetched_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (commodity, metric, unit, year, value, source_url, fetched_at),
                )
                if conn.total_changes > 0:
                    inserted += 1
                else:
                    skipped += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.warning("ERS Feed Grains: insert error: %s", exc)
                errors += 1

    conn.commit()
    return inserted, skipped, errors


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _safe_float(val: Any) -> float | None:
    """安全转换为浮点数。"""
    if val is None:
        return None
    try:
        cleaned = str(val).replace(",", "").replace("$", "").replace("%", "").strip()
        return float(cleaned)
    except (TypeError, ValueError):
        return None
