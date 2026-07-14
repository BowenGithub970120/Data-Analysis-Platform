"""UK AHDB (Agriculture and Horticulture Development Board) Excel 下载+解析适配器。

数据来源：AHDB ProjectBlue Blob Storage (5 个 Excel 文件)。
解析方式：openpyxl 逐 sheet 解析 → sqlite3 直连源 DB。

覆盖表：
- uk_deadweight_prices   — 周度/月度/年度死重价格
- uk_slaughterings        — 屠宰头数 + 产量
- uk_retail_prices        — 超市红肉零售价格

实际 Excel 结构（经检查确认）：
- Weekly Deadweight: 7 sheets
  - "Latest week": 最新一周汇总
  - "Steers regional series": date, breed("Steers"), region, overall_price, overall_number, grade_cols...
  - "Heifers regional series": 同上
  - "Young bulls regional series": 同上
  - "Cows regional series": 同上
  - "GB grid series": date, breed, then (Number, p/kg) pairs for ~55 EUROP grades
  - "Disclaimer and notes"

最佳策略：使用 regional series sheets（品种明确、地区明确、格式规整）。
Monthly/Annual 文件结构类似。
"""

from __future__ import annotations

import asyncio
import logging
import math
import os
import sqlite3
import tempfile
from datetime import datetime
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)

SOURCE = "uk_ahdb"
MAX_RETRIES = 3
DOWNLOAD_TIMEOUT = 120

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# AHDB 数据源 URL
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

AHDB_SOURCES = [
    {
        "key": "weekly_deadweight",
        "desc": "Weekly Deadweight Cattle Prices",
        "url": (
            "https://projectblue.blob.core.windows.net/media/Default/"
            "Market%20Intelligence/beef/D&A/Prices/Deadweight/"
            "Weekly%20deadweight%20cattle%20prices.xlsx"
        ),
        "freq": "weekly",
        "parser": "deadweight_regional",
    },
    {
        "key": "monthly_deadweight",
        "desc": "Monthly Deadweight Cattle Prices",
        "url": (
            "https://projectblue.blob.core.windows.net/media/Default/"
            "Market%20Intelligence/beef/D&A/Prices/Deadweight/"
            "Monthly%20deadweight%20cattle%20prices.xlsx"
        ),
        "freq": "monthly",
        "parser": "deadweight_regional",
    },
    {
        "key": "annual_deadweight",
        "desc": "Annual Deadweight Cattle Prices",
        "url": (
            "https://projectblue.blob.core.windows.net/media/Default/"
            "Market%20Intelligence/beef/D&A/Prices/Deadweight/"
            "Annual%20deadweight%20cattle%20prices.xlsx"
        ),
        "freq": "annual",
        "parser": "deadweight_annual",
    },
    {
        "key": "uk_slaughterings",
        "desc": "UK Slaughterings",
        "url": (
            "https://projectblue.blob.core.windows.net/media/Default/"
            "Market%20Intelligence/beef%20and%20lamb/"
            "UK%20slaughterings.xlsx"
        ),
        "freq": "monthly",
        "parser": "slaughterings",
    },
    {
        "key": "supermarket_prices",
        "desc": "Supermarket Red Meat Prices",
        "url": (
            "https://projectblue.blob.core.windows.net/media/Default/"
            "Market%20Intelligence/beef%20and%20lamb/"
            "Supermarket%20red%20meat%20prices.xlsx"
        ),
        "freq": "weekly",
        "parser": "retail_prices",
    },
]

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 品种编码映射
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

BREED_MAP: dict[str, str] = {
    "Steers": "STEER",
    "steers": "STEER",
    "Heifers": "HEIFER",
    "heifers": "HEIFER",
    "Young Bulls": "YOUNG_BULL",
    "Young bulls": "YOUNG_BULL",
    "young bulls": "YOUNG_BULL",
    "Cows": "COW",
    "cows": "COW",
    "Adult Bulls": "ADULT_BULL",
    "Light Calves": "LIGHT_CALF",
    "Heavy Calves": "HEAVY_CALF",
}

