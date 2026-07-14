"""US Drought Monitor 数据下载适配器。

数据来源：US Drought Monitor (https://droughtmonitor.unl.edu)。
拉取 D0-D4 各等级干旱面积百分比数据。

写入 cattle_usa.db 的表 us_drought_monitor。

环境变量：
- 无需额外 API Key（公开 CSV 下载）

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

# US Drought Monitor 公开 CSV 端点
# 格式: https://droughtmonitor.unl.edu/data/csv/current/USDM_current.csv
US_DROUGHT_CSV_URL: str = (
    "https://droughtmonitor.unl.edu/DmData/DataDownload/Statistics/csv/USDMStatistics.csv"
)

# 备选 URL（更直接的当前数据）
US_DROUGHT_CURRENT_URL: str = (
    "https://droughtmonitor.unl.edu/data/csv/current/USDM_current.csv"
)

# 干旱等级映射
DROUGHT_LEVELS: dict[str, str] = {
    "D0": "异常干燥 (Abnormally Dry)",
    "D1": "中度干旱 (Moderate Drought)",
    "D2": "严重干旱 (Severe Drought)",
    "D3": "极端干旱 (Extreme Drought)",
    "D4": "异常干旱 (Exceptional Drought)",
    "None": "无干旱 (None)",
}

HTTP_TIMEOUT: int = 60

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_US_DROUGHT_MONITOR_DDL: str = """
CREATE TABLE IF NOT EXISTS us_drought_monitor (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_start TEXT NOT NULL,
    week_end TEXT NOT NULL,
    drought_level TEXT NOT NULL,
    area_pct REAL NOT NULL,
    area_sqmi REAL DEFAULT 0,
    total_area_pct REAL DEFAULT 0,
    population_affected INTEGER DEFAULT 0,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(week_start, drought_level)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_us_drought(source_db_path: str) -> dict[str, int]:
    """从 US Drought Monitor CSV 拉取干旱数据并写入源 DB。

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
        conn.execute(_US_DROUGHT_MONITOR_DDL)
        conn.commit()

        timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            csv_text: str | None = None
            source_url: str = US_DROUGHT_CURRENT_URL

            # 尝试主 URL（当前数据）
            try:
                async with session.get(US_DROUGHT_CURRENT_URL) as resp:
                    if resp.status == 200:
                        csv_text = await resp.text()
                        logger.info(
                            "US Drought: downloaded CSV from %s (%d chars)",
                            US_DROUGHT_CURRENT_URL,
                            len(csv_text),
                        )
                    else:
                        logger.warning(
                            "US Drought: HTTP %d from %s",
                            resp.status,
                            US_DROUGHT_CURRENT_URL,
                        )
            except aiohttp.ClientError as exc:
                logger.warning("US Drought: primary URL failed: %s", exc)

            # 备选 URL（历史统计）
            if csv_text is None:
                source_url = US_DROUGHT_CSV_URL
                try:
                    async with session.get(US_DROUGHT_CSV_URL) as resp:
                        if resp.status == 200:
                            csv_text = await resp.text()
                            logger.info(
                                "US Drought: downloaded CSV from alt %s (%d chars)",
                                US_DROUGHT_CSV_URL,
                                len(csv_text),
                            )
                        else:
                            logger.warning(
                                "US Drought: HTTP %d from %s",
                                resp.status,
                                US_DROUGHT_CSV_URL,
                            )
                except aiohttp.ClientError as exc:
                    logger.warning("US Drought: alt URL failed: %s", exc)

            if csv_text is None:
                logger.warning(
                    "US Drought: could not download CSV from any source, "
                    "gracefully skipping"
                )
                return {"inserted": 0, "skipped": 0, "errors": 0}

            # 解析 CSV
            inserted, skipped, errors = _parse_drought_csv_and_insert(
                conn=conn,
                csv_text=csv_text,
                source_url=source_url,
            )
            total_inserted += inserted
            total_skipped += skipped
            total_errors += errors

    finally:
        conn.close()

    logger.info(
        "US Drought Monitor fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ CSV 解析与插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_drought_csv_and_insert(
    conn: sqlite3.Connection,
    csv_text: str,
    source_url: str,
) -> tuple[int, int, int]:
    """解析 US Drought Monitor CSV 并逐行插入 us_drought_monitor 表。

    CSV 格式示例:
    ReleaseDate,Week,Nothing,D0,D1,D2,D3,D4,D0-D4,...
    2024-01-02,01/02/2024,45.2,25.3,15.1,8.2,4.1,2.1,54.8,...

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
        logger.warning("US Drought: CSV has fewer than 2 rows, skipping")
        return inserted, skipped, errors

    header: list[str] = [h.strip() for h in rows[0]]
    header_lower: list[str] = [h.lower() for h in header]

    # 查找关键列索引
    release_date_idx: int = -1
    week_idx: int = -1
    d0_idx: int = -1
    d1_idx: int = -1
    d2_idx: int = -1
    d3_idx: int = -1
    d4_idx: int = -1
    none_idx: int = -1

    for idx, col_name in enumerate(header_lower):
        if "releasedate" in col_name or "release_date" in col_name or "validstart" in col_name:
            release_date_idx = idx
        elif "week" in col_name and week_idx == -1:
            week_idx = idx
        elif col_name == "nothing" or col_name == "none":
            none_idx = idx
        elif col_name == "d0":
            d0_idx = idx
        elif col_name == "d1":
            d1_idx = idx
        elif col_name == "d2":
            d2_idx = idx
        elif col_name == "d3":
            d3_idx = idx
        elif col_name == "d4":
            d4_idx = idx

    # 如果按名称找不到，按位置推测
    # 常见格式: MapDate, USDM, None, D0, D1, D2, D3, D4, D0-D4
    if d0_idx == -1:
        for idx, col_name in enumerate(header_lower):
            if col_name == "usdm" and idx + 3 < len(header):
                none_idx = idx + 1
                d0_idx = idx + 2
                d1_idx = idx + 3
                d2_idx = idx + 4
                d3_idx = idx + 5
                d4_idx = idx + 6
                break

    fetched_at: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for row in rows[1:]:
        if not row or all(cell.strip() == "" for cell in row):
            continue

        padded_row: list[str] = list(row)
        while len(padded_row) < len(header):
            padded_row.append("")

        # 提取日期
        week_start: str = ""
        week_end: str = ""

        if release_date_idx >= 0 and release_date_idx < len(padded_row):
            week_start = padded_row[release_date_idx].strip()
        elif week_idx >= 0 and week_idx < len(padded_row):
            week_start = padded_row[week_idx].strip()

        if not week_start:
            continue

        # 标准化日期格式
        week_start = _normalize_date(week_start)
        week_end = week_start  # 如果没有结束日期，使用同一天

        # 插入各干旱等级
        drought_indices: list[tuple[str, int]] = [
            ("None", none_idx),
            ("D0", d0_idx),
            ("D1", d1_idx),
            ("D2", d2_idx),
            ("D3", d3_idx),
            ("D4", d4_idx),
        ]

        for level, col_idx in drought_indices:
            if col_idx < 0 or col_idx >= len(padded_row):
                continue

            value_str: str = padded_row[col_idx].strip()
            if not value_str:
                continue

            area_pct: float | None = _safe_float(value_str)
            if area_pct is None:
                continue

            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO us_drought_monitor (
                        week_start, week_end, drought_level,
                        area_pct, area_sqmi, total_area_pct,
                        population_affected, source_url, fetched_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        week_start,
                        week_end,
                        level,
                        area_pct,
                        0.0,
                        0.0,
                        0,
                        source_url,
                        fetched_at,
                    ),
                )
                if conn.total_changes > 0:
                    inserted += 1
                else:
                    skipped += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.warning("US Drought: insert error: %s", exc)
                errors += 1

    conn.commit()
    logger.info(
        "US Drought: parsed and inserted %d rows (%d skipped, %d errors)",
        inserted,
        skipped,
        errors,
    )
    return inserted, skipped, errors


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _normalize_date(date_str: str) -> str:
    """标准化日期字符串为 YYYY-MM-DD 格式。"""
    import re

    date_str = date_str.strip()

    # 已经是 YYYY-MM-DD
    if re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
        return date_str

    # MM/DD/YYYY
    if re.match(r"^\d{1,2}/\d{1,2}/\d{4}$", date_str):
        parts = date_str.split("/")
        return f"{parts[2]}-{parts[0].zfill(2)}-{parts[1].zfill(2)}"

    # YYYYMMDD
    if re.match(r"^\d{8}$", date_str):
        return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:8]}"

    return date_str


def _safe_float(val: Any) -> float | None:
    """安全转换为浮点数。"""
    if val is None:
        return None
    try:
        cleaned = str(val).replace(",", "").replace("$", "").replace("%", "").strip()
        return float(cleaned)
    except (TypeError, ValueError):
        return None
