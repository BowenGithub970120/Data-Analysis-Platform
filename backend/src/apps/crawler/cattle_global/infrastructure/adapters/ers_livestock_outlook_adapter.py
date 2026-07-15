"""USDA ERS Livestock, Dairy, and Poultry Outlook 数据下载适配器。

数据来源：USDA ERS Livestock, Dairy, and Poultry Outlook (PDF)。
解析 PDF 提取牛肉产量、消费、出口、进口预测数据。

写入 cattle_usa.db 的表 ers_livestock_outlook。

环境变量：
- 无需额外 API Key（公开 PDF 下载）

依赖：
- pip install PyPDF2 pdfplumber（PDF 解析）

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

# USDA ERS Livestock, Dairy, and Poultry Outlook 最新 PDF URL
ERS_LIVESTOCK_OUTLOOK_URL: str = (
    "https://www.ers.usda.gov/webdocs/outlooks/ldpm-372.pdf"
)

# 备选 URL 列表
ERS_LIVESTOCK_ALT_URLS: list[str] = [
    "https://www.ers.usda.gov/webdocs/outlooks/ldpm-372.pdf",
    "https://downloads.usda.library.cornell.edu/usda-esmis/files/z316qz00q/",
]

# 关注的牛肉指标关键词（PDF 文本中匹配）
BEEF_KEYWORDS: dict[str, list[str]] = {
    "production": ["beef production", "commercial beef production", "total beef production"],
    "consumption": ["beef consumption", "domestic consumption", "per capita consumption", "domestic disappearance"],
    "exports": ["beef exports", "beef and veal exports", "total exports"],
    "imports": ["beef imports", "beef and veal imports", "total imports"],
    "prices": ["fed steer price", "feeder steer price", "cattle price", "steer price"],
}

HTTP_TIMEOUT: int = 60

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


async def fetch_ers_livestock_outlook(source_db_path: str) -> dict[str, int]:
    """从 USDA ERS Livestock Outlook PDF 拉取牛肉预测数据并写入源 DB。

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
        conn.execute(_ERS_LIVESTOCK_OUTLOOK_DDL)
        conn.commit()

        timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            pdf_bytes: bytes | None = None
            source_url: str = ERS_LIVESTOCK_OUTLOOK_URL

            # 尝试主 URL
            try:
                async with session.get(ERS_LIVESTOCK_OUTLOOK_URL) as resp:
                    if resp.status == 200:
                        pdf_bytes = await resp.read()
                        logger.info(
                            "ERS Livestock Outlook: downloaded PDF from %s (%d bytes)",
                            ERS_LIVESTOCK_OUTLOOK_URL,
                            len(pdf_bytes),
                        )
                    else:
                        logger.warning(
                            "ERS Livestock Outlook: HTTP %d from %s, trying alternates",
                            resp.status,
                            ERS_LIVESTOCK_OUTLOOK_URL,
                        )
            except aiohttp.ClientError as exc:
                logger.warning("ERS Livestock Outlook: primary URL failed: %s", exc)

            # 尝试备选 URL
            if pdf_bytes is None:
                for alt_url in ERS_LIVESTOCK_ALT_URLS:
                    try:
                        async with session.get(alt_url) as resp:
                            if resp.status == 200:
                                pdf_bytes = await resp.read()
                                source_url = alt_url
                                logger.info(
                                    "ERS Livestock Outlook: downloaded PDF from alt %s (%d bytes)",
                                    alt_url,
                                    len(pdf_bytes),
                                )
                                break
                    except aiohttp.ClientError:
                        continue

            if pdf_bytes is None:
                logger.warning(
                    "ERS Livestock Outlook: could not download PDF from any source, "
                    "gracefully skipping"
                )
                return {"inserted": 0, "skipped": 0, "errors": 0}

            # 解析 PDF
            inserted, skipped, errors = _parse_pdf_and_insert(
                conn=conn,
                pdf_bytes=pdf_bytes,
                source_url=source_url,
            )
            total_inserted += inserted
            total_skipped += skipped
            total_errors += errors

    finally:
        conn.close()

    logger.info(
        "ERS Livestock Outlook fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━ PDF 解析与插入 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_pdf_and_insert(
    conn: sqlite3.Connection,
    pdf_bytes: bytes,
    source_url: str,
) -> tuple[int, int, int]:
    """解析 PDF 二进制内容，提取牛肉指标并写入表。

    使用 pdfplumber 优先，回退到 PyPDF2。

    Returns:
        (inserted, skipped, errors)
    """
    inserted: int = 0
    skipped: int = 0
    errors: int = 0

    text: str = ""

    # 尝试 pdfplumber
    try:
        from io import BytesIO

        import pdfplumber

        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            pages_text: list[str] = []
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    pages_text.append(page_text)
            text = "\n".join(pages_text)
            logger.info(
                "ERS Livestock Outlook: extracted %d chars via pdfplumber (%d pages)",
                len(text),
                len(pdf.pages),
            )
    except ImportError:
        logger.debug("pdfplumber not available, trying PyPDF2")
    except Exception as exc:
        logger.warning("ERS Livestock Outlook: pdfplumber failed: %s, trying PyPDF2", exc)

    # 回退到 PyPDF2
    if not text:
        try:
            from io import BytesIO

            from PyPDF2 import PdfReader

            reader = PdfReader(BytesIO(pdf_bytes))
            pages_text: list[str] = []
            for page in reader.pages:
                page_text = page.extract_text()
                if page_text:
                    pages_text.append(page_text)
            text = "\n".join(pages_text)
            logger.info(
                "ERS Livestock Outlook: extracted %d chars via PyPDF2 (%d pages)",
                len(text),
                len(reader.pages),
            )
        except ImportError:
            logger.warning(
                "ERS Livestock Outlook: neither pdfplumber nor PyPDF2 available, "
                "skipping PDF parse (install: pip install pdfplumber)"
            )
            return inserted, skipped, errors
        except Exception as exc:
            logger.warning("ERS Livestock Outlook: PyPDF2 failed: %s", exc)
            return inserted, skipped, errors

    if not text:
        logger.warning("ERS Livestock Outlook: no text extracted from PDF")
        return inserted, skipped, errors

    # 解析文本提取结构化数据
    lines: list[str] = text.split("\n")
    fetched_at: str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 尝试从文本中提取年份 + 数值
    import re

    current_year: int = datetime.now().year
    year_pattern = re.compile(r"(20\d{2})")

    for line in lines:
        line = line.strip()
        if not line:
            continue

        # 检测年份
        year_match = year_pattern.search(line)
        if year_match:
            try:
                current_year = int(year_match.group(1))
            except ValueError:
                pass

        line_lower = line.lower()

        for category, keywords in BEEF_KEYWORDS.items():
            for kw in keywords:
                if kw in line_lower:
                    # 尝试提取数值（查找行中的数字）
                    numbers = re.findall(r"([\d,]+\.?\d*)", line)
                    if not numbers:
                        continue

                    # 取最后一个合理的数值
                    for num_str in reversed(numbers):
                        value = _safe_float(num_str)
                        if value is not None and 0 < value < 100000:
                            unit: str = _guess_unit(category, line_lower)
                            is_forecast: int = 1 if (
                                "forecast" in line_lower
                                or "projected" in line_lower
                                or "estimate" in line_lower
                            ) else 0

                            quarter: str = ""
                            if "q1" in line_lower or "first quarter" in line_lower:
                                quarter = "Q1"
                            elif "q2" in line_lower or "second quarter" in line_lower:
                                quarter = "Q2"
                            elif "q3" in line_lower or "third quarter" in line_lower:
                                quarter = "Q3"
                            elif "q4" in line_lower or "fourth quarter" in line_lower:
                                quarter = "Q4"

                            metric_label = kw.replace("beef", "").strip().title()
                            if not metric_label:
                                metric_label = category.title()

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
                                        current_year,
                                        quarter,
                                        value,
                                        is_forecast,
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
                                logger.warning(
                                    "ERS Livestock Outlook: insert error: %s", exc
                                )
                                errors += 1
                            break  # 每个 keyword 只匹配一次

    conn.commit()
    logger.info(
        "ERS Livestock Outlook: parsed and inserted %d rows (%d skipped, %d errors)",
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
