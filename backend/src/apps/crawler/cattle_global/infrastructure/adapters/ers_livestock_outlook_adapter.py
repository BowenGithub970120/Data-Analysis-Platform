"""USDA ERS Livestock, Dairy, and Poultry Outlook 数据下载适配器。

数据来源：USDA ERS Livestock and Meat Domestic Data。
解析 XLSX/ZIP 提取牛肉产量、消费、出口、进口预测数据。

写入 cattle_usa.db 的表 ers_livestock_outlook。

环境变量：
- 无需额外 API Key（公开下载）

依赖：
- pip install openpyxl（XLSX 解析，项目已安装）

迁移模式：遵循现有 adapter 的函数式模式（参考 nass_cold_storage_adapter.py）。

2026-07-14 修复：
- 旧 URL (ers.usda.gov/webdocs/outlooks/ldpm-372.pdf) 已 404
- 改为从 ERS Livestock Domestic Data 页面抓取下载链接
- 页面 URL: https://www.ers.usda.gov/data-products/livestock-and-meat-domestic-data/
- 如果页面抓取失败，优雅降级返回空数据
"""

from __future__ import annotations

import logging
import re
import sqlite3
from datetime import datetime, timezone
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import aiohttp
from bs4 import BeautifulSoup

from backend.src.shared.core.ssrf import guarded_session
from backend.src.apps.crawler.cattle_global.infrastructure.shared.backup_guard import backup_db
from backend.src.apps.crawler.cattle_global.infrastructure.shared.incremental_utils import (
    check_remote_file_changed,
    get_last_date,
    get_proxy,
    record_fetch_meta,
    should_skip_api_call,
)

logger = logging.getLogger(__name__)

# ━━━ 数据源配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# USDA ERS Livestock Domestic Data 页面
ERS_LIVESTOCK_PAGE_URL: str = "https://www.ers.usda.gov/data-products/livestock-and-meat-domestic-data/"

# 关注的牛肉指标关键词
BEEF_KEYWORDS: dict[str, list[str]] = {
    "production": ["beef production", "commercial beef production", "total beef production"],
    "consumption": ["beef consumption", "domestic consumption", "per capita consumption", "domestic disappearance"],
    "exports": ["beef exports", "beef and veal exports", "total exports"],
    "imports": ["beef imports", "beef and veal imports", "total imports"],
    "prices": ["fed steer price", "feeder steer price", "cattle price", "steer price"],
}

HTTP_TIMEOUT: int = 600  # ZIP 约 1MB，ERS 服务器较慢

