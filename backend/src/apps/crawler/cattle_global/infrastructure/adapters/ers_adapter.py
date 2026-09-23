"""ERS (USDA Economic Research Service) XLSX 数据下载适配器。

数据来源：USDA ERS Livestock & Meat Domestic Data
  https://www.ers.usda.gov/data-products/livestock-meat-domestic-data/

提供 4 张 MARS 表的 fallback 数据：
- mars_boxed_beef: Wholesale Prices → Boxed Beef Cutout (Choice/Select)
- mars_feeder_cattle: Livestock Prices → Feeder Cattle by weight class
- mars_weekly_slaughter: Meat Statistics → Slaughter Counts
- mars_feedlot_cost: Livestock Prices → Steer prices as feedlot proxy

写入 cattle_usa.db 的 mars_* 表。

XLSX 文件下载自 ERS 后缓存到 data/ers_downloads/ 目录，
避免每次运行都重新下载。
"""

from __future__ import annotations

import logging
import os as _os
import sqlite3
from pathlib import Path
from typing import Any

import aiohttp
import openpyxl

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    check_remote_file_changed,
    get_last_date,
    get_proxy,
    record_fetch_meta,
    should_skip_api_call,
)
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# ━━━ ERS 数据源 URL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ERS_BASE_URL: str = "https://www.ers.usda.gov"

ERS_FILES: list[dict[str, str]] = [
    {
        "name": "wholesale_prices",
        "url": f"{ERS_BASE_URL}/media/5538/wholesale-prices.xlsx",
        "local": "wholesale-prices.xlsx",
        "desc": "Wholesale Prices → mars_boxed_beef",
    },
    {
        "name": "livestock_prices",
        "url": f"{ERS_BASE_URL}/media/5536/livestock-prices.xlsx",
        "local": "livestock-prices.xlsx",
        "desc": "Livestock Prices → mars_feeder_cattle + mars_feedlot_cost",
    },
    {
        "name": "meat_statistics_historical",
        "url": f"{ERS_BASE_URL}/media/5529/meat-statistics-tables-historical.xlsx",
        "local": "meat-statistics-historical.xlsx",
        "desc": "Meat Statistics Historical → mars_weekly_slaughter",
    },
]

# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_ers(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA ERS 下载 XLSX 数据并写入源 DB 的 mars_* 表。

    仅处理 ERS 有数据的表：mars_boxed_beef, mars_feeder_cattle,
    mars_weekly_slaughter, mars_feedlot_cost。

    Args:
        source_db_path: 源 DB 路径（cattle_usa.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    db_path = Path(source_db_path)
    total_inserted: int = 0
    total_skipped: int = 0
    total_errors: int = 0

    # 下载目录
    download_dir = _get_download_dir()

    # 确保源 DB 目录存在
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # 连接源 DB
    conn = connect(str(db_path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.row_factory = sqlite3.Row

    try:
        # 确保 mars_* 表存在（复用 mars_adapter 的 DDL）
        _ensure_mars_tables(conn)

        # 增量：时间窗口检查（避免短时间内重复调用）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "ers", min_interval_hours=12):
                    logger.info("ERS: skipped due to recent fetch within 12h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("ERS: time-window check failed, proceeding with full fetch: %s", exc)

        proxy_url: str | None = get_proxy()
        timeout = aiohttp.ClientTimeout(total=120)

        async with guarded_session(timeout=timeout) as session:
            for file_info in ERS_FILES:
                name: str = file_info["name"]
                desc: str = file_info["desc"]
                url: str = file_info["url"]
                local_path: Path = download_dir / file_info["local"]

                logger.info("ERS: processing %s — %s", name, desc)

                try:
                    file_source: str = f"ers_{name}"
                    etag: str | None = None
                    last_mod: str | None = None

                    # 增量：远程文件变更检查（非 full_refresh 时可跳过）
                    try:
                        changed, etag, last_mod = await check_remote_file_changed(
                            session, url, conn, file_source, proxy_url
                        )
                        if not changed and not full_refresh:
                            logger.info("ERS: %s file unchanged, skipping download and parse", name)
                            continue
                    except Exception as exc:
                        logger.debug("ERS: file change check failed for %s, will download: %s", name, exc)

                    # 下载 XLSX（远程已变更、首次运行或 full_refresh 时重新下载）
                    if not local_path.exists() or full_refresh:
                        try:
                            await _download_xlsx(session, url, local_path)
                        except Exception as exc:
                            if local_path.exists():
                                logger.warning("ERS: download failed, using cached %s: %s", local_path, exc)
                            else:
                                raise
                    else:
                        logger.info("ERS: using cached %s", local_path)

                    # 解析 XLSX 并入库（增量：跳过已存在的日期行）
                    if name == "wholesale_prices":
                        ins, skp, err = _parse_wholesale_prices(conn, local_path, full_refresh=full_refresh)
                    elif name == "livestock_prices":
                        ins, skp, err = _parse_livestock_prices(conn, local_path, full_refresh=full_refresh)
                    elif name == "meat_statistics_historical":
                        ins, skp, err = _parse_meat_statistics(conn, local_path, full_refresh=full_refresh)
                    else:
                        ins, skp, err = 0, 0, 0

                    total_inserted += ins
                    total_skipped += skp
                    total_errors += err
                    logger.info(
                        "ERS %s: inserted=%d, skipped=%d, errors=%d",
                        name,
                        ins,
                        skp,
                        err,
                    )

                    # 入库后删除缓存文件
                    try:
                        local_path.unlink(missing_ok=True)
                        logger.debug("ERS %s: removed cached file %s", name, local_path)
                    except Exception as _e:
                        logger.warning(
                            "Swallowed exception (non-fatal, observability added): %s",
                            _e, exc_info=True,
                        )

                    # 记录单文件元数据（ETag / Last-Modified）
                    try:
                        record_fetch_meta(conn, file_source, etag=etag, last_modified=last_mod)
                    except Exception as exc:
                        logger.debug("ERS: failed to record fetch meta for %s: %s", name, exc)

                except Exception as exc:
                    logger.exception("ERS %s: processing failed: %s", name, exc)
                    total_errors += 1

        # 记录整体获取元数据（时间窗口）
        try:
            last_date = get_last_date(conn, "mars_boxed_beef", "report_date")
            record_fetch_meta(conn, "ers", last_date=last_date)
        except Exception as exc:
            logger.debug("ERS: failed to record overall fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "ERS fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 下载 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _get_download_dir() -> Path:
    """获取 ERS XLSX 缓存目录。"""
    # 从项目根目录找 data/ers_downloads
    candidates = [
        Path(_os.getcwd()) / "data" / "ers_downloads",
        Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent / "data" / "ers_downloads",
    ]
    for d in candidates:
        if d.exists():
            return d
    # 默认使用 cwd
    d = Path(_os.getcwd()) / "data" / "ers_downloads"
    d.mkdir(parents=True, exist_ok=True)
    return d


async def _download_xlsx(
    session: aiohttp.ClientSession,
    url: str,
    local_path: Path,
) -> None:
    """下载 XLSX 文件到本地。

    ERS 的 URL 会 redirect 到 CDN，需要 follow redirects。
    """
    logger.info("ERS: downloading %s → %s", url, local_path.name)
    local_path.parent.mkdir(parents=True, exist_ok=True)

    async with session.get(url, allow_redirects=True) as resp:
        if resp.status != 200:
            raise RuntimeError(f"ERS download failed: HTTP {resp.status} for {url}")
        content = await resp.read()

    local_path.write_bytes(content)
    logger.info("ERS: downloaded %d bytes → %s", len(content), local_path)


# ━━━ 解析：Wholesale Prices → mars_boxed_beef ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_wholesale_prices(
    conn: sqlite3.Connection,
    xlsx_path: Path,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """解析 ERS Wholesale Prices XLSX，写入 mars_boxed_beef。

    Historical sheet 结构:
    - Row 1-3: multi-level headers
    - Row 4: "Period", "Choice 1-3, 600-900 lbs", "Select 1-3, 600-900 lbs", ...
    - Row 5+: monthly data from 2000-01-01

    映射:
    - Choice 1-3 → cutout_name="Choice", cutout_type="1-3 600-900 lbs"
    - Select 1-3 → cutout_name="Select", cutout_type="1-3 600-900 lbs"
    """
    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    if "Historical" not in wb.sheetnames:
        logger.warning("ERS: wholesale-prices.xlsx has no 'Historical' sheet")
        return 0, 0, 0

    ws = wb["Historical"]
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # 增量：查询已有最新日期，跳过已存在的日期行
    last_date: str | None = None
    if not full_refresh:
        try:
            last_date = get_last_date(conn, "mars_boxed_beef", "report_date")
        except Exception:
            last_date = None

    # Row 4 has the period + column headers
    # Col A: Period, Col B: Choice, Col C: Select, ...
    for row_idx in range(5, ws.max_row + 1):
        period_val = ws.cell(row=row_idx, column=1).value
        if period_val is None:
            continue

        # Parse period: datetime or string like "2000-01-01"
        if hasattr(period_val, "strftime"):
            report_date = period_val.strftime("%Y-%m-%d")
        else:
            report_date = str(period_val).strip()
            if not report_date or report_date == "NA":
                continue

        # 增量跳过：跳过已存在的日期行
        if last_date and report_date <= last_date:
            continue

        # Choice (column B)
        choice_val = _safe_float(ws.cell(row=row_idx, column=2).value)
        if choice_val is not None:
            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO mars_boxed_beef (
                        report_date, slug_id, slug_name, cutout_name, cutout_type,
                        price_type, price_dollars_per_cwt, load_count, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ERS')
                    """,
                    (
                        report_date,
                        "ers_wholesale",
                        "ERS_Wholesale_Prices",
                        "Choice",
                        "1-3 600-900 lbs",
                        "cutout_value",
                        choice_val,
                        0,
                    ),
                )
                if conn.total_changes > 0:
                    inserted += 1
                else:
                    skipped += 1
            except Exception:
                logger.exception("Unexpected error in ers_adapter")

                errors += 1

        # Select (column C)
        select_val = _safe_float(ws.cell(row=row_idx, column=3).value)
        if select_val is not None:
            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO mars_boxed_beef (
                        report_date, slug_id, slug_name, cutout_name, cutout_type,
                        price_type, price_dollars_per_cwt, load_count, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ERS')
                    """,
                    (
                        report_date,
                        "ers_wholesale",
                        "ERS_Wholesale_Prices",
                        "Select",
                        "1-3 600-900 lbs",
                        "cutout_value",
                        select_val,
                        0,
                    ),
                )
                if conn.total_changes > 0:
                    inserted += 1
                else:
                    skipped += 1
            except Exception:
                logger.exception("Unexpected error in ers_adapter")

                errors += 1

        # Boneless 90% fresh (column D)
        boneless_val = _safe_float(ws.cell(row=row_idx, column=4).value)
        if boneless_val is not None:
            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO mars_boxed_beef (
                        report_date, slug_id, slug_name, cutout_name, cutout_type,
                        price_type, price_dollars_per_cwt, load_count, source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ERS')
                    """,
                    (
                        report_date,
                        "ers_wholesale",
                        "ERS_Wholesale_Prices",
                        "Boneless Beef 90% Fresh",
                        "90% fresh",
                        "cutout_value",
                        boneless_val,
                        0,
                    ),
                )
                if conn.total_changes > 0:
                    inserted += 1
                else:
                    skipped += 1
            except Exception:
                logger.exception("Unexpected error in ers_adapter")

                errors += 1

        # Commit every 12 rows (yearly batches)
        if row_idx % 12 == 0:
            conn.commit()

    conn.commit()
    wb.close()
    return inserted, skipped, errors


# ━━━ 解析：Livestock Prices → mars_feeder_cattle + mars_feedlot_cost ━━━━━━━━━


def _parse_livestock_prices(
    conn: sqlite3.Connection,
    xlsx_path: Path,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """解析 ERS Livestock Prices XLSX，写入 mars_feeder_cattle 和 mars_feedlot_cost。

    Historical sheet 结构:
    - Row 1-3: multi-level headers
    - Row 4: "Period", "TX/OK/NM steers 35-65% Choice", "NE steers 65-80% Choice",
             "Steers 500-550 lbs", "Steers 600-650 lbs", "Steers 750-800 lbs",
             "Heifers 450-500 lbs", "Heifers 700-750 lbs", ...
    - Row 5+: monthly data from 2000-01-01

    映射:
    - Feeder cattle by weight → mars_feeder_cattle
    - Steer prices → mars_feedlot_cost
    """
    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    if "Historical" not in wb.sheetnames:
        logger.warning("ERS: livestock-prices.xlsx has no 'Historical' sheet")
        return 0, 0, 0

    ws = wb["Historical"]
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # 增量：查询已有最新日期，跳过已存在的日期行
    last_date: str | None = None
    if not full_refresh:
        try:
            last_date = get_last_date(conn, "mars_feeder_cattle", "report_date")
        except Exception:
            last_date = None

    # Column mapping for feeder cattle (weight classes)
    # Col D: Steers 500-550 lbs, Col E: Steers 600-650 lbs, Col F: Steers 750-800 lbs
    # Col G: Heifers 450-500 lbs, Col H: Heifers 700-750 lbs
    feeder_columns: list[tuple[int, str, str]] = [
        (4, "500-550 lbs", "Steers"),
        (5, "600-650 lbs", "Steers"),
        (6, "750-800 lbs", "Steers"),
        (7, "450-500 lbs", "Heifers"),
        (8, "700-750 lbs", "Heifers"),
    ]

    # Column mapping for feedlot cost proxy (steer prices as input cost indicator)
    # Col B: TX/OK/NM steers, Col C: NE steers
    feedlot_columns: list[tuple[int, str]] = [
        (2, "TX/OK/NM Steers 35-65% Choice"),
        (3, "NE Steers 65-80% Choice"),
    ]

    for row_idx in range(5, ws.max_row + 1):
        period_val = ws.cell(row=row_idx, column=1).value
        if period_val is None:
            continue

        if hasattr(period_val, "strftime"):
            report_date = period_val.strftime("%Y-%m-%d")
        else:
            report_date = str(period_val).strip()
            if not report_date or report_date == "NA":
                continue

        # 增量跳过：跳过已存在的日期行
        if last_date and report_date <= last_date:
            continue

        # ━━ Feeder Cattle ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
        for col_idx, weight_class, sex in feeder_columns:
            price_val = _safe_float(ws.cell(row=row_idx, column=col_idx).value)
            if price_val is not None:
                state = "OK"  # Oklahoma City basis
                weight_label = f"{sex} {weight_class}"
                try:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO mars_feeder_cattle (
                            report_date, slug_id, slug_name, state, weight_class,
                            price_type, price_dollars_per_cwt, head_count, source
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'ERS')
                        """,
                        (
                            report_date,
                            "ers_livestock",
                            "ERS_Livestock_Prices",
                            state,
                            weight_label,
                            "weighted_avg",
                            price_val,
                            0,
                        ),
                    )
                    if conn.total_changes > 0:
                        inserted += 1
                    else:
                        skipped += 1
                except Exception:
                    logger.exception("Unexpected error in ers_adapter")

                    errors += 1

        # ━━ Feedlot Cost (steer prices as proxy) ━━━━━━━━━━
        for col_idx, cost_label in feedlot_columns:
            price_val = _safe_float(ws.cell(row=row_idx, column=col_idx).value)
            if price_val is not None:
                try:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO mars_feedlot_cost (
                            report_date, slug_id, slug_name, cost_type, cost_category,
                            cost_dollars_per_head, cost_dollars_per_cwt, source
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'ERS')
                        """,
                        (
                            report_date,
                            "ers_livestock",
                            "ERS_Livestock_Prices",
                            cost_label,
                            "Live Cattle Input",
                            None,  # cost_per_head not available from this source
                            price_val,
                        ),
                    )
                    if conn.total_changes > 0:
                        inserted += 1
                    else:
                        skipped += 1
                except Exception:
                    logger.exception("Unexpected error in ers_adapter")

                    errors += 1

        if row_idx % 12 == 0:
            conn.commit()

    conn.commit()
    wb.close()
    return inserted, skipped, errors


# ━━━ 解析：Meat Statistics → mars_weekly_slaughter ━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_meat_statistics(
    conn: sqlite3.Connection,
    xlsx_path: Path,
    full_refresh: bool = False,
) -> tuple[int, int, int]:
    """解析 ERS Meat Statistics Historical XLSX，写入 mars_weekly_slaughter。

    SlaughterCounts-Full sheet 结构:
    - Row 1-3: multi-level headers
    - Row 4+: "Jan-May 2026", "Jan-May 2025", monthly rows...
    - Col A: period label, Col B: Cattle total, Col C: Steers, Col D: Heifers,
      Col E: Beef cows, Col F: Dairy cows, Col G: Bulls, Col H: Calves,
      Col I: Hogs, ...

    使用 Commercial (Col B-H) 数据。
    """
    wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    if "SlaughterCounts-Full" not in wb.sheetnames:
        logger.warning("ERS: meat-statistics-historical.xlsx has no 'SlaughterCounts-Full' sheet")
        return 0, 0, 0

    ws = wb["SlaughterCounts-Full"]
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # 增量：查询已有最新日期，跳过已存在的日期行
    last_date: str | None = None
    if not full_refresh:
        try:
            last_date = get_last_date(conn, "mars_weekly_slaughter", "report_date")
        except Exception:
            last_date = None

    # Column mapping for slaughter categories
    # Col B: Cattle total, Col C: Steers, Col D: Heifers,
    # Col E: Beef cows, Col F: Dairy cows, Col G: Bulls and stags
    slaughter_columns: list[tuple[int, str]] = [
        (2, "Cattle Total"),
        (3, "Steers"),
        (4, "Heifers"),
        (5, "Beef Cows"),
        (6, "Dairy Cows"),
        (7, "Bulls and Stags"),
    ]

    for row_idx in range(4, ws.max_row + 1):
        period_val = ws.cell(row=row_idx, column=1).value
        if period_val is None:
            continue

        # Parse period: "Jan-May 2026", "May-2026", "2020-01-01", etc.
        report_date = _parse_slaughter_period(str(period_val).strip())
        if report_date is None:
            continue

        # 增量跳过：跳过已存在的日期行
        if last_date and report_date <= last_date:
            continue

        for col_idx, category in slaughter_columns:
            head_count_val = _safe_float(ws.cell(row=row_idx, column=col_idx).value)
            if head_count_val is not None:
                try:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO mars_weekly_slaughter (
                            report_date, slug_id, slug_name, species, category,
                            head_count, source
                        ) VALUES (?, ?, ?, ?, ?, ?, 'ERS')
                        """,
                        (
                            report_date,
                            "ers_meat_stats",
                            "ERS_Meat_Statistics",
                            "Cattle",
                            category,
                            int(head_count_val * 1000),  # data is in 1,000 head
                        ),
                    )
                    if conn.total_changes > 0:
                        inserted += 1
                    else:
                        skipped += 1
                except Exception:
                    logger.exception("Unexpected error in ers_adapter")

                    errors += 1

        if row_idx % 12 == 0:
            conn.commit()

    conn.commit()
    wb.close()
    return inserted, skipped, errors


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_slaughter_period(label: str) -> str | None:
    """解析屠宰数据的 period 标签为 YYYY-MM-DD。

    支持格式:
    - "Jan-May 2026" → "2026-05-01"
    - "May-2026" → "2026-05-01"
    - "2020-01-01" → "2020-01-01"
    - "2020" → "2020-01-01"
    """
    import re

    label = label.strip()
    if not label:
        return None

    # 已经是 YYYY-MM-DD 格式
    if re.match(r"^\d{4}-\d{2}-\d{2}", label):
        return label[:10]

    # 格式: "May-2026" or "Jan-May 2026"
    month_map: dict[str, str] = {
        "jan": "01",
        "feb": "02",
        "mar": "03",
        "apr": "04",
        "may": "05",
        "jun": "06",
        "jul": "07",
        "aug": "08",
        "sep": "09",
        "oct": "10",
        "nov": "11",
        "dec": "12",
    }

    # "May-2026"
    m = re.match(r"^([A-Za-z]{3})-(\d{4})$", label)
    if m:
        month_str = m.group(1).lower()
        year = m.group(2)
        month = month_map.get(month_str)
        if month:
            return f"{year}-{month}-01"

    # "Jan-May 2026" → use end month
    m = re.match(r"^[A-Za-z]{3}-([A-Za-z]{3})\s+(\d{4})$", label)
    if m:
        month_str = m.group(1).lower()
        year = m.group(2)
        month = month_map.get(month_str)
        if month:
            return f"{year}-{month}-01"

    # Just year
    m = re.match(r"^(\d{4})$", label)
    if m:
        return f"{m.group(1)}-01-01"

    return None


def _ensure_mars_tables(conn: sqlite3.Connection) -> None:
    """确保 mars_* 表存在（从 mars_adapter 复用 DDL）。"""
    from backend.src.apps.crawler.cattle_global.infrastructure.adapters.mars_adapter import (
        _MARS_BOXED_BEEF_DDL,
        _MARS_FEEDER_CATTLE_DDL,
        _MARS_FEEDLOT_COST_DDL,
        _MARS_WEEKLY_SLAUGHTER_DDL,
    )

    conn.execute(_MARS_BOXED_BEEF_DDL)
    conn.execute(_MARS_FEEDER_CATTLE_DDL)
    conn.execute(_MARS_WEEKLY_SLAUGHTER_DDL)
    conn.execute(_MARS_FEEDLOT_COST_DDL)
    conn.commit()


def _safe_float(val: Any) -> float | None:
    """安全转换为浮点数。"""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    try:
        s = str(val).strip()
        if not s or s.upper() == "NA":
            return None
        return float(s)
    except (TypeError, ValueError):
        return None
