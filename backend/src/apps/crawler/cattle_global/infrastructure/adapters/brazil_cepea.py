"""巴西 CEPEA/ESALQ 活牛价格 XLS 下载适配器。

数据来源：CEPEA (Centro de Estudos Avançados em Economia Aplicada) / ESALQ。
下载方式：XLS 文件下载 → 解析 → 写入源 DB。

迁移自 cattle_global/src/scrape/scrape_cepea_brazil.py (330 行)。
"""

from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import aiohttp
import pandas as pd

logger = logging.getLogger(__name__)

SOURCE = "brazil_cepea"

# CEPEA 活牛价格 XLS URL（可能需要更新）
CEPEA_URLS = [
    {
        "key": "cepea_cattle_price",
        "table": "cepea_cattle_price",
        "desc": "CEPEA/ESALQ 活牛价格 (BRL)",
        "url": "https://www.cepea.esalq.usp.br/br/indicador/series/boi-gordo.aspx",
    },
]

HTTP_TIMEOUT = 30
HTTP_RETRIES = 3


async def fetch_brazil_cepea(source_db_path: str) -> dict:
    """从 CEPEA 下载活牛价格 XLS 数据并写入源 DB。

    Args:
        source_db_path: 源 DB 路径（cattle_brazil.db）

    Returns:
        {"inserted": int, "skipped": int, "errors": int}
    """
    total_inserted = 0
    total_errors = 0

    conn = sqlite3.connect(source_db_path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=OFF")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS fetch_state (
            source TEXT, dataset TEXT, slice_key TEXT,
            completed INTEGER DEFAULT 0, row_count INTEGER DEFAULT 0,
            updated_at TEXT,
            PRIMARY KEY (source, dataset, slice_key)
        )
    """)

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    try:
        async with aiohttp.ClientSession(headers=headers, timeout=timeout) as session:
            for src in CEPEA_URLS:
                key = src["key"]
                table_name = src["table"]

                cur = conn.execute(
                    "SELECT completed FROM fetch_state WHERE source=? AND dataset=? AND slice_key=?",
                    (SOURCE, key, "latest"),
                )
                row = cur.fetchone()
                if row and row[0]:
                    logger.debug("CEPEA %s: already fetched, skip", key)
                    continue

                logger.info("CEPEA: fetching %s (%s)", key, src["desc"])

                try:
                    async with session.get(src["url"]) as resp:
                        if resp.status != 200:
                            logger.warning("CEPEA %s: HTTP %d", key, resp.status)
                            total_errors += 1
                            continue

                        html = await resp.text()

                    # 从 HTML 页面提取 XLS 下载链接
                    xls_url = _extract_xls_url(html, src["url"])
                    if not xls_url:
                        logger.warning("CEPEA %s: could not find XLS download link", key)
                        total_errors += 1
                        continue

                    # 下载 XLS
                    async with session.get(xls_url) as resp2:
                        if resp2.status != 200:
                            logger.warning("CEPEA %s XLS: HTTP %d", key, resp2.status)
                            total_errors += 1
                            continue

                        content = await resp2.read()

                    # 解析 XLS
                    rows = _parse_cepea_xls(content, key)

                    if not rows:
                        logger.warning("CEPEA %s: no data rows", key)
                        conn.execute(
                            "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,0,datetime('now'))",
                            (SOURCE, key, "latest"),
                        )
                        conn.commit()
                        continue

                    # 确保表存在
                    _ensure_table_dynamic(conn, table_name, rows[0])

                    # 写入
                    count = _insert_rows(conn, table_name, rows)
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_state VALUES(?,?,?,1,?,datetime('now'))",
                        (SOURCE, key, "latest", count),
                    )
                    conn.commit()
                    total_inserted += count
                    logger.info("CEPEA %s: done, %d rows", key, count)

                except Exception as exc:
                    logger.error("CEPEA %s: %s", key, exc)
                    total_errors += 1

    finally:
        conn.close()

    logger.info("CEPEA fetch complete: inserted=%d, errors=%d", total_inserted, total_errors)
    return {"inserted": total_inserted, "skipped": 0, "errors": total_errors}


def _extract_xls_url(html: str, base_url: str) -> str | None:
    """从 CEPEA HTML 页面提取 XLS 下载链接。"""
    # 常见模式：href="...xls" 或 href="...xlsx"
    patterns = [
        r'href="([^"]*\.xlsx?)"',
        r'href="([^"]*\.xls\b[^"]*)"',
    ]
    for pattern in patterns:
        matches = re.findall(pattern, html, re.IGNORECASE)
        if matches:
            url = matches[0]
            if not url.startswith("http"):
                from urllib.parse import urljoin

                url = urljoin(base_url, url)
            return url
    return None


def _parse_cepea_xls(data: bytes, source_key: str) -> list[dict[str, Any]]:
    """解析 CEPEA XLS 数据。"""
    with tempfile.NamedTemporaryFile(suffix=".xls", delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name

    try:
        # CEPEA 通常用 .xls 格式（xlrd 引擎）
        raw = pd.read_excel(tmp_path, engine="xlrd", header=None)
    except Exception as e:
        logger.exception("Unexpected error in brazil_cepea")

        try:
            raw = pd.read_excel(tmp_path, engine="openpyxl", header=None)
        except Exception as exc:
            logger.warning("CEPEA %s: parse error: %s", source_key, exc)
            return []
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    if raw.empty:
        return []

    # 查找日期列和数值列
    date_col = None
    value_cols = []
    for col in raw.columns:
        first_val = raw[col].iloc[0] if len(raw) > 0 else None
        if isinstance(first_val, str) and re.match(r"\d{2}/\d{2}/\d{4}", str(first_val)):
            date_col = col
        elif pd.api.types.is_numeric_dtype(raw[col]):
            value_cols.append(col)

    if date_col is None:
        # 尝试第一列
        date_col = raw.columns[0]
        value_cols = [c for c in raw.columns[1:] if pd.api.types.is_numeric_dtype(raw[c])]

    # 提取数据行
    rows = []
    for _, row_data in raw.iterrows():
        date_val = row_data[date_col]
        if pd.isna(date_val):
            continue

        r: dict[str, Any] = {"date": str(date_val)}
        for vc in value_cols:
            val = row_data[vc]
            if not pd.isna(val):
                r[f"value_{vc}"] = float(val)

        if len(r) > 1:  # 有除了 date 之外的数据
            rows.append(r)

    return rows


def _ensure_table_dynamic(conn: sqlite3.Connection, table_name: str, sample: dict) -> None:
    cursor = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    )
    if cursor.fetchone():
        return

    col_defs = []
    for key, val in sample.items():
        if isinstance(val, (int, float)):
            col_defs.append(f'"{key}" REAL')
        else:
            col_defs.append(f'"{key}" TEXT')

    col_defs.append('"row_hash" TEXT PRIMARY KEY')
    create_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" ({", ".join(col_defs)})'
    conn.execute(create_sql)
    conn.commit()


def _insert_rows(conn: sqlite3.Connection, table: str, rows: list[dict]) -> int:
    count = 0
    for row in rows:
        stable = str(sorted(row.items()))
        rh = hashlib.md5(stable.encode("utf-8")).hexdigest()
        row["row_hash"] = rh

        cols = list(row.keys())
        quoted = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join("?" for _ in cols)
        values = tuple(row.get(c) for c in cols)

        try:
            conn.execute(
                f'INSERT OR IGNORE INTO "{table}" ({quoted}) VALUES ({placeholders})',
                values,
            )
            count += 1
        except Exception as e:
            logger.exception("Unexpected error in brazil_cepea")

            pass

    conn.commit()
    return count
