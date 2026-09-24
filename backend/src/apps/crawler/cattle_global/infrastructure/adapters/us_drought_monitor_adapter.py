"""US Drought Monitor 数据下载适配器。

数据来源：US Drought Monitor REST API (https://usdmdataservices.unl.edu)。
拉取 D0-D4 各等级干旱面积百分比数据。

写入 cattle_usa.db 的表 us_drought_monitor。

环境变量：
- 无需额外 API Key（公开 REST API）

迁移模式：遵循现有 adapter 的函数式模式（参考 nass_cold_storage_adapter.py）。

2026-07-14 修复：
- 旧 URL (droughtmonitor.unl.edu/DmData/...) 已 404，改用 USDA Drought Monitor REST API
- 新端点: GET /api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent
- CSV 返回格式: Week,None,D0,D1,D2,D3,D4,D0-D4
- Week 字段格式 YYYYMMDD，每行展开为 6 条记录
"""

from __future__ import annotations

import csv
import logging
import sqlite3
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    get_last_date,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

SOURCE = "us_drought"  # 与 collector source_name 一致

# ━━━ 数据源配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA Drought Monitor REST API 端点（无需 API Key）
US_DROUGHT_API_URL: str = "https://usdmdataservices.unl.edu/api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent"

# 干旱等级映射
DROUGHT_LEVELS: dict[str, str] = {
    "None": "无干旱 (None)",
    "D0": "异常干燥 (Abnormally Dry)",
    "D1": "中度干旱 (Moderate Drought)",
    "D2": "严重干旱 (Severe Drought)",
    "D3": "极端干旱 (Extreme Drought)",
    "D4": "异常干旱 (Exceptional Drought)",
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

# ━━━ API 参数构建 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _build_api_params(
    conn: sqlite3.Connection | None = None,
    full_refresh: bool = False,
) -> dict[str, str]:
    """构建 Drought Monitor API 请求参数。

    动态生成日期范围：2000-01-01 到当前月份最后一天。
    增量模式下从上次最后获取的周开始日期开始。
    """
    now = datetime.now()
    end_date = now.strftime("%m/%d/%Y")
    start_date = "1/1/2000"

    # 增量：如果有上次数据，从上次最后周开始日期获取
    if conn is not None and not full_refresh:
        last_date = get_last_date(conn, "us_drought_monitor", "week_start")
        if last_date:
            try:
                dt = datetime.strptime(last_date, "%Y-%m-%d")
                start_date = f"{dt.month}/{dt.day}/{dt.year}"
            except ValueError:
                pass

    return {
        "aoi": "us",
        "startdate": start_date,
        "enddate": end_date,
        "statisticsType": "1",
    }