# Sheet 名 → 品种映射（用于 regional series）
REGIONAL_SHEET_BREED: dict[str, str] = {
    "Steers regional series": "STEER",
    "Heifers regional series": "HEIFER",
    "Young bulls regional series": "YOUNG_BULL",
    "Cows regional series": "COW",
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 地区编码映射
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

REGION_MAP: dict[str, str] = {
    "GB": "GB",
    "Great Britain": "GB",
    "EW": "EW",
    "England and Wales": "EW",
    "Scotland": "SCT",
    "Northern Ireland": "NI",
    "Northern": "NTH",
    "Central": "CTL",
    "Southern": "STH",
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 零售牛肉部位名称
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

BEEF_CUT_NAMES: list[str] = [
    "Beef roasting joint",
    "Beef sirloin steak",
    "Beef rump steak",
    "Beef fillet steak",
    "Beef diced",
    "Beef braising steak",
    "Beef lean mince",
    "Beef standard mince",
]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 主入口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_uk_ahdb(source_db_path: str) -> dict[str, int]:
    """从 AHDB Blob Storage 下载全部 5 个 Excel 文件并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_uk.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    # 确保表存在
    _ensure_tables(conn)

    # 确保 fetch_state 元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    timeout = aiohttp.ClientTimeout(total=DOWNLOAD_TIMEOUT)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }

    try:
        async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
            for src in AHDB_SOURCES:
                key = src["key"]

                # 检查是否已采集（增量跳过）
                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                    (SOURCE, key, "latest"),
                )
                row = cur.fetchone()
                if row and row[0]:
                    logger.debug("AHDB %s: already fetched, skip", key)
                    continue

                logger.info("AHDB: fetching %s (%s)", key, src["desc"])

                try:
                    # 下载 Excel
                    content = await _download_with_retry(session, src["url"], key)

                    # 写入临时文件
                    tmp_path: str | None = None
                    try:
                        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as tmp:
                            tmp.write(content)
                            tmp_path = tmp.name

                        # 根据 parser 类型解析
                        parser = src["parser"]
                        if parser == "deadweight_regional":
                            rows = _parse_deadweight_regional(tmp_path)
                            count = _insert_deadweight(conn, rows, src["freq"], key)
                        elif parser == "deadweight_annual":
                            rows = _parse_deadweight_regional(tmp_path)
                            count = _insert_deadweight(conn, rows, "annual", key)
                        elif parser == "slaughterings":
                            s_rows = _parse_slaughterings(tmp_path)
                            p_rows = _parse_slaughterings_production(tmp_path)
                            count = _insert_slaughterings(conn, s_rows, "slaughter", key)
                            count += _insert_slaughterings(conn, p_rows, "production", key)
                        elif parser == "retail_prices":
                            rows = _parse_retail_prices(tmp_path)
                            count = _insert_retail_prices(conn, rows, src["freq"], key)
                        else:
                            logger.warning("AHDB %s: unknown parser %s", key, parser)
                            total_errors += 1
                            continue

                    finally:
                        # 清理临时文件
                        if tmp_path is not None:
                            try:
                                os.remove(tmp_path)
                            except OSError:
                                pass

                    # 记录 fetch_state
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, key, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("AHDB %s: done, %d rows inserted", key, count)

                except Exception as exc:
                    logger.error("AHDB %s: %s", key, exc, exc_info=True)
                    total_errors += 1

    finally:
        conn.close()

    logger.info(
        "AHDB fetch complete: inserted=%d, errors=%d",
        total_inserted,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 下载
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _download_with_retry(session: aiohttp.ClientSession, url: str, key: str) -> bytes:
    """下载 Excel 文件，支持自动重试 3 次。"""
    last_err: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            async with session.get(url) as resp:
                resp.raise_for_status()
                content = await resp.read()
                logger.debug("AHDB %s: downloaded %d bytes (attempt %d)", key, len(content), attempt)
                return content
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            last_err = e
            wait = min(2**attempt, 30)
            logger.warning(
                "AHDB %s: download attempt %d/%d failed: %s; retry in %ds",
                key,
                attempt,
                MAX_RETRIES,
                e,
                wait,
            )
            if attempt < MAX_RETRIES:
                await asyncio.sleep(wait)

    raise RuntimeError(f"AHDB {key}: download failed after {MAX_RETRIES} retries; last error: {last_err}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 表创建
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _ensure_tables(conn: sqlite3.Connection) -> None:
    """确保 UK 三张业务表存在。"""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS uk_deadweight_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            breed TEXT NOT NULL,
            europ_grade TEXT NOT NULL,
            region TEXT NOT NULL,
            freq TEXT NOT NULL DEFAULT 'weekly',
            price_p_per_kg REAL,
            head_count INTEGER,
            source_file TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(date, breed, europ_grade, region, freq)
        );

        CREATE TABLE IF NOT EXISTS uk_slaughterings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            category TEXT NOT NULL,
            region TEXT NOT NULL,
            data_type TEXT NOT NULL,
            head_count INTEGER,
            production_kt REAL,
            source_file TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(date, category, region, data_type)
        );

        CREATE TABLE IF NOT EXISTS uk_retail_prices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            cut_name TEXT NOT NULL,
            freq TEXT NOT NULL DEFAULT 'weekly',
            price_gbp_per_kg REAL,
            source_file TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            UNIQUE(date, cut_name, freq)
        );
    """)
    conn.commit()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 解析: Regional Series（周度/月度/年度通用）
#
# 每个 regional series sheet 结构：
#   Row 1-6: 元数据/空白
#   Row 7: 表头 — "Week ending", "Category", "Region", "Overall price",
#           "Overall number", 然后各 EUROP 等级列
#   Row 8+: 数据 — date, breed_name, region_name, overall_price,
#            overall_number, grade1_price, grade1_number, ...
#
# 等级列名示例：-U3, -U4L, -U4H, R3, R4L, R4H, O+3, O+4L, O+4H, -O3, -O4L, -O4H
# 不同品种 sheet 的等级列不完全相同（Cows 有 P+ 等级）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_deadweight_regional(filepath: str) -> list[dict[str, Any]]:
    """解析死重价格 Regional Series sheets。

    自动识别所有 "regional series" sheet，
    解析 breed/region/date/grade 维度的价格数据。

    Args:
        filepath: 临时 Excel 文件路径

    Returns:
        解析后的数据行列表
    """
    try:
        import openpyxl
    except ImportError:
        logger.error("openpyxl is required for AHDB Excel parsing")
        return []

    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
    rows: list[dict[str, Any]] = []

    # 识别所有 regional series sheets
    regional_sheets = [s for s in wb.sheetnames if s in REGIONAL_SHEET_BREED]

    if not regional_sheets:
        logger.warning("AHDB deadweight: no regional series sheets found in %s", wb.sheetnames)
        # 回退：尝试 GB grid series
        if "GB grid series" in wb.sheetnames:
            logger.info("AHDB deadweight: falling back to GB grid series")
            rows = _parse_gb_grid_series(wb)
        wb.close()
        return rows

    for sheet_name in regional_sheets:
        breed_code = REGIONAL_SHEET_BREED[sheet_name]
        ws = wb[sheet_name]

        all_rows_data = list(ws.iter_rows(values_only=True))
        if len(all_rows_data) < 8:
            continue

        # Row 7 (0-indexed: 6) = header
        header = all_rows_data[6]
        if header is None:
            continue

        # Parse header: find grade columns (skip first 5: None, Week ending, Category, Region, Overall price, Overall number)
        grade_cols = _parse_regional_header(header)

        # Data rows from row 8 (0-indexed: 7)
        for data_row in all_rows_data[7:]:
            if data_row is None or len(data_row) < 6:
                continue

            date_raw = data_row[1]  # Col B: date
            region_raw = data_row[3]  # Col D: region
            overall_price_raw = data_row[4]  # Col E: overall price
            overall_number_raw = data_row[5]  # Col F: overall number

            if date_raw is None:
                continue

            date_str = _normalize_date(date_raw)
            if date_str is None:
                continue

            region = _map_region(region_raw)
            overall_price = _to_float(overall_price_raw)
            overall_head = _to_int(overall_number_raw)

            # Insert overall row (grade="ALL")
            if overall_price is not None:
                rows.append(
                    {
                        "date": date_str,
                        "breed": breed_code,
                        "europ_grade": "ALL",
                        "region": region,
                        "price_p_per_kg": overall_price,
                        "head_count": overall_head,
                    }
                )

            # Parse individual grade columns
            for grade_name, col_idx in grade_cols:
                if col_idx >= len(data_row):
                    continue
                price_raw = data_row[col_idx]
                price_val = _to_float(price_raw)
                if price_val is None:
                    continue

                rows.append(
                    {
                        "date": date_str,
                        "breed": breed_code,
                        "europ_grade": grade_name,
                        "region": region,
                        "price_p_per_kg": price_val,
                        "head_count": None,
                    }
                )

    wb.close()
    logger.info("AHDB deadweight (regional): parsed %d rows", len(rows))
    return rows


def _parse_regional_header(header: tuple) -> list[tuple[str, int]]:
    """解析 regional series 表头，提取等级列名及其列索引。

    Row 7 格式：
    [None, "Week ending", "Category", "Region", "Overall\nprice**",
     "Overall number**", " -U2", " -U3", " -U4L", ...]

    返回 [(grade_name, col_index), ...]
    """
    grade_cols: list[tuple[str, int]] = []
    for idx in range(5, len(header)):
        val = header[idx]
        if val is None:
            continue
        val_str = str(val).strip()
        if val_str == "":
            continue
        # 跳过非等级列（如 "Overall price", "Overall number" 等）
        if val_str.lower().startswith("overall"):
            continue
        # 清理等级名（去换行、去前后空格）
        grade_name = val_str.replace("\n", "").strip()
        if grade_name:
            grade_cols.append((grade_name, idx))
    return grade_cols


def _parse_gb_grid_series(wb: Any) -> list[dict[str, Any]]:
    """解析 GB grid series sheet（回退方案）。

    GB grid series 结构：
    Row 7: 等级表头 — E1, E2, ..., R3, R4L, ..., P+5H
    Row 8: "Number"/"p/kg" 交替
    Row 9+: Col B=date, Col C=breed, 然后 (Number, p/kg) pairs

    注意：此 sheet 只有 GB 地区级别的数据。
    """
    ws = wb["GB grid series"]
    all_rows = list(ws.iter_rows(values_only=True))
    if len(all_rows) < 9:
        return []

    # Row 7 (idx 6): grade names
    header_raw = all_rows[6]
    # Row 8 (idx 7): "Number"/"p/kg" alternating
    subtype_raw = all_rows[7]

    # Build grade column map: col_idx -> (grade_name, col_type)
    # col_type: "number" or "price"
    grade_map: list[tuple[int, str, str]] = []  # [(col_idx, grade_name, "price"|"number")]
    if header_raw and subtype_raw:
        for i in range(3, len(header_raw)):
            grade = header_raw[i]
            subtype = subtype_raw[i] if i < len(subtype_raw) else None
            if grade is None:
                continue
            grade_str = str(grade).strip()
            subtype_str = str(subtype).strip().lower() if subtype else ""
            if grade_str == "":
                continue
            col_type = "number" if "number" in subtype_str else "price"
            grade_map.append((i, grade_str, col_type))

    # Group by grade: find pairs of (price_col, number_col)
    # Build dict: grade_name -> {"price_col": int, "number_col": int|None}
    grades: dict[str, dict[str, int | None]] = {}
    for col_idx, grade_name, col_type in grade_map:
        if grade_name not in grades:
            grades[grade_name] = {"price_col": None, "number_col": None}
        grades[grade_name][f"{col_type}_col"] = col_idx  # type: ignore[literal-required]

    rows: list[dict[str, Any]] = []
    for data_row in all_rows[8:]:
        if data_row is None or len(data_row) < 4:
            continue

        date_raw = data_row[1]  # Col B
        breed_raw = data_row[2]  # Col C

        if date_raw is None or breed_raw is None:
            continue

        date_str = _normalize_date(date_raw)
        if date_str is None:
            continue

        breed = _map_breed(breed_raw)

        for grade_name, cols in grades.items():
            price_col = cols["price_col"]
            if price_col is not None and price_col < len(data_row):
                price_val = _to_float(data_row[price_col])
            else:
                price_val = None

            number_col = cols["number_col"]
            if number_col is not None and number_col < len(data_row):
                head_val = _to_int(data_row[number_col])
            else:
                head_val = None

            if price_val is None and head_val is None:
                continue

            rows.append(
                {
                    "date": date_str,
                    "breed": breed,
                    "europ_grade": grade_name,
                    "region": "GB",
                    "price_p_per_kg": price_val,
                    "head_count": head_val,
                }
            )

    logger.info("AHDB deadweight (GB grid): parsed %d rows", len(rows))
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 解析: UK Slaughterings
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 屠宰类别列映射
SLAUGHTER_CATEGORIES = [
    "Heifers",
    "Steers",
    "Young Bulls",
    "Adult Bulls",
    "Cows",
    "Light Calves",
    "Heavy Calves",
    "Sheep",
    "Pigs",
]


def _parse_slaughterings(filepath: str) -> list[dict[str, Any]]:
    """解析 UK Slaughterings S Data sheet（屠宰头数）。

    Sheet "S Data" 结构：
    - Col A: 月份标签 (如 "Jan", "Feb")
    - Col B: 年份
    - Col E: 地区 (UK/GB/EW/Scotland/Northern Ireland)
    - Col F-M: 各类别屠宰头数 (Heifers, Steers, Young Bulls, ...)

    只保留牛肉相关类别（跳过 Sheep, Pigs）。
    """
    try:
        import openpyxl
    except ImportError:
        logger.error("openpyxl is required for AHDB Excel parsing")
        return []

    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)

    if "S Data" not in wb.sheetnames:
        logger.warning("AHDB slaughterings: sheet 'S Data' not found, sheets=%s", wb.sheetnames)
        wb.close()
        return []

    ws = wb["S Data"]
    rows: list[dict[str, Any]] = []

    for row_cells in ws.iter_rows(min_row=2, values_only=True):
        if row_cells is None:
            continue
        if len(row_cells) < 6:
            continue

        month_label = row_cells[0]
        year_raw = row_cells[1]
        region_raw = row_cells[4]

        if month_label is None or year_raw is None:
            continue

        date_str = _build_date_from_month_year(month_label, year_raw)
        if date_str is None:
            continue

        region = _map_region(region_raw)

        for cat_idx, cat_name in enumerate(SLAUGHTER_CATEGORIES):
            col_idx = 5 + cat_idx  # Col F = index 5
            if col_idx >= len(row_cells):
                break

            # 跳过羊/猪
            if cat_name in ("Sheep", "Pigs"):
                continue

            head_val = _to_int(row_cells[col_idx])
            if head_val is None:
                continue

            category_code = BREED_MAP.get(cat_name, cat_name.upper().replace(" ", "_"))

            rows.append(
                {
                    "date": date_str,
                    "category": category_code,
                    "region": region,
                    "data_type": "slaughter",
                    "head_count": head_val,
                    "production_kt": None,
                }
            )

    wb.close()
    logger.info("AHDB slaughterings (S Data): parsed %d rows", len(rows))
    return rows


