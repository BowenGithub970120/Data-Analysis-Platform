"""World Bank Pink Sheet 数据下载适配器。

数据来源：World Bank Commodity Markets Outlook (Pink Sheet)
- Monthly Prices XLSX: https://thedocs.worldbank.org/en/doc/.../CMO-Historical-Data-Monthly.xlsx
- 每月更新一次，覆盖 1960-至今

XLSX 结构（Monthly Prices sheet）：
- Row 1-4: 标题/说明
- Row 5: 商品名称（如 "Beef **", "Maize", "Soybeans"）
- Row 6: 单位（如 "($/kg)", "($/mt)"）
- Row 7+: 数据（Col0=日期 YYYYM01 格式，Col1+=价格）

关注指标（牛肉产业链）：
- Beef **: 牛肉价格 ($/kg)
- Maize: 玉米 ($/mt)
- Soybeans: 大豆 ($/mt)
- Soybean meal: 豆粕 ($/mt)
- Wheat, US HRW: 硬红冬小麦 ($/mt)
- DAP: 磷肥 ($/mt)

写入 cattle_climate.db 的 wb_pink_sheet 表。
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    check_remote_file_changed,
    get_last_date,
    get_proxy,
    record_fetch_meta,
)

logger = logging.getLogger(__name__)

# ━━━ 配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# World Bank Pink Sheet 月度数据 XLSX 文件
# 注意：World Bank 每年更新此 URL（文件名中的 hash 会变），旧 URL 返回过时文件。
# 旧 URL（数据到 2024-12，2025-01-03 最后更新）：
#   5d903e848db1d1b83e0ec8f744e55570-0350012021
# 新 URL（数据到 2026-06，2026-07-06 最后更新）：
#   74e8be41ceb20fa0da750cda2f6b9e4e-0050012026
# TODO: 未来需定期检查 World Bank Commodity Markets 页面更新 URL
#       https://www.worldbank.org/en/research/commodity-markets
WB_PINK_SHEET_URL: str = (
    "https://thedocs.worldbank.org/en/doc/"
    "74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/"
    "CMO-Historical-Data-Monthly.xlsx"
)

# 关注的商品名称关键词 → 显示名称映射（匹配 Row 5 的描述性列名）
# 使用部分匹配：表头包含关键词即匹配
WB_COMMODITY_KEYWORDS: dict[str, str] = {
    "beef": "Beef (AUS/NZ frozen boneless)",
    "maize": "Maize (US No.2 Yellow)",
    "soybeans": "Soybeans (US)",
    "soybean meal": "Soybean Meal (US)",
    "wheat, us hrw": "Wheat (US HRW)",
    "dap": "DAP Fertilizer",
}
# 单位映射（从 Row 6 读取，这里作为 fallback）
WB_UNIT_FALLBACK: dict[str, str] = {
    "beef": "$/kg",
    "maize": "$/mt",
    "soybeans": "$/mt",
    "soybean meal": "$/mt",
    "wheat, us hrw": "$/mt",
    "dap": "$/mt",
}

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_WB_PINK_SHEET_DDL: str = """
CREATE TABLE IF NOT EXISTS wb_pink_sheet (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    commodity_code TEXT NOT NULL,
    commodity_name TEXT NOT NULL,
    value REAL,
    unit TEXT NOT NULL DEFAULT '$/mt',
    inserted_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(date, commodity_code)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_wb_pink_sheet(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 World Bank Pink Sheet 下载 XLSX 并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_climate.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    db_path = Path(source_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    conn = sqlite3.connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    try:
        conn.execute(_WB_PINK_SHEET_DDL)
        conn.commit()

        # 获取代理配置
        proxy_url: str | None = get_proxy()

        # 增量检查用的 ETag / Last-Modified
        etag: str | None = None
        last_modified: str | None = None

        timeout = aiohttp.ClientTimeout(total=120)
        headers: dict[str, str] = {
            "User-Agent": "cattle-global/1.0",
        }

        async with guarded_session(headers=headers, timeout=timeout) as session:
            # 增量检查：HEAD 请求判断远程文件是否变更
            if not full_refresh:
                try:
                    changed, etag, last_modified = await check_remote_file_changed(
                        session, WB_PINK_SHEET_URL, conn, "wb_pink_sheet", proxy_url
                    )
                    if not changed:
                        logger.info("WB Pink Sheet: file unchanged, skipping download")
                        return {"inserted": 0, "skipped": 1, "errors": 0}
                except Exception as exc:
                    logger.debug("WB Pink Sheet: check_remote_file_changed failed (%s), proceeding", exc)

            # 下载 XLSX 文件
            logger.info("WB Pink Sheet: downloading XLSX from %s", WB_PINK_SHEET_URL)
            async with session.get(WB_PINK_SHEET_URL) as resp:
                if resp.status != 200:
                    logger.error("WB Pink Sheet: HTTP %d — download failed", resp.status)
                    return {"inserted": 0, "skipped": 0, "errors": 1}

                xlsx_data: bytes = await resp.read()
                # 从下载响应补充 ETag / Last-Modified（HEAD 未执行或失败时）
                if etag is None:
                    etag = resp.headers.get("ETag")
                if last_modified is None:
                    last_modified = resp.headers.get("Last-Modified")

        logger.info("WB Pink Sheet: downloaded %d bytes", len(xlsx_data))

        # 使用 openpyxl 解析 XLSX（无需 Pandas 依赖）
        inserted, skipped, errors = _parse_and_insert(conn, xlsx_data, full_refresh)
        total_inserted += inserted
        total_skipped += skipped
        total_errors += errors

        # 记录获取元数据（ETag、Last-Modified、最新日期）
        try:
            last_date = get_last_date(conn, "wb_pink_sheet", "date")
            row_count = conn.execute("SELECT COUNT(*) FROM wb_pink_sheet").fetchone()[0]
            record_fetch_meta(
                conn,
                "wb_pink_sheet",
                last_date=last_date,
                etag=etag,
                last_modified=last_modified,
                row_count=row_count,
            )
        except Exception as exc:
            logger.debug("WB Pink Sheet: record_fetch_meta failed: %s", exc)

    except Exception as exc:
        logger.exception("WB Pink Sheet: fetch failed: %s", exc)
        total_errors += 1
    finally:
        conn.close()

    logger.info(
        "WB Pink Sheet fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted, total_skipped, total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ XLSX 解析 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_and_insert(conn: sqlite3.Connection, xlsx_data: bytes, full_refresh: bool = False) -> tuple[int, int, int]:
    """解析 XLSX 并写入 DB。

    Pink Sheet Monthly Prices 实际格式：
    - Row 1-4: 元数据（标题、说明、更新日期）
    - Row 5: 商品名称（如 "Beef **", "Maize", "Soybeans"）
    - Row 6: 单位（如 "($/kg)", "($/mt)"）
    - Row 7+: 数据行（Col0=YYYYM01格式日期, Col1+=数值）

    Returns:
        (inserted, skipped, errors)
    """
    try:
        from io import BytesIO

        from openpyxl import load_workbook
    except ImportError:
        logger.error("WB Pink Sheet: openpyxl not installed, cannot parse XLSX")
        return 0, 0, 1

    wb = load_workbook(filename=BytesIO(xlsx_data), read_only=True, data_only=True)

    # 找到 Monthly Prices sheet
    sheet = None
    for name in wb.sheetnames:
        if "monthly" in name.lower() and "price" in name.lower():
            sheet = wb[name]
            break
    if sheet is None:
        logger.error("WB Pink Sheet: 'Monthly Prices' sheet not found")
        wb.close()
        return 0, 0, 1

    # 读取所有行
    rows: list[list[Any]] = []
    for row in sheet.iter_rows(values_only=True):
        rows.append(list(row))
    wb.close()

    if len(rows) < 7:
        logger.error("WB Pink Sheet: sheet has < 7 rows")
        return 0, 0, 1

    # Row 5 (index 4) = 商品名称, Row 6 (index 5) = 单位
    commodity_row: list[Any] = rows[4]  # 0-indexed
    unit_row: list[Any] = rows[5]

    # 找出目标商品列（按关键词匹配 Row 5 列名）
    commodity_cols: dict[int, tuple[str, str, str]] = {}  # col_idx → (code, name, unit)
    for col_idx, header in enumerate(commodity_row):
        if col_idx == 0 or not header:
            continue
        header_str = str(header).strip().lower().rstrip("*").strip()
        for keyword, display_name in WB_COMMODITY_KEYWORDS.items():
            if keyword in header_str:
                unit = _extract_unit(unit_row[col_idx]) if col_idx < len(unit_row) and unit_row[col_idx] else WB_UNIT_FALLBACK.get(keyword, "$/mt")
                commodity_cols[col_idx] = (keyword, display_name, unit)
                logger.info("WB Pink Sheet: found Col%d '%s' → %s (%s)", col_idx, str(header).strip(), display_name, unit)
                break

    if not commodity_cols:
        # 打印所有列名帮助调试
        col_names = [str(v).strip() for v in commodity_row[1:20] if v]
        logger.warning("WB Pink Sheet: no target commodities found. Available columns: %s", col_names)
        return 0, 0, 1

    # 增量：查询已有最新日期
    try:
        last_date = get_last_date(conn, "wb_pink_sheet", "date")
    except Exception as exc:
        logger.debug("WB Pink Sheet: get_last_date failed (%s), no incremental skip", exc)
        last_date = None

    # 解析数据行（从 Row 7 开始，index 6）
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    for row in rows[6:]:
        if not row or row[0] is None:
            continue

        date_val = str(row[0]).strip()
        # 转换 "YYYYM01" 格式为 "YYYY-MM-DD"
        date_str = _parse_wb_date(date_val)
        if not date_str:
            continue

        # 增量跳过：已存在的旧日期
        if last_date and not full_refresh and date_str <= last_date:
            continue

        for col_idx, (code, name, unit) in commodity_cols.items():
            if col_idx >= len(row):
                continue
            val = row[col_idx]
            if val is None or val == "" or val == "..":
                continue

            try:
                numeric_val = float(val)
            except (TypeError, ValueError):
                continue

            try:
                conn.execute(
                    """
                    INSERT INTO wb_pink_sheet (date, commodity_code, commodity_name, value, unit)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(date, commodity_code) DO UPDATE SET
                        value=excluded.value,
                        commodity_name=excluded.commodity_name
                    """,
                    (date_str, code, name, numeric_val, unit),
                )
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1
            except Exception as exc:
                logger.debug("WB Pink Sheet: insert error for %s/%s: %s", date_str, code, exc)
                errors += 1

    conn.commit()
    return inserted, skipped, errors


def _extract_unit(val: Any) -> str:
    """从 Row 6 的单位字符串提取单位，如 '($/kg)' → '$/kg'"""
    if val is None:
        return "$/mt"
    s = str(val).strip()
    # 去掉括号
    s = s.strip("()")
    return s or "$/mt"


def _parse_wb_date(date_str: str) -> str:
    """将 World Bank 的 "YYYYM01" 格式转换为 "YYYY-MM-DD"。

    Args:
        date_str: e.g. "2023M06", "2023M12"

    Returns:
        "2023-06-01", "2023-12-01", or "" if invalid
    """
    if "M" not in date_str:
        return ""
    parts = date_str.split("M")
    if len(parts) != 2:
        return ""
    year = parts[0].strip()
    month = parts[1].strip().zfill(2)
    if not year.isdigit() or not month.isdigit():
        return ""
    if int(month) < 1 or int(month) > 12:
        return ""
    return f"{year}-{month}-01"