def _build_api_url(
    conn: sqlite3.Connection | None = None,
    full_refresh: bool = False,
) -> str:
    """构建完整的 API URL（含查询参数）。"""
    params = _build_api_params(conn, full_refresh)
    # 手动拼接 URL，保持可读性
    query_parts = [f"{k}={v}" for k, v in params.items()]
    return US_DROUGHT_API_URL + "?" + "&".join(query_parts)


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_us_drought(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 US Drought Monitor REST API 拉取干旱数据并写入源 DB。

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
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")
    conn.row_factory = sqlite3.Row

    # full_refresh: 强制重新写入。数据表不清空——写入路径按
    # UNIQUE(week_start, drought_level) 做 INSERT OR IGNORE（幂等 upsert），
    # 避免清表后灌数失败丢数据。
    if full_refresh:
        logger.info("US Drought: full_refresh enabled, upsert overwrite")

    try:
        conn.execute(_US_DROUGHT_MONITOR_DDL)
        conn.commit()

        # 增量检查：6h 间隔跳过
        if not full_refresh:
            if should_skip_api_call(conn, SOURCE, min_interval_hours=6):
                logger.info("US Drought: skipped — within 6h interval")
                return {"inserted": 0, "skipped": 1, "errors": 0}

        timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)
        headers = {"User-Agent": "cattle-global/1.0 (data collection bot)"}

        api_url = _build_api_url(conn, full_refresh)
        logger.info("US Drought: fetching from REST API: %s...", api_url[:120])

        async with guarded_session(timeout=timeout, headers=headers) as session:
            csv_text: str | None = None
            source_url: str = api_url

            try:
                async with session.get(api_url) as resp:
                    if resp.status == 200:
                        csv_text = await resp.text()
                        logger.info(
                            "US Drought: downloaded CSV from API (%d chars, status=%d)",
                            len(csv_text),
                            resp.status,
                        )
                    else:
                        logger.warning(
                            "US Drought: HTTP %d from API: %s",
                            resp.status,
                            await resp.text()[:500],
                        )
            except aiohttp.ClientError as exc:
                logger.warning("US Drought: API request failed: %s", exc)

            if csv_text is None:
                logger.warning("US Drought: could not download CSV from API, gracefully skipping")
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

        # 记录获取元数据
        try:
            last_date = get_last_date(conn, "us_drought_monitor", "week_start")
            cur = conn.execute("SELECT COUNT(*) FROM us_drought_monitor")
            row_count = cur.fetchone()[0]
            record_fetch_meta(conn, SOURCE, last_date=last_date, row_count=row_count)
        except Exception as exc:
            logger.debug("US Drought: record_fetch_meta error: %s", exc)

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
    """解析 US Drought Monitor REST API 返回的 CSV 并逐行插入 us_drought_monitor 表。

    CSV 实际格式（REST API 返回）:
    MapDate,AreaOfInterest,None,D0,D1,D2,D3,D4,ValidStart,ValidEnd,StatisticFormatID
    20260707,CONUS,33.10,66.90,47.20,29.99,11.23,0.96,2026-07-07,2026-07-13,1
    20000104,Total,57.29,42.71,19.61,7.90,0.00,0.00,2000-01-04,2000-01-10,1

    MapDate 格式: YYYYMMDD
    ValidStart/ValidEnd 格式: YYYY-MM-DD（周范围）
    AreaOfInterest: CONUS (本土48州) 或 Total (全美含阿拉斯加/夏威夷)

    只取 AreaOfInterest=Total 的行（全美数据）。
    每行 CSV 展开为 6 条记录（None/D0/D1/D2/D3/D4 各一条）:
    - week_end = ValidEnd
    - week_start = ValidStart
    - area_pct = 对应等级列的值
    - area_sqmi, total_area_pct, population_affected = 0（API 不返回这些字段）

    Returns:
        (inserted, skipped, errors)
    """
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
    map_date_idx: int = -1
    aoi_idx: int = -1
    valid_start_idx: int = -1
    valid_end_idx: int = -1
    none_idx: int = -1
    d0_idx: int = -1
    d1_idx: int = -1
    d2_idx: int = -1
    d3_idx: int = -1
    d4_idx: int = -1

    for idx, col_name in enumerate(header_lower):
        col_stripped = col_name.strip()
        if col_stripped in ("mapdate", "week"):
            map_date_idx = idx
        elif col_stripped in ("areaofinterest", "aoi"):
            aoi_idx = idx
        elif col_stripped == "validstart":
            valid_start_idx = idx
        elif col_stripped == "validend":
            valid_end_idx = idx
        elif col_stripped == "none":
            none_idx = idx
        elif col_stripped == "d0":
            d0_idx = idx
        elif col_stripped == "d1":
            d1_idx = idx
        elif col_stripped == "d2":
            d2_idx = idx
        elif col_stripped == "d3":
            d3_idx = idx
        elif col_stripped == "d4":
            d4_idx = idx

    # 如果按名称找不到，按标准位置推测：
    # MapDate(0), AreaOfInterest(1), None(2), D0(3), D1(4), D2(5), D3(6), D4(7), ValidStart(8), ValidEnd(9)
    if none_idx == -1 and len(header) >= 8:
        map_date_idx = 0
        aoi_idx = 1
        none_idx = 2
        d0_idx = 3
        d1_idx = 4
        d2_idx = 5
        d3_idx = 6
        d4_idx = 7
        if len(header) >= 10:
            valid_start_idx = 8
            valid_end_idx = 9

    fetched_at: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    for row in rows[1:]:
        if not row or all(cell.strip() == "" for cell in row):
            continue

        padded_row: list[str] = list(row)
        while len(padded_row) < len(header):
            padded_row.append("")

        # 过滤：只取 AreaOfInterest=Total（全美数据）
        if aoi_idx >= 0 and aoi_idx < len(padded_row):
            aoi_value = padded_row[aoi_idx].strip()
            if aoi_value and aoi_value.lower() != "total":
                continue

        # 提取日期：优先用 ValidStart/ValidEnd，回退到 MapDate
        week_start: str = ""
        week_end: str = ""

        if valid_start_idx >= 0 and valid_start_idx < len(padded_row):
            week_start = _normalize_date(padded_row[valid_start_idx].strip())
        if valid_end_idx >= 0 and valid_end_idx < len(padded_row):
            week_end = _normalize_date(padded_row[valid_end_idx].strip())

        # 如果没有 ValidStart/ValidEnd，从 MapDate 推算
        if not week_end and map_date_idx >= 0 and map_date_idx < len(padded_row):
            map_date_str = padded_row[map_date_idx].strip()
            week_end = _normalize_date(map_date_str)
        if not week_start and week_end:
            week_start = _compute_week_start(week_end)

        if not week_start or not week_end:
            continue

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
                        # 2026-08-24 数据治理：该 API 不返回面积/人口字段，写 NULL 而非 0，
                        # 避免 0 被误读为"面积/人口为 0"（0 是误导性占位）。
                        None,
                        None,
                        None,
                        source_url,
                        fetched_at,
                    ),
                )
                changes = conn.execute("SELECT changes()").fetchone()[0]
                if changes > 0:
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
    """标准化日期字符串为 YYYY-MM-DD 格式。

    支持: YYYYMMDD, YYYY-MM-DD, MM/DD/YYYY
    """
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


def _compute_week_start(week_end: str) -> str:
    """根据 week_end (YYYY-MM-DD) 计算 week_start（week_end - 6 天）。"""
    import re

    if not re.match(r"^\d{4}-\d{2}-\d{2}$", week_end):
        return week_end

    try:
        end_date = datetime.strptime(week_end, "%Y-%m-%d")
        start_date = end_date - timedelta(days=6)
        return start_date.strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        return week_end


def _safe_float(val: Any) -> float | None:
    """安全转换为浮点数。"""
    if val is None:
        return None
    try:
        cleaned = str(val).replace(",", "").replace("$", "").replace("%", "").strip()
        return float(cleaned)
    except (TypeError, ValueError):
        return None
