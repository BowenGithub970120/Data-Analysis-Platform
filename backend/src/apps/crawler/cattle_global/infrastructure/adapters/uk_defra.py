"""UK 数据采集适配器（AHDB + Defra）。

数据来源：
  - AHDB Deadweight Cattle Prices: Azure Blob 固定 URL Excel 文件（周度/月度）
  - AHDB Supermarket Retail Prices: Azure Blob 固定 URL Excel 文件（周度）
  - Defra Slaughter Statistics: GOV.UK 统计页面动态 CSV URL（月度）

写入表：
  - uk_deadweight_prices
  - uk_slaughterings
  - uk_retail_prices
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import re
from datetime import datetime, timezone
from typing import Any

import httpx
import openpyxl

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
# check_remote_file_changed 在新版 httpx 中 proxy 参数不兼容，UK adapter 自行实现轻量检测

logger = logging.getLogger(__name__)

# ── AHDB 固定 URL ───────────────────────────────────────────────────────
AHDB_DEADWEIGHT_WEEKLY = (
    "https://projectblue.blob.core.windows.net/media/Default/Market%20Intelligence/"
    "beef/D&A/Prices/Deadweight/Weekly%20deadweight%20cattle%20prices.xlsx"
)
AHDB_DEADWEIGHT_MONTHLY = (
    "https://projectblue.blob.core.windows.net/media/Default/Market%20Intelligence/"
    "beef/D&A/Prices/Deadweight/Monthly%20deadweight%20cattle%20prices.xlsx"
)
AHDB_RETAIL_WEEKLY = (
    "https://projectblue.blob.core.windows.net/media/Default/Market%20Intelligence/"
    "beef%20and%20lamb/Supermarket%20red%20meat%20prices.xlsx"
)

# Defra slaughter statistics page (需要从中解析最新 CSV URL)
DEFRA_SLAUGHTER_PAGE = (
    "https://www.gov.uk/government/statistics/cattle-sheep-and-pig-slaughter"
)


# ── 辅助函数 ────────────────────────────────────────────────────────────


def _make_row_hash(*parts: str) -> str:
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:16]


async def _file_changed(
    client: httpx.AsyncClient, url: str, conn: Any, cache_key: str
) -> bool:
    """用 HEAD 请求检查远程文件是否变更（基于 ETag/Last-Modified）。"""
    try:
        head_resp = await client.head(url, follow_redirects=True)
        head_resp.raise_for_status()
    except Exception:
        logger.debug("HEAD request failed for %s, assuming changed", url)
        return True

    etag = head_resp.headers.get("etag", "")
    last_mod = head_resp.headers.get("last-modified", "")

    cached = conn.execute(
        "SELECT etag, last_modified FROM _uk_cache WHERE key = ?", (cache_key,)
    ).fetchone()

    if cached and cached[0] == etag and cached[1] == last_mod:
        return False  # unchanged

    # update cache
    conn.execute(
        "INSERT OR REPLACE INTO _uk_cache (key, etag, last_modified, updated_at) VALUES (?, ?, ?, ?)",
        (cache_key, etag, last_mod, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    return True


def _parse_date_cell(cell_value: Any) -> str | None:
    """解析 Excel 日期单元格为 YYYY-MM-DD。"""
    if cell_value is None:
        return None
    if isinstance(cell_value, datetime):
        return cell_value.strftime("%Y-%m-%d")
    if isinstance(cell_value, str):
        # Try common formats
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%b-%y", "%d-%b-%Y"):
            try:
                return datetime.strptime(cell_value.strip(), fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
    return None


def _safe_int(v: Any) -> int | None:
    if v is None:
        return None
    try:
        return int(float(v))
    except (ValueError, TypeError):
        return None


def _safe_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        return float(v)
    except (ValueError, TypeError):
        return None


# ── 主函数 ──────────────────────────────────────────────────────────────


async def fetch_uk_data(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 AHDB + Defra 拉取英国数据并写入源 DB。

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 三个子写入均使用 INSERT OR REPLACE（upsert 覆盖），全量刷新前先备份（铁律）
    if full_refresh:
        backup_db(source_db_path, "uk_full_refresh")

    # ensure cache table
    conn.execute(
        "CREATE TABLE IF NOT EXISTS _uk_cache (key TEXT PRIMARY KEY, etag TEXT, last_modified TEXT, updated_at TEXT)"
    )
    conn.commit()

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    async with httpx.AsyncClient(timeout=60.0) as client:
        # AHDB Deadweight Prices
        try:
            ins, skp, err = await _fetch_ahdb_deadweight(conn, client, full_refresh)
            total_inserted += ins
            total_skipped += skp
            total_errors += err
        except Exception as e:
            logger.exception("AHDB deadweight fetch failed: %s", e)
            total_errors += 1

        # AHDB Retail Prices
        try:
            ins, skp, err = await _fetch_ahdb_retail(conn, client, full_refresh)
            total_inserted += ins
            total_skipped += skp
            total_errors += err
        except Exception as e:
            logger.exception("AHDB retail fetch failed: %s", e)
            total_errors += 1

        # Defra Slaughter
        try:
            ins, skp, err = await _fetch_defra_slaughter(conn, client, full_refresh)
            total_inserted += ins
            total_skipped += skp
            total_errors += err
        except Exception as e:
            logger.exception("Defra slaughter fetch failed: %s", e)
            total_errors += 1

    conn.close()
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ── AHDB Deadweight Prices ──────────────────────────────────────────────


async def _fetch_ahdb_deadweight(
    conn: Any, client: httpx.AsyncClient, full_refresh: bool
) -> tuple[int, int, int]:
    """下载 AHDB 周度/月度 deadweight cattle prices Excel 文件并写入。"""

    # 文件变更检测
    changed = await _file_changed(client, AHDB_DEADWEIGHT_WEEKLY, conn, "uk_deadweight")
    if not changed and not full_refresh:
        logger.info("AHDB deadweight: file unchanged, skipping")
        return 0, 1, 0

    inserted = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    # 获取已有数据的唯一键
    existing: set[tuple[str, str, str, str]] = set()
    if not full_refresh:
        cur = conn.execute(
            "SELECT date, breed, europ_grade, region FROM uk_deadweight_prices"
        )
        for r in cur:
            existing.add((r[0], r[1], r[2], r[3]))

    # 下载 Excel
    resp = await client.get(AHDB_DEADWEIGHT_WEEKLY)
    resp.raise_for_status()

    wb = openpyxl.load_workbook(io.BytesIO(resp.content), data_only=True)

    # 尝试读取第一个 sheet（名称可能变化）
    ws = wb[wb.sheetnames[0]]

    # AHDB Excel 格式：第一行是表头，后续行是数据
    # 典型列：Date, Breed, Grade, Region, Price (p/kg), Head Count
    rows_iter = ws.iter_rows(min_row=2, values_only=True)  # 跳过表头
    for row in rows_iter:
        if not row or all(c is None for c in row):
            continue

        # 尝试解析列（AHDB 格式可能有变化，做灵活匹配）
        date_str = _parse_date_cell(row[0]) if len(row) > 0 else None
        if date_str is None:
            continue

        breed = str(row[1]).strip() if len(row) > 1 and row[1] else "ALL"
        grade = str(row[2]).strip() if len(row) > 2 and row[2] else "ALL"
        region = str(row[3]).strip() if len(row) > 3 and row[3] else "UK"
        price = _safe_float(row[4]) if len(row) > 4 else None
        head_count = _safe_int(row[5]) if len(row) > 5 else None

        key = (date_str, breed, grade, region)
        if key in existing:
            continue

        row_hash = _make_row_hash("ahdb_dw", date_str, breed, grade, region)

        conn.execute(
            """INSERT OR REPLACE INTO uk_deadweight_prices
               (date, breed, europ_grade, region, freq, price_p_per_kg, head_count,
                source_file, created_at)
               VALUES (?, ?, ?, ?, 'weekly', ?, ?, 'weekly_deadweight', ?)""",
            (date_str, breed, grade, region, price, head_count, now_iso),
        )
        inserted += 1

    conn.commit()
    logger.info("AHDB deadweight: inserted=%d", inserted)
    return inserted, 0, 0


# ── AHDB Retail Prices ──────────────────────────────────────────────────


async def _fetch_ahdb_retail(
    conn: Any, client: httpx.AsyncClient, full_refresh: bool
) -> tuple[int, int, int]:
    """下载 AHDB 超市零售价格 Excel 文件并写入。"""

    changed = await _file_changed(client, AHDB_RETAIL_WEEKLY, conn, "uk_retail")
    if not changed and not full_refresh:
        logger.info("AHDB retail: file unchanged, skipping")
        return 0, 1, 0

    inserted = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    existing: set[tuple[str, str]] = set()
    if not full_refresh:
        cur = conn.execute("SELECT date, cut_name FROM uk_retail_prices")
        for r in cur:
            existing.add((r[0], r[1]))

    resp = await client.get(AHDB_RETAIL_WEEKLY)
    resp.raise_for_status()

    wb = openpyxl.load_workbook(io.BytesIO(resp.content), data_only=True)
    ws = wb[wb.sheetnames[0]]

    rows_iter = ws.iter_rows(min_row=2, values_only=True)
    for row in rows_iter:
        if not row or all(c is None for c in row):
            continue

        date_str = _parse_date_cell(row[0]) if len(row) > 0 else None
        if date_str is None:
            continue

        cut_name = str(row[1]).strip() if len(row) > 1 and row[1] else "Unknown"
        price = _safe_float(row[2]) if len(row) > 2 else None

        key = (date_str, cut_name)
        if key in existing:
            continue

        row_hash = _make_row_hash("ahdb_retail", date_str, cut_name)

        conn.execute(
            """INSERT OR REPLACE INTO uk_retail_prices
               (date, cut_name, freq, price_gbp_per_kg, source_file, created_at)
               VALUES (?, ?, 'weekly', ?, 'supermarket_prices', ?)""",
            (date_str, cut_name, price, now_iso),
        )
        inserted += 1

    conn.commit()
    logger.info("AHDB retail: inserted=%d", inserted)
    return inserted, 0, 0


# ── Defra Slaughter Statistics ──────────────────────────────────────────


async def _fetch_defra_slaughter(
    conn: Any, client: httpx.AsyncClient, full_refresh: bool
) -> tuple[int, int, int]:
    """从 GOV.UK 页面解析最新 Defra slaughter CSV URL 并下载写入。"""

    inserted = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    existing: set[tuple[str, str]] = set()
    if not full_refresh:
        cur = conn.execute("SELECT date, category FROM uk_slaughterings")
        for r in cur:
            existing.add((r[0], r[1]))

    # Step 1: 从 GOV.UK 页面提取最新 CSV URL
    resp = await client.get(DEFRA_SLAUGHTER_PAGE, follow_redirects=True)
    resp.raise_for_status()
    page_html = resp.text

    # 匹配 .csv 文件链接
    csv_pattern = re.compile(
        r'https?://assets\.publishing\.service\.gov\.uk/[^\s"\']+?livestockslaughter[^\s"\']*?\.csv'
    )
    matches = csv_pattern.findall(page_html)
    if not matches:
        logger.warning("Defra: no CSV URL found on slaughter page")
        return 0, 0, 0

    csv_url = matches[0]
    logger.info("Defra slaughter CSV URL: %s", csv_url)

    # 文件变更检测
    changed = await _file_changed(client, csv_url, conn, "uk_slaughter")
    if not changed and not full_refresh:
        logger.info("Defra slaughter: file unchanged, skipping")
        return 0, 1, 0

    # Step 2: 下载 CSV
    csv_resp = await client.get(csv_url)
    csv_resp.raise_for_status()

    # Step 3: 解析 CSV（简单行解析）
    lines = csv_resp.text.strip().split("\n")
    if len(lines) < 2:
        logger.warning("Defra CSV too short")
        return 0, 0, 0

    # 表头行
    header = [h.strip().strip('"').lower() for h in lines[0].split(",")]

    # 尝试找到关键列索引
    def _col_idx(*names: str) -> int:
        for n in names:
            try:
                return header.index(n)
            except ValueError:
                continue
        return -1

    month_idx = _col_idx("month")
    category_idx = _col_idx("category")
    value_idx = _col_idx("value")
    data_type_idx = _col_idx("data_type")
    country_idx = _col_idx("country")
    unit_idx = _col_idx("unit")

    if month_idx < 0 or category_idx < 0:
        logger.warning("Defra CSV: missing required columns, header=%s", header)
        return 0, 0, 0

    # 只处理 cattle 相关类别
    CATTLE_CATEGORIES = {
        "steers", "heifers", "young bulls", "cows", "adult bulls",
        "calves", "prime cattle", "adult cattle",
        "steer", "heifer", "young_bull", "adult_bull", "cow",
    }

    for line in lines[1:]:
        parts = [p.strip().strip('"') for p in line.split(",")]
        if len(parts) < max(month_idx, category_idx, value_idx) + 1:
            continue

        month_raw = parts[month_idx]
        category_raw = parts[category_idx].lower()
        value_raw = parts[value_idx] if value_idx >= 0 else "0"
        data_type_raw = parts[data_type_idx] if data_type_idx >= 0 else "slaughter"
        country_raw = parts[country_idx] if country_idx >= 0 else "UK"
        unit_raw = parts[unit_idx] if unit_idx >= 0 else ""

        if category_raw not in CATTLE_CATEGORIES:
            continue

        # 解析月份格式: "Jan-23" → "2023-01-01"
        date_str = _parse_defra_month(month_raw)
        if date_str is None:
            continue

        # 未来日期守卫（审计 #18 复发防护）：上游不可能发布未来月份。
        # 2026-08 实测 Defra CSV 月份只到 Jul-26；若出现 date > today 的行，跳过并告警。
        if date_str > datetime.now(timezone.utc).strftime("%Y-%m-%d"):
            logger.warning(
                "Defra slaughter: skipping future-dated row %s (category=%s) — "
                "likely upstream/parse misalignment",
                date_str,
                category_raw,
            )
            continue

        key = (date_str, category_raw)
        if key in existing:
            continue

        val = _safe_float(value_raw)
        if val is None:
            continue

        row_hash = _make_row_hash("defra_sl", date_str, category_raw, country_raw)

        # 根据 unit 判断是 head_count / production_kt / 胴体重（量纲修复 2026-08-27）：
        #   - "thousand head" → head_count = 实际头数 = val × 1000（Defra 机器可读 CSV 为千头）
        #   - "thousand tonnes"/"kt" → production_kt = val / 1000
        #   - "kg/head"（dressed_carcasse_weight）→ 每头胴体重，不是头数，head_count 置 NULL
        #   - 其它未知单位 → 保守保持原值（不盲改）
        unit_l = unit_raw.lower()
        is_tonnes = "tonne" in unit_l or "kt" in unit_l
        is_kg_head = "kg/head" in unit_l or "kg head" in unit_l or unit_l == "kg"
        if is_tonnes:
            head_count = None
            production_kt = val / 1000
        elif is_kg_head:
            head_count = None
            production_kt = None
        elif "head" in unit_l:
            head_count = int(round(val * 1000))
            production_kt = None
        else:
            head_count = int(val) if val == int(val) else val
            production_kt = None

        conn.execute(
            """INSERT OR REPLACE INTO uk_slaughterings
               (date, category, region, data_type, head_count, production_kt,
                source_file, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'uk_slaughterings', ?)""",
            (
                date_str,
                category_raw,
                country_raw,
                data_type_raw,
                head_count,
                production_kt,
                now_iso,
            ),
        )
        inserted += 1

    conn.commit()
    logger.info("Defra slaughter: inserted=%d", inserted)
    return inserted, 0, 0


def _parse_defra_month(month_raw: str) -> str | None:
    """'Jan-23' → '2023-01-01'"""
    month_raw = month_raw.strip()
    month_map = {
        "jan": "01", "feb": "02", "mar": "03", "apr": "04",
        "may": "05", "jun": "06", "jul": "07", "aug": "08",
        "sep": "09", "oct": "10", "nov": "11", "dec": "12",
    }
    match = re.match(r"([A-Za-z]{3})-(\d{2})", month_raw)
    if not match:
        return None
    mmm, yy = match.group(1).lower(), match.group(2)
    if mmm not in month_map:
        return None
    year = f"20{yy}" if int(yy) < 70 else f"19{yy}"
    return f"{year}-{month_map[mmm]}-01"


# ── 测试入口 ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys

    db_path = sys.argv[1] if len(sys.argv) > 1 else "data/cattle_global/cattle_uk.db"

    async def _main():
        result = await fetch_uk_data(db_path, full_refresh=False)
        print(f"UK fetch result: {result}")

    asyncio.run(_main())