# ━━━ DDL ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_ERS_LIVESTOCK_OUTLOOK_DDL: str = """
CREATE TABLE IF NOT EXISTS ers_livestock_outlook (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    metric TEXT NOT NULL,
    unit TEXT NOT NULL DEFAULT '',
    year INTEGER NOT NULL,
    quarter TEXT DEFAULT '',
    value REAL,
    is_forecast INTEGER NOT NULL DEFAULT 0,
    source_url TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(category, metric, year, quarter)
)
"""


# ━━━ 主函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def fetch_ers_livestock_outlook(source_db_path: str, full_refresh: bool = False) -> dict[str, int]:
    """从 USDA ERS Livestock Domestic Data 拉取牛肉预测数据并写入源 DB。

    流程：
    1. GET ERS 页面 HTML
    2. 用 BeautifulSoup 提取 XLSX/ZIP 下载链接
    3. 下载文件并解析
    4. 如果无法获取，优雅降级返回空数据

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

    # full_refresh: 强制重新下载写入。数据表不清空——写入路径按
    # UNIQUE(category, metric, year, quarter) 做 INSERT OR IGNORE（幂等 upsert），
    # 避免清表后灌数失败丢数据。
    if full_refresh:
        backup_db(str(db_path), "ers_livestock_outlook_full_refresh")
        logger.info("ERS Livestock Outlook: full_refresh enabled, upsert overwrite")

    try:
        conn.execute(_ERS_LIVESTOCK_OUTLOOK_DDL)
        conn.commit()

        # 增量：时间窗口检查（避免短时间内重复调用）
        if not full_refresh:
            try:
                if should_skip_api_call(conn, "ers_livestock_outlook", min_interval_hours=12):
                    logger.info("ERS Livestock Outlook: skipped due to recent fetch within 12h")
                    return {"inserted": 0, "skipped": 0, "errors": 0}
            except Exception as exc:
                logger.debug("ERS Livestock Outlook: time-window check failed, proceeding: %s", exc)

        timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT, connect=60, sock_read=None)
        headers = {"User-Agent": "Mozilla/5.0 (compatible; cattle-global/1.0; +mailto:admin@example.com)"}

        async with guarded_session(timeout=timeout, headers=headers) as session:
            # 步骤 1：获取页面，提取下载链接
            download_url: str | None = None
            try:
                download_url = await _extract_download_url(session, ERS_LIVESTOCK_PAGE_URL)
            except Exception as exc:
                logger.warning("ERS Livestock Outlook: failed to extract download URL: %s", exc)

            if download_url is None:
                logger.warning(
                    "ERS Livestock Outlook: could not find download link on page, gracefully degrading to empty result"
                )
                conn.close()
                return {"inserted": 0, "skipped": 0, "errors": 0}

            logger.info("ERS Livestock Outlook: found download URL: %s", download_url)

            # 增量：远程文件变更检查（非 full_refresh 时可跳过下载）
            etag: str | None = None
            last_mod: str | None = None
            if not full_refresh:
                try:
                    changed, etag, last_mod = await check_remote_file_changed(
                        session, download_url, conn, "ers_livestock_outlook", get_proxy()
                    )
                    if not changed:
                        logger.info("ERS Livestock Outlook: file unchanged, skipping download and parse")
                        try:
                            record_fetch_meta(conn, "ers_livestock_outlook")
                        except Exception as _e:
                            logger.warning(
                                "Swallowed exception (non-fatal, observability added): %s",
                                _e, exc_info=True,
                            )
                        return {"inserted": 0, "skipped": 0, "errors": 0}
                except Exception as exc:
                    logger.debug("ERS Livestock Outlook: file change check failed, will download: %s", exc)

            # 步骤 2：下载文件
            try:
                async with session.get(download_url) as resp:
                    if resp.status != 200:
                        logger.warning("ERS Livestock Outlook: HTTP %d from %s", resp.status, download_url)
                        conn.close()
                        return {"inserted": 0, "skipped": 0, "errors": 0}

                    content_type = resp.headers.get("Content-Type", "")
                    file_bytes: bytes = await resp.read()
                    logger.info(
                        "ERS Livestock Outlook: downloaded %d bytes (type=%s)",
                        len(file_bytes),
                        content_type,
                    )
            except aiohttp.ClientError as exc:
                logger.warning("ERS Livestock Outlook: download error: %s", exc)
                conn.close()
                return {"inserted": 0, "skipped": 0, "errors": 0}

            # 步骤 3：解析文件
            inserted, skipped, errors = _parse_file_and_insert(
                conn=conn,
                file_bytes=file_bytes,
                content_type=content_type,
                source_url=download_url,
            )
            total_inserted += inserted
            total_skipped += skipped
            total_errors += errors

        # 记录获取元数据
        try:
            last_year = get_last_date(conn, "ers_livestock_outlook", "year")
            record_fetch_meta(conn, "ers_livestock_outlook", last_date=last_year, etag=etag, last_modified=last_mod)
        except Exception as exc:
            logger.debug("ERS Livestock Outlook: failed to record fetch meta: %s", exc)

    finally:
        conn.close()

    logger.info(
        "ERS Livestock Outlook fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ 下载链接提取 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


async def _extract_download_url(session: aiohttp.ClientSession, page_url: str) -> str | None:
    """从 ERS Livestock Domestic Data 页面提取下载链接。

    查找策略：
    1. 在页面中查找 .xlsx 或 .zip 下载链接
    2. 优先匹配包含 "livestock" 或 "meat" 关键词的链接
    3. 处理相对路径
    """
    try:
        async with session.get(page_url) as resp:
            if resp.status != 200:
                logger.warning("ERS Livestock Outlook: page HTTP %d", resp.status)
                return None
            html: str = await resp.text()
    except aiohttp.ClientError as exc:
        logger.warning("ERS Livestock Outlook: page fetch error: %s", exc)
        return None

    soup = BeautifulSoup(html, "lxml")

    # 收集所有下载链接
    download_links: list[str] = []
    for a_tag in soup.find_all("a", href=True):
        href: str = a_tag.get("href", "").strip()
        href_without_query = href.split("?")[0]
        href_lower = href_without_query.lower()

        # 匹配 .xlsx, .zip 文件（可能带 ?v= 查询参数）
        if href_lower.endswith(".xlsx") or href_lower.endswith(".zip"):
            full_url = href if href.startswith("http") else urljoin(page_url, href)
            download_links.append(full_url)

    if not download_links:
        # 放宽条件：也尝试匹配包含 "download" 关键词的链接
        for a_tag in soup.find_all("a", href=True):
            href = a_tag.get("href", "").strip()
            text = a_tag.get_text(strip=True).lower()
            href_without_query = href.split("?")[0]
            if "download" in text or "download" in href.lower():
                if any(ext in href_without_query.lower() for ext in [".xlsx", ".xls", ".zip", ".csv"]):
                    full_url = href if href.startswith("http") else urljoin(page_url, href)
                    download_links.append(full_url)

    if not download_links:
        logger.warning("ERS Livestock Outlook: no download links found on page")
        return None

    # 优先匹配 machine-readable ZIP 文件
    for link in download_links:
        link_lower = link.lower()
        if "machine-readable" in link_lower or "machine_readable" in link_lower:
            logger.info("ERS Livestock Outlook: matched machine-readable ZIP: %s", link)
            return link

    # 其次匹配 livestock / meat 关键词
    for link in download_links:
        link_lower = link.lower()
        if "livestock" in link_lower or "meat" in link_lower:
            logger.info("ERS Livestock Outlook: matched preferred download link: %s", link)
            return link

    # 回退：取第一个链接
    logger.info("ERS Livestock Outlook: using first download link: %s", download_links[0])
    return download_links[0]


# ━━━ 文件解析与插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_file_and_insert(
    conn: sqlite3.Connection,
    file_bytes: bytes,
    content_type: str,
    source_url: str,
) -> tuple[int, int, int]:
    """解析下载的文件（XLSX 或 ZIP）并提取牛肉指标。

    Returns:
        (inserted, skipped, errors)
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    # 尝试解析 XLSX
    if source_url.lower().endswith(".xlsx") or "spreadsheet" in content_type.lower():
        inserted, skipped, errors = _parse_xlsx_and_insert(conn, file_bytes, source_url)
        if inserted > 0:
            return inserted, skipped, errors

    # 尝试解析 ZIP（可能包含 XLSX）
    if source_url.lower().endswith(".zip") or "zip" in content_type.lower():
        inserted, skipped, errors = _parse_zip_and_insert(conn, file_bytes, source_url)
        if inserted > 0:
            return inserted, skipped, errors

    # 如果直接解析失败，尝试当做 XLSX
    if inserted == 0:
        inserted, skipped, errors = _parse_xlsx_and_insert(conn, file_bytes, source_url)

    return inserted, skipped, errors


def _parse_xlsx_and_insert(
    conn: sqlite3.Connection,
    file_bytes: bytes,
    source_url: str,
) -> tuple[int, int, int]:
    """解析 XLSX 文件提取牛肉指标数据。"""
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    try:
        import openpyxl

        wb = openpyxl.load_workbook(BytesIO(file_bytes), read_only=True, data_only=True)
        logger.info(
            "ERS Livestock Outlook: XLSX loaded, %d sheet(s): %s",
            len(wb.sheetnames),
            wb.sheetnames,
        )
    except ImportError:
        logger.warning("ERS Livestock Outlook: openpyxl not available, skipping XLSX parse")
        return inserted, skipped, errors
    except Exception as exc:
        logger.warning("ERS Livestock Outlook: failed to open XLSX: %s", exc)
        return inserted, skipped, errors

    fetched_at: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    current_year: int = datetime.now().year

    # 增量：查询已有最新年份，跳过已存在的年份行
    skip_year: int | None = None
    try:
        _last = get_last_date(conn, "ers_livestock_outlook", "year")
        if _last:
            skip_year = int(_last)
    except Exception:
        skip_year = None

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows_data: list[list[Any]] = []

        for row in ws.iter_rows(values_only=True):
            if row and any(cell is not None for cell in row):
                rows_data.append(list(row))

        if len(rows_data) < 2:
            continue

        # 尝试从 sheet 中找到牛肉相关数据
        # 遍历所有行，查找包含关键词的行
        for row in rows_data:
            row_text: str = " ".join(str(c).lower() for c in row if c is not None)
            if not row_text:
                continue

            for category, keywords in BEEF_KEYWORDS.items():
                for kw in keywords:
                    if kw in row_text:
                        # 尝试提取数值
                        numbers: list[float] = []
                        for cell in row:
                            if isinstance(cell, (int, float)) and cell != 0:
                                numbers.append(float(cell))

                        if not numbers:
                            continue

                        # 检测年份（从行文本或邻近行）
                        year_match = re.search(r"(20\d{2})", row_text)
                        year: int = int(year_match.group(1)) if year_match else current_year

                        # 增量跳过：跳过已存在的年份行
                        if skip_year is not None and year <= skip_year:
                            break

                        is_forecast: int = (
                            1 if ("forecast" in row_text or "projected" in row_text or "estimate" in row_text) else 0
                        )

                        unit: str = _guess_unit(category, row_text)
                        metric_label: str = kw.replace("beef", "").strip().title()
                        if not metric_label:
                            metric_label = category.title()

                        for value in numbers:
                            if 0 < abs(value) < 100000:
                                try:
                                    conn.execute(
                                        """
                                        INSERT OR IGNORE INTO ers_livestock_outlook (
                                            category, metric, unit, year, quarter,
                                            value, is_forecast, source_url, fetched_at
                                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                                        """,
                                        (
                                            category,
                                            metric_label,
                                            unit,
                                            year,
                                            "",
                                            value,
                                            is_forecast,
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
                                    logger.warning("ERS Livestock Outlook: insert error: %s", exc)
                                    errors += 1
                        break  # 每个 keyword 只匹配一次

    wb.close()
    conn.commit()

    if inserted == 0:
        logger.info("ERS Livestock Outlook: no matching beef data found in XLSX")

    return inserted, skipped, errors


def _parse_zip_and_insert(
    conn: sqlite3.Connection,
    file_bytes: bytes,
    source_url: str,
) -> tuple[int, int, int]:
    """解析 ZIP 文件，提取其中的 CSV/XLSX 并解析。"""
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    try:
        import zipfile

        with zipfile.ZipFile(BytesIO(file_bytes)) as zf:
            all_names: list[str] = zf.namelist()
            csv_names: list[str] = [n for n in all_names if n.lower().endswith(".csv")]
            xlsx_names: list[str] = [n for n in all_names if n.lower().endswith(".xlsx")]

            logger.info(
                "ERS Livestock Outlook: ZIP contains %d files (%d CSV, %d XLSX)",
                len(all_names),
                len(csv_names),
                len(xlsx_names),
            )

            # 处理 XLSX 文件
            for xlsx_name in xlsx_names:
                try:
                    xlsx_bytes = zf.read(xlsx_name)
                    ins, skp, err = _parse_xlsx_and_insert(conn, xlsx_bytes, source_url)
                    inserted += ins
                    skipped += skp
                    errors += err
                except Exception as exc:
                    logger.warning("ERS Livestock Outlook: failed to parse %s from ZIP: %s", xlsx_name, exc)

            # 处理 CSV 文件（ERS machine-readable ZIP 包含 CSV）
            for csv_name in csv_names:
                try:
                    csv_bytes = zf.read(csv_name)
                    csv_text = csv_bytes.decode("utf-8", errors="replace")
                    ins, skp, err = _parse_csv_and_insert(conn, csv_text, csv_name, source_url)
                    inserted += ins
                    skipped += skp
                    errors += err
                except Exception as exc:
                    logger.warning("ERS Livestock Outlook: failed to parse %s from ZIP: %s", csv_name, exc)

    except ImportError:
        logger.warning("ERS Livestock Outlook: zipfile module not available")
    except Exception as exc:
        logger.warning("ERS Livestock Outlook: failed to open ZIP: %s", exc)

    return inserted, skipped, errors


def _parse_csv_and_insert(
    conn: sqlite3.Connection,
    csv_text: str,
    csv_name: str,
    source_url: str,
) -> tuple[int, int, int]:
    """解析 ZIP 中的 CSV 文件，提取牛肉相关指标。

    支持的 CSV 文件（基于 ERS livestock-domestic-data-machine-readable-files.zip）:
    - MeatStats.csv: 肉类统计数据（产量、消费、进出口等）
    - LivestockPrices.csv: 牲畜价格
    - MeatSD.csv: 肉类供需
    """
    import csv as csv_module

    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    csv_name_lower = csv_name.lower()

    # 只处理牛肉相关的 CSV
    beef_related = any(kw in csv_name_lower for kw in ["meatstat", "livestockprice", "meatsd", "wholesaleprice"])
    if not beef_related:
        logger.debug("ERS Livestock Outlook: skipping non-beef CSV: %s", csv_name)
        return inserted, skipped, errors

    reader = csv_module.DictReader(StringIO(csv_text))
    if reader.fieldnames is None:
        return inserted, skipped, errors

    fetched_at: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    current_year: int = datetime.now().year

    # 增量：查询已有最新年份，跳过已存在的年份行
    skip_year: int | None = None
    try:
        _last = get_last_date(conn, "ers_livestock_outlook", "year")
        if _last:
            skip_year = int(_last)
    except Exception:
        skip_year = None

    for row in reader:
        row_lower = {k.lower().strip(): v.strip() for k, v in row.items() if v}

        # 提取年份
        year_str = row_lower.get("year", row_lower.get("year_id", ""))
        try:
            year = int(year_str) if year_str else current_year
        except (ValueError, TypeError):
            year = current_year

        # 增量跳过：跳过已存在的年份行
        if skip_year is not None and year <= skip_year:
            continue

        # 检测是否是牛肉相关行
        row_text = " ".join(str(v).lower() for v in row.values() if v)
        if "beef" not in row_text and "cattle" not in row_text and "steer" not in row_text:
            continue

        # 确定 category
        category = "production"
        for cat_name, keywords in BEEF_KEYWORDS.items():
            for kw in keywords:
                if kw.replace("beef ", "") in row_text:
                    category = cat_name
                    break

        # 尝试提取数值
        value = None
        metric_label = ""
        # 2026-08-24 数据治理修复：month_id/timeperiod_id/quarter_id 等维度 id 列
        # 必须排除——它们的值是 1~17 的序号而非指标值（曾导致整表存错位序号数据，
        # 见 ers_livestock_outlook 清空记录）。以 month/timeperiod/quarter/year 开头
        # 的列一律视为维度键，不参与指标提取。
        for col_name, col_value in row.items():
            col_lower = col_name.lower().strip()
            if (
                col_lower in ("year", "year_id", "period", "commodity", "commodity_desc", "unit", "source")
                or col_lower.startswith(("month", "timeperiod", "quarter", "year"))
            ):
                continue
            val = _safe_float(col_value)
            if val is not None and abs(val) > 0.001 and abs(val) < 100000:
                value = val
                metric_label = col_name
                break

        if value is None or not metric_label:
            continue

        is_forecast = 1 if ("forecast" in row_text or "projected" in row_text or "estimate" in row_text) else 0
        unit = _guess_unit(category, row_text)

        try:
            conn.execute(
                """
                INSERT OR IGNORE INTO ers_livestock_outlook (
                    category, metric, unit, year, quarter,
                    value, is_forecast, source_url, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (category, metric_label, unit, year, "", value, is_forecast, source_url, fetched_at),
            )
            changes = conn.execute("SELECT changes()").fetchone()[0]
            if changes > 0:
                inserted += 1
            else:
                skipped += 1
        except sqlite3.IntegrityError:
            skipped += 1
        except Exception as exc:
            logger.warning("ERS Livestock Outlook: CSV insert error: %s", exc)
            errors += 1

    conn.commit()
    logger.info(
        "ERS Livestock Outlook: CSV %s parsed: inserted=%d, skipped=%d, errors=%d",
        csv_name,
        inserted,
        skipped,
        errors,
    )
    return inserted, skipped, errors


# ━━━ 辅助函数 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _guess_unit(category: str, line_lower: str) -> str:
    """根据 category 和文本内容猜测单位。"""
    if "price" in category:
        return "USD/cwt"
    if "per capita" in line_lower:
        return "lbs per capita"
    if "production" in category:
        return "Million lbs"
    if "consumption" in category:
        return "Million lbs"
    if "export" in category or "import" in category:
        return "Million lbs"
    return ""


def _safe_float(val: Any) -> float | None:
    """安全转换为浮点数。"""
    if val is None:
        return None
    try:
        cleaned = str(val).replace(",", "").replace("$", "").replace("%", "").strip()
        return float(cleaned)
    except (TypeError, ValueError):
        return None