def _parse_slaughterings_production(filepath: str) -> list[dict[str, Any]]:
    """解析 UK Slaughterings P Data sheet（产量，千吨）。

    P Data 结构：
    - Col A: 月份标签
    - Col B: 年份
    - Col C+: 各类别产量 (Beef, Mutton, Pig)
    只保留 Beef。
    """
    try:
        import openpyxl
    except ImportError:
        logger.error("openpyxl is required for AHDB Excel parsing")
        return []

    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)

    if "P Data" not in wb.sheetnames:
        logger.debug("AHDB slaughterings: sheet 'P Data' not found, skipping production")
        wb.close()
        return []

    ws = wb["P Data"]
    rows: list[dict[str, Any]] = []

    # Read header row to find "Beef" column
    all_rows = list(ws.iter_rows(values_only=True))
    if len(all_rows) < 2:
        wb.close()
        return []

    header = all_rows[0]
    beef_col_idx: int | None = None
    if header:
        for idx, val in enumerate(header):
            if val and "beef" in str(val).lower():
                beef_col_idx = idx
                break

    if beef_col_idx is None:
        # Fallback: Col C (index 2) is typically Beef
        beef_col_idx = 2

    for data_row in all_rows[1:]:
        if data_row is None or len(data_row) <= beef_col_idx:
            continue

        month_label = data_row[0]
        year_raw = data_row[1]

        if month_label is None or year_raw is None:
            continue

        date_str = _build_date_from_month_year(month_label, year_raw)
        if date_str is None:
            continue

        prod_val = _to_float(data_row[beef_col_idx])
        if prod_val is None:
            continue

        rows.append(
            {
                "date": date_str,
                "category": "BEEF",
                "region": "UK",
                "data_type": "production",
                "head_count": None,
                "production_kt": prod_val,
            }
        )

    wb.close()
    logger.info("AHDB slaughterings (P Data): parsed %d rows", len(rows))
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 解析: Supermarket Red Meat Prices
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_retail_prices(filepath: str) -> list[dict[str, Any]]:
    """解析超市红肉零售价格 Beef cuts sheet。

    Sheet "Beef cuts":
    - 行 7: 表头（8 个部位名称）
    - 行 9 开始: 日期 + 8 列价格数据（£/kg）
    """
    try:
        import openpyxl
    except ImportError:
        logger.error("openpyxl is required for AHDB Excel parsing")
        return []

    wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)

    if "Beef cuts" not in wb.sheetnames:
        logger.warning("AHDB retail: sheet 'Beef cuts' not found, sheets=%s", wb.sheetnames)
        wb.close()
        return []

    ws = wb["Beef cuts"]
    all_rows = list(ws.iter_rows(min_row=1, values_only=True))
    rows: list[dict[str, Any]] = []

    # Row 7 (0-indexed: 6) = header with cut names
    header_cuts: list[str] = []
    if len(all_rows) >= 7:
        row7 = all_rows[6]
        if row7:
            for cell in row7:
                if cell is not None:
                    header_cuts.append(str(cell).strip())
                else:
                    header_cuts.append("")

    # Data from row 9 (0-indexed: 8)
    for data_row in all_rows[8:]:
        if data_row is None or len(data_row) < 2:
            continue

        date_raw = data_row[0]
        date_str = _normalize_date(date_raw)
        if date_str is None:
            continue

        # Use BEEF_CUT_NAMES as canonical names, map from column position
        for cut_idx, cut_name in enumerate(BEEF_CUT_NAMES):
            col_idx = cut_idx + 1
            if col_idx >= len(data_row):
                break

            price_raw = data_row[col_idx]
            price_val = _to_float(price_raw)
            if price_val is None:
                continue

            rows.append(
                {
                    "date": date_str,
                    "cut_name": cut_name,
                    "freq": "weekly",
                    "price_gbp_per_kg": price_val,
                }
            )

    wb.close()
    logger.info("AHDB retail prices: parsed %d rows", len(rows))
    return rows


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 写入 SQLite
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _insert_deadweight(conn: sqlite3.Connection, rows: list[dict[str, Any]], freq: str, source_key: str) -> int:
    """批量写入 uk_deadweight_prices 表（INSERT OR REPLACE 去重）。"""
    if not rows:
        return 0

    sql = """
        INSERT OR REPLACE INTO uk_deadweight_prices
            (date, breed, europ_grade, region, freq, price_p_per_kg, head_count, source_file)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """
    batch: list[tuple] = []
    count = 0
    for r in rows:
        batch.append(
            (
                r["date"],
                r["breed"],
                r["europ_grade"],
                r["region"],
                freq,
                r.get("price_p_per_kg"),
                r.get("head_count"),
                source_key,
            )
        )
        count += 1

        if len(batch) >= 500:
            conn.executemany(sql, batch)
            batch.clear()

    if batch:
        conn.executemany(sql, batch)

    conn.commit()
    logger.info("AHDB deadweight: inserted %d rows", count)
    return count


