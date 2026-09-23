"""BDTI 适配器 —— 波罗的海油轮运价指数。

从 stockq.org 采集油轮运价指数数据并写入 shipping_freight.db。

数据源:
- BDTI: https://www.stockq.org/index/BDTI.php
- BCTI: https://www.stockq.org/index/BCTI.php

覆盖 BDTI（原油油轮）和 BCTI（成品油油轮）两条指数。
"""

from __future__ import annotations

import logging
import re
import sqlite3
from datetime import datetime
from typing import Any

from bs4 import BeautifulSoup

from backend.src.shared.core.ssrf import guarded_async_httpx_client
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# route_code → stockq URL 映射
_URL_MAP: dict[str, str] = {
    "BDTI_IDX": "https://www.stockq.org/index/BDTI.php",
    "BCTI_IDX": "https://www.stockq.org/index/BCTI.php",
}


async def fetch_bdti(db_path: str) -> dict[str, int]:
    """从 stockq.org 采集 BDTI 系列指数数据并写入 shipping_freight.db。

    对每条航线（BDTI/BCTI）分别请求对应的 stockq 页面，
    解析 HTML 中的历史数据表格。

    Args:
        db_path: shipping_freight.db 的绝对路径

    Returns:
        {"inserted": N, "skipped": N, "errors": N}
    """
    logger.info("[BDTI] 开始采集运价数据...")

    conn = connect(db_path)

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    try:
        async with guarded_async_httpx_client(timeout=30, follow_redirects=True) as client:
            for route_code, url in _URL_MAP.items():
                # 查找 route_id
                cur = conn.execute(
                    "SELECT id FROM shipping_routes WHERE route_code = ?",
                    (route_code,),
                )
                route_row = cur.fetchone()
                if route_row is None:
                    logger.warning("[BDTI] 未找到航线: %s，跳过", route_code)
                    total_skipped += 1
                    continue

                route_id = route_row[0]

                try:
                    resp = await client.get(
                        url,
                        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                    )
                    if resp.status_code != 200:
                        logger.warning("[BDTI] %s 返回 HTTP %s", route_code, resp.status_code)
                        total_errors += 1
                        continue

                    parsed = _parse_stockq_table(resp.text)
                    inserted = _write_parsed_rows(conn, route_id, parsed)
                    total_inserted += inserted

                    logger.info("[BDTI] %s: 采集到 %d 条记录 (inserted=%d)", route_code, len(parsed), inserted)

                except Exception as exc:
                    logger.error("[BDTI] %s 采集失败: %s", route_code, exc)
                    total_errors += 1

        conn.commit()
    finally:
        conn.close()

    logger.info("[BDTI] 采集完成: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _parse_stockq_table(html: str) -> list[dict[str, Any]]:
    """解析 stockq.org 页面的历史数据表格。

    表格结构: Date | Index | Change%
    """
    soup = BeautifulSoup(html, "html.parser")
    results: list[dict[str, Any]] = []

    tables = soup.find_all("table")
    for table in tables:
        rows = table.find_all("tr")
        in_data = False
        for row in rows:
            cells = row.find_all("td")
            cell_texts = [c.get_text(strip=True) for c in cells]

            if len(cell_texts) >= 2 and cell_texts[0] == "Date" and cell_texts[1] == "Index":
                in_data = True
                continue

            if in_data and len(cell_texts) >= 1:
                if any(kw in cell_texts[0] for kw in ["相關基金", "名稱", "技術線圖", "一日"]):
                    break

            if not in_data:
                continue

            if len(cell_texts) >= 2:
                date_str = cell_texts[0]
                index_str = cell_texts[1]
                change_str = cell_texts[2] if len(cell_texts) >= 3 else ""

                if not re.match(r"\d{4}/\d{2}/\d{2}", date_str):
                    continue

                try:
                    price_date = datetime.strptime(date_str, "%Y/%m/%d").date()
                    price_value = float(index_str.replace(",", ""))

                    change_pct = None
                    if change_str and change_str != "-":
                        try:
                            change_pct = float(change_str.replace("%", ""))
                        except ValueError:
                            logger.debug("[BDTI] 无法解析涨跌幅: %r", change_str)

                    results.append({
                        "price_date": price_date,
                        "price": price_value,
                        "change_pct": change_pct,
                    })
                except (ValueError, TypeError) as exc:
                    logger.debug("[BDTI] 解析行失败: %s — %s", cell_texts, exc)

    return results


def _write_parsed_rows(conn: sqlite3.Connection, route_id: int, parsed: list[dict[str, Any]]) -> int:
    """将解析后的 stockq 行写入 shipping_prices 表。"""
    inserted = 0
    for item in parsed:
        price_date = item["price_date"]
        index_value = item["price"]
        change_pct = item.get("change_pct")

        try:
            conn.execute(
                """INSERT INTO shipping_prices (route_id, price_date, index_value, prev_value, change_pct, created_at)
                   VALUES (?, ?, ?, NULL, ?, datetime('now'))
                   ON CONFLICT (route_id, price_date)
                   DO UPDATE SET
                       index_value = excluded.index_value,
                       change_pct = excluded.change_pct""",
                (route_id, price_date, index_value, change_pct),
            )
            inserted += 1
        except Exception as exc:
            logger.error("[BDTI] 写入失败: route_id=%s, date=%s — %s", route_id, price_date, exc)

    return inserted
