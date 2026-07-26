"""阿根廷 IPCVA (Instituto de Promoción de la Carne Vacuna Argentina) 数据获取适配器。

数据来源：IPCVA Agrositio (https://ipcva.agrositio.com/)
下载方式：HTTP 下载 HTML 页面 → BeautifulSoup 解析表格 → 写入源 DB。

旧版 ipcva.com.ar 已停止服务（全部 404），数据已迁移至 ipcva.agrositio.com。

6 个数据表：
1. ipcva_avg_weights       — 平均重量
2. ipcva_consumer_prices   — 消费者价格
3. ipcva_consumption       — 消费量
4. ipcva_precios_gancho    — 钩价
5. ipcva_precios_pie       — 活牛价格
6. ipcva_production        — 产量
"""

from __future__ import annotations

import hashlib
import logging
import re
from typing import Any

import aiohttp
from bs4 import BeautifulSoup

from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

SOURCE = "argentina_ipcva"

# IPCVA Agrositio 基础 URL
IPCVA_BASE_URL = "https://ipcva.agrositio.com"

# IPCVA 数据页面映射：table_name → URL path
# 实际路径在 /estadisticas/ 子目录下（PHP 页面），首页为新闻聚合页。
# 通过抓取 https://ipcva.agrositio.com/estadisticas/ 确认的路径：
IPCVA_PAGES = {
    "ipcva_avg_weights": "/estadisticas/vista_pesos_promedio.php",
    "ipcva_consumer_prices": "/estadisticas/vista_precios_consumidor.php",
    "ipcva_consumption": "/estadisticas/vista_consumos_promedio.php",
    "ipcva_precios_gancho": "/estadisticas/vista_precios.php?id=2",
    "ipcva_precios_pie": "/estadisticas/vista_precios.php?id=1",
    "ipcva_production": "/estadisticas/vista_produccion.php",
}

HTTP_TIMEOUT = 60
HTTP_RETRIES = 3
HTTP_DELAY = 2