def _insert_slaughterings(conn: sqlite3.Connection, rows: list[dict[str, Any]], data_type: str, source_key: str) -> int:
    """批量写入 uk_slaughterings 表。"""
    if not rows:
        return 0

    sql = """
        INSERT OR REPLACE INTO uk_slaughterings
            (date, category, region, data_type, head_count, production_kt, source_file)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    batch: list[tuple] = []
    count = 0
    for r in rows:
        batch.append(
            (
                r["date"],
                r["category"],
                r["region"],
                data_type,
                r.get("head_count"),
                r.get("production_kt"),
                source_key,
            )
        )
        count += 1

        if len(batch) >= 500:
            conn.executemany(sql, batch)
            batch.clear()

    if batch:
        conn.executemany(sql, batch)

    conn.commit()
    logger.info("AHDB slaughterings (%s): inserted %d rows", data_type, count)
    return count


def _insert_retail_prices(conn: sqlite3.Connection, rows: list[dict[str, Any]], freq: str, source_key: str) -> int:
    """批量写入 uk_retail_prices 表。"""
    if not rows:
        return 0

    sql = """
        INSERT OR REPLACE INTO uk_retail_prices
            (date, cut_name, freq, price_gbp_per_kg, source_file)
        VALUES (?, ?, ?, ?, ?)
    """
    batch: list[tuple] = []
    count = 0
    for r in rows:
        batch.append(
            (
                r["date"],
                r["cut_name"],
                freq,
                r.get("price_gbp_per_kg"),
                source_key,
            )
        )
        count += 1

        if len(batch) >= 500:
            conn.executemany(sql, batch)
            batch.clear()

    if batch:
        conn.executemany(sql, batch)

    conn.commit()
    logger.info("AHDB retail prices: inserted %d rows", count)
    return count


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据清洗工具
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _normalize_date(raw: Any) -> str | None:
    """将日期值标准化为 ISO 8601 (YYYY-MM-DD)。"""
    if raw is None:
        return None

    if isinstance(raw, datetime):
        return raw.strftime("%Y-%m-%d")

    if hasattr(raw, "strftime"):
        return raw.strftime("%Y-%m-%d")

    raw_str = str(raw).strip()
    if raw_str in ("", "None", "none", "nan", "NaN"):
        return None

    formats = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%Y/%m/%d",
        "%d-%m-%Y",
        "%d %b %Y",
        "%d %B %Y",
        "%b %Y",
        "%B %Y",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(raw_str, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue

    # 纯数字年份
    try:
        year_int = int(raw_str)
        if 1900 <= year_int <= 2100:
            return f"{year_int}-01-01"
    except (ValueError, TypeError):
        pass

    logger.debug("AHDB: could not parse date: %r", raw)
    return None


def _build_date_from_month_year(month_label: Any, year_raw: Any) -> str | None:
    """从月份标签 + 年份构造日期字符串 (YYYY-MM-DD，日固定为 01)。"""
    if month_label is None or year_raw is None:
        return None

    try:
        year = int(year_raw)
    except (ValueError, TypeError):
        try:
            year = int(float(str(year_raw)))
        except (ValueError, TypeError):
            return None

    month_str = str(month_label).strip()
    month_abbr_map: dict[str, int] = {
        "jan": 1,
        "january": 1,
        "feb": 2,
        "february": 2,
        "mar": 3,
        "march": 3,
        "apr": 4,
        "april": 4,
        "may": 5,
        "jun": 6,
        "june": 6,
        "jul": 7,
        "july": 7,
        "aug": 8,
        "august": 8,
        "sep": 9,
        "september": 9,
        "oct": 10,
        "october": 10,
        "nov": 11,
        "november": 11,
        "dec": 12,
        "december": 12,
    }

    month_lower = month_str.lower()
    if month_lower in month_abbr_map:
        month = month_abbr_map[month_lower]
    else:
        try:
            month = int(month_str)
        except (ValueError, TypeError):
            return None

    if month < 1 or month > 12:
        return None

    return f"{year:04d}-{month:02d}-01"


def _map_breed(raw: Any) -> str:
    """映射品种名到标准编码。"""
    if raw is None:
        return "UNKNOWN"
    raw_str = str(raw).strip()
    return BREED_MAP.get(raw_str, raw_str.upper().replace(" ", "_"))


def _map_region(raw: Any) -> str:
    """映射地区名到标准编码。"""
    if raw is None:
        return "UNKNOWN"
    raw_str = str(raw).strip()
    return REGION_MAP.get(raw_str, raw_str)


def _to_float(raw: Any) -> float | None:
    """将值安全转换为 float，None/NaN/Inf → None。"""
    if raw is None:
        return None

    try:
        val = float(raw)
        if math.isnan(val) or math.isinf(val):
            return None
        return val
    except (ValueError, TypeError):
        raw_str = str(raw).strip().replace(",", "").replace("£", "").replace("*", "")
        try:
            val = float(raw_str)
            if math.isnan(val) or math.isinf(val):
                return None
            return val
        except (ValueError, TypeError):
            return None


def _to_int(raw: Any) -> int | None:
    """将值安全转换为 int，None/NaN → None。"""
    if raw is None:
        return None

    try:
        val = float(raw)
        if math.isnan(val) or math.isinf(val):
            return None
        return int(val)
    except (ValueError, TypeError):
        raw_str = str(raw).strip().replace(",", "")
        try:
            return int(float(raw_str))
        except (ValueError, TypeError):
            return None