async def fetch_argentina_ipcva(source_db_path: str, full_refresh: bool = False) -> dict:
    """从 IPCVA Agrositio 解析 HTML 表格数据并写入源 DB。

    逐页面下载 HTML → 用 BeautifulSoup 解析表格 → 写入 SQLite。
    增量模式：通过 fetch_state 表跳过已完成的页面。

    Args:
        source_db_path: 源 DB 路径（cattle_argentina.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    conn = connect(source_db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    # 确保元数据表
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT, last_data_date TEXT DEFAULT '',
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)
    conn.commit()

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-AR,es;q=0.9,en;q=0.8,zh;q=0.7",
    }

    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for table_name, url_path in IPCVA_PAGES.items():
                # 检查增量（full_refresh 时跳过）
                if not full_refresh:
                    cur = conn.execute(
                        "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                        (SOURCE, table_name, "latest"),
                    )
                    row = cur.fetchone()
                    if row and row[0]:
                        logger.debug("IPCVA %s: already fetched, skip", table_name)
                        total_skipped += 1
                        continue

                url = f"{IPCVA_BASE_URL}{url_path}"
                logger.info("IPCVA: fetching %s from %s", table_name, url)

                try:
                    html_text = await _fetch_page(session, url, table_name)

                    # 解析 HTML 表格
                    rows = _parse_html_tables(html_text, table_name)

                    if not rows:
                        logger.warning("IPCVA %s: no data rows parsed", table_name)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'),'')",
                            (SOURCE, table_name, "latest"),
                        )
                        conn.commit()
                        total_skipped += 1
                        continue

                    # 确保表存在
                    _ensure_table_dynamic(conn, table_name, rows[0])

                    # 写入数据
                    count = _insert_rows(conn, table_name, rows)

                    # 提取最新数据的日期作为 last_data_date
                    last_date = _extract_last_date(rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'),?)",
                        (SOURCE, table_name, "latest", count, last_date or ""),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("IPCVA %s: done, %d rows", table_name, count)

                except Exception as exc:
                    logger.warning("IPCVA %s: %s", table_name, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info(
        "IPCVA fetch complete: inserted=%d, skipped=%d, errors=%d",
        total_inserted,
        total_skipped,
        total_errors,
    )
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 辅助函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _extract_last_date(rows: list[dict[str, Any]]) -> str | None:
    """从解析后的数据行中提取最新日期。

    优先查找 'period' 或 'date' 列，取最后一行（按时间升序）的值。
    注意：此函数假设数据行按时间升序排列（即 rows[-1] 为最新记录）。

    Args:
        rows: 解析后的数据行列表

    Returns:
        最新日期字符串，或 None
    """
    if not rows:
        return None
    # 尝试常见日期列名
    for date_col in ("period", "date", "fecha", "mes", "ano"):
        if date_col in rows[-1]:
            val = rows[-1][date_col]
            return str(val) if val is not None else None
    return None


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 页面下载
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

async def _fetch_page(
    session: aiohttp.ClientSession,
    url: str,
    table_name: str,
) -> str:
    """下载页面 HTML（含重试）。

    Args:
        session: aiohttp session
        url: 目标 URL
        table_name: 表名（用于日志）

    Returns:
        HTML 文本

    Raises:
        RuntimeError: 全部重试失败
    """
    for attempt in range(HTTP_RETRIES):
        try:
            async with session.get(url) as resp:
                if resp.status == 404:
                    logger.warning(
                        "IPCVA %s: HTTP 404, URL may have changed: %s",
                        table_name,
                        url,
                    )
                    raise RuntimeError(f"HTTP 404 for {url}")
                if resp.status != 200:
                    raise RuntimeError(f"HTTP {resp.status}")
                html_text = await resp.text()
            return html_text
        except Exception as exc:
            if attempt == HTTP_RETRIES - 1:
                raise
            logger.warning(
                "IPCVA %s: retry %d/%d: %s",
                table_name,
                attempt + 1,
                HTTP_RETRIES,
                exc,
            )
            await asyncio.sleep(HTTP_DELAY)

    # 不应到达此处
    raise RuntimeError(f"Failed to fetch {url} after {HTTP_RETRIES} retries")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# HTML 表格解析
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _parse_html_tables(html_text: str, table_name: str) -> list[dict[str, Any]]:
    """解析 IPCVA Agrositio HTML 页面中的表格数据。

    查找页面中所有 <table> 元素，提取表头和行数据。
    支持西班牙语月份名称和数值格式。

    Args:
        html_text: 原始 HTML 文本
        table_name: 表名（用于日志）

    Returns:
        数据行列表（每行为 dict）
    """
    soup = BeautifulSoup(html_text, "html.parser")
    all_rows: list[dict[str, Any]] = []

    tables = soup.find_all("table")
    if not tables:
        logger.warning("IPCVA %s: no <table> elements found in HTML", table_name)
        return all_rows

    for table in tables:
        # 提取表头
        header_row = table.find("tr")
        if header_row is None:
            continue

        headers: list[str] = []
        for th in header_row.find_all(["th", "td"]):
            headers.append(_clean_col_name(th.get_text(strip=True)))

        if not headers:
            # 尝试使用第一行数据作为表头
            data_rows = table.find_all("tr")[1:]
        else:
            data_rows = table.find_all("tr")[1:]

        for tr in data_rows:
            cells = tr.find_all(["td", "th"])
            if not cells:
                continue

            row: dict[str, Any] = {}
            for idx, cell in enumerate(cells):
                val = cell.get_text(strip=True)
                if val in ("-", "", ".", "N/A", "n/a", "s/d", "S/D"):
                    continue

                # 确定列名
                if idx < len(headers):
                    col_name = headers[idx]
                else:
                    col_name = f"col_{idx}"

                # 尝试转为数值（处理西班牙语数字格式：1.234,56）
                num_val = _try_parse_number(val)
                if num_val is not None:
                    row[col_name] = num_val
                else:
                    row[col_name] = val

            if row:
                all_rows.append(row)

    return all_rows


def _try_parse_number(val: str) -> float | None:
    """尝试将西班牙语格式的字符串转为浮点数。

    处理格式：1.234,56 → 1234.56,  -1.234,56 → -1234.56
    """
    if not val or not isinstance(val, str):
        return None

    cleaned = val.strip()

    # 处理百分比
    if cleaned.endswith("%"):
        cleaned = cleaned[:-1].strip()
        try:
            return float(cleaned.replace(".", "").replace(",", "."))
        except ValueError:
            return None

    # 处理带千位分隔符的数字
    if re.match(r"^-?\d{1,3}(\.\d{3})*(,\d+)?$", cleaned):
        cleaned = cleaned.replace(".", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return None

    # 纯数字
    try:
        return float(cleaned)
    except ValueError:
        return None


def _clean_col_name(name: str) -> str:
    """清理列名：去除特殊字符、空白。"""
    name = name.strip()
    name = re.sub(r"[^\w\u4e00-\u9fff]+", "_", name)
    name = name.strip("_")
    return name or "col"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据库操作
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def _ensure_table_dynamic(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    """基于样本数据动态建表。"""
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        col_name = _clean_col_name(key)
        if col_name in ("index", "level_0"):
            continue
        if isinstance(val, (int, float)):
            col_defs.append(f'"{col_name}" REAL')
        else:
            col_defs.append(f'"{col_name}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    """批量插入行（含 row_hash 去重）。"""
    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = [c for c in row.keys() if c not in ("index", "level_0")]
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception as exc:
            logger.debug("IPCVA insert error: %s", exc)

    conn.commit()
    return count
