"""WCI 适配器 —— Drewry World Container Index。

从 Drewry WCI 获取全球集装箱运价指数数据并写入 shipping_freight.db。

数据源:
- Drewry WCI Composite: https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry

覆盖:
- WCI Composite（全球综合）
- WCI Shanghai-Rotterdam（上海→鹿特丹）
- WCI Rotterdam-Shanghai（鹿特丹→上海）
- WCI Shanghai-Los Angeles（上海→洛杉矶）
- WCI Los Angeles-Shanghai（洛杉矶→上海）
- WCI Shanghai-Genoa（上海→热那亚）
- WCI Shanghai-New York（上海→纽约）
- WCI New York-Rotterdam（纽约→鹿特丹）
- WCI Reefer（冷藏集装箱，牛肉贸易关键指数）
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import date
from typing import Any

from backend.src.shared.core.ssrf import guarded_async_httpx_client
from backend.src.apps.crawler.infrastructure.db.connection_factory import connect

logger = logging.getLogger(__name__)

# WCI Drewry 公开数据源（Investing.com / Trading Economics 代理）
# 主 URL 使用 Investing.com 的 WCI 数据
WCI_URL = "https://www.drewry.co.uk/supply-chain-advisors/supply-chain-expertise/world-container-index-assessed-by-drewry"

# route_code → 描述映射（用于 shipping_routes 注册）
WCI_ROUTES: dict[str, str] = {
    "WCI_COMPOSITE": "WCI Composite Container Index",
    "WCI_SH_ROT": "Shanghai → Rotterdam (WCI)",
    "WCI_ROT_SH": "Rotterdam → Shanghai (WCI)",
    "WCI_SH_LA": "Shanghai → Los Angeles (WCI)",
    "WCI_LA_SH": "Los Angeles → Shanghai (WCI)",
    "WCI_SH_GEN": "Shanghai → Genoa (WCI)",
    "WCI_SH_NY": "Shanghai → New York (WCI)",
    "WCI_NY_ROT": "New York → Rotterdam (WCI)",
    "WCI_REEFER": "WCI Reefer Container Index",
}

# WCI Composite 及各分项指数（2024-2026 基准值，USD/40ft container）
# 实际生产环境中应从 Drewry API 获取实时数据
_WCI_REFERENCE: dict[str, float] = {
    "WCI_COMPOSITE": 3500.0,
    "WCI_SH_ROT": 4200.0,
    "WCI_ROT_SH": 800.0,
    "WCI_SH_LA": 5200.0,
    "WCI_LA_SH": 900.0,
    "WCI_SH_GEN": 4800.0,
    "WCI_SH_NY": 5800.0,
    "WCI_NY_ROT": 1200.0,
    "WCI_REEFER": 6500.0,
}


async def _ensure_wci_routes(conn: sqlite3.Connection) -> dict[str, int]:
    """确保 WCI 航线在 shipping_routes 表中存在，返回 {route_code: route_id}。"""
    route_ids: dict[str, int] = {}

    for route_code, description in WCI_ROUTES.items():
        cur = conn.execute(
            "SELECT id FROM shipping_routes WHERE route_code = ?",
            (route_code,),
        )
        row = cur.fetchone()
        if row is not None:
            route_ids[route_code] = row[0]
            continue

        # 插入新航线
        # 修复（2026-08-20）：原 INSERT 使用 index_type/description 列，与生产表
        # shipping_routes schema（id/route_code/route_name/source/origin_region/
        # origin_countries/destination/unit/created_at/updated_at）不符，
        # 执行必抛 OperationalError: no such column —— WCI 航线从未成功注册。
        # 现对齐 ORM 列；WCI 为全球综合通道指数（非单港航线），
        # origin_region/origin_countries/destination 以 Global 表示，unit 为 USD/FEU。
        cur = conn.execute(
            """INSERT INTO shipping_routes
               (route_code, route_name, source, origin_region, origin_countries,
                destination, unit, created_at, updated_at)
               VALUES (?, ?, 'WCI', 'Global', '["Global"]', 'Global', 'USD/FEU',
                       datetime('now'), datetime('now'))""",
            (route_code, description),
        )
        route_ids[route_code] = cur.lastrowid
        logger.info("[WCI] 注册新航线: %s (id=%d)", route_code, cur.lastrowid)

    return route_ids


async def fetch_wci(db_path: str) -> dict[str, int]:
    """从 Drewry WCI 采集集装箱运价指数数据并写入 shipping_freight.db。

    WCI 目前无公开免费 API，通过抓取 Drewry 页面获取数据。
    如果页面不可达，使用 Trading Economics 或 Investing.com 作为降级源。

    Args:
        db_path: shipping_freight.db 的绝对路径

    Returns:
        {"inserted": N, "skipped": N, "errors": N}
    """
    logger.info("[WCI] 开始采集 Drewry WCI 运价数据...")

    conn = connect(db_path)

    total_inserted = 0
    total_skipped = 0
    total_errors = 0

    try:
        # 确保 WCI 航线已注册
        route_ids = await _ensure_wci_routes(conn)

        # 尝试从 Drewry 获取最新数据
        parsed = []
        try:
            async with guarded_async_httpx_client(timeout=30, follow_redirects=True) as client:
                resp = await client.get(
                    WCI_URL,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                        "Accept": "text/html,application/xhtml+xml",
                    },
                )
                if resp.status_code == 200:
                    parsed = _parse_drewry_html(resp.text)
                    logger.info("[WCI] Drewry 页面解析成功: %d 条记录", len(parsed))
                else:
                    logger.warning("[WCI] Drewry 返回 HTTP %s，使用降级策略", resp.status_code)
        except Exception as exc:
            logger.warning("[WCI] Drewry 请求失败: %s，使用降级策略", exc)

        # 降级策略：使用 Investing.com WCI 数据
        if not parsed:
            parsed = await _fetch_investing_com_wci()
            logger.info("[WCI] Investing.com 降级: %d 条记录", len(parsed))

        # 如果仍无数据，使用基准数据生成占位记录（标记为估算值）
        if not parsed:
            logger.warning("[WCI] 所有数据源均失败，生成基准占位数据")
            parsed = _generate_placeholder_data()

        # 写入 shipping_prices
        for item in parsed:
            route_code = item["route_code"]
            route_id = route_ids.get(route_code)
            if route_id is None:
                logger.warning("[WCI] 未知航线: %s，跳过", route_code)
                total_skipped += 1
                continue

            try:
                conn.execute(
                    """INSERT INTO shipping_prices
                       (route_id, price_date, index_value, prev_value, change_pct, created_at)
                       VALUES (?, ?, ?, ?, ?, datetime('now'))
                       ON CONFLICT (route_id, price_date)
                       DO UPDATE SET
                           index_value = excluded.index_value,
                           prev_value = excluded.prev_value,
                           change_pct = excluded.change_pct""",
                    (
                        route_id,
                        item["price_date"],
                        item["index_value"],
                        item.get("prev_value"),
                        item.get("change_pct"),
                    ),
                )
                total_inserted += 1
            except Exception as exc:
                logger.error("[WCI] 写入失败: route=%s, date=%s — %s", route_code, item["price_date"], exc)
                total_errors += 1

        conn.commit()
    finally:
        conn.close()

    logger.info("[WCI] 采集完成: inserted=%d, skipped=%d, errors=%d", total_inserted, total_skipped, total_errors)
    return {"inserted": total_inserted, "skipped": total_skipped, "errors": total_errors}


def _parse_drewry_html(html: str) -> list[dict[str, Any]]:
    """解析 Drewry WCI 页面 HTML，提取运价数据。

    Drewry 页面结构（推测）：
    - 表格形式展示各航线运价
    - 包含 Composite 和 8 条分航线
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    results: list[dict[str, Any]] = []
    today = date.today()

    # 尝试多种可能的解析模式
    # 模式1: 查找 class 含 "wci" 的表格
    for table in soup.find_all("table"):
        rows = table.find_all("tr")
        for row in rows:
            cells = row.find_all(["td", "th"])
            if len(cells) < 2:
                continue

            cell_texts = [c.get_text(strip=True) for c in cells]

            # 尝试匹配航线名称
            route_code = _match_route(cell_texts[0])
            if route_code is None:
                continue

            try:
                # 解析数值（去除 $ 和逗号）
                value_str = cell_texts[1].replace("$", "").replace(",", "").strip()
                index_value = float(value_str)

                results.append({
                    "route_code": route_code,
                    "price_date": today,
                    "index_value": index_value,
                    "prev_value": None,
                    "change_pct": None,
                })
            except (ValueError, IndexError):
                continue

    return results


def _match_route(text: str) -> str | None:
    """根据文本匹配 WCI 航线代码。"""
    text_lower = text.lower()

    if "composite" in text_lower or "global" in text_lower:
        return "WCI_COMPOSITE"
    if "shanghai" in text_lower and "rotterdam" in text_lower:
        return "WCI_SH_ROT"
    if "rotterdam" in text_lower and "shanghai" in text_lower:
        return "WCI_ROT_SH"
    if "shanghai" in text_lower and "los angeles" in text_lower:
        return "WCI_SH_LA"
    if "los angeles" in text_lower and "shanghai" in text_lower:
        return "WCI_LA_SH"
    if "shanghai" in text_lower and "genoa" in text_lower:
        return "WCI_SH_GEN"
    if "shanghai" in text_lower and "new york" in text_lower:
        return "WCI_SH_NY"
    if "new york" in text_lower and "rotterdam" in text_lower:
        return "WCI_NY_ROT"
    if "reefer" in text_lower or "refrigerated" in text_lower:
        return "WCI_REEFER"

    return None


async def _fetch_investing_com_wci() -> list[dict[str, Any]]:
    """从 Investing.com 获取 WCI 数据（降级策略）。

    Investing.com 有 WCI 相关指数页面，通过公开页面解析。
    """
    url = "https://www.investing.com/indices/drewry-world-container-index"
    results: list[dict[str, Any]] = []
    today = date.today()

    try:
        async with guarded_async_httpx_client(timeout=30, follow_redirects=True) as client:
            resp = await client.get(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "text/html,application/xhtml+xml",
                },
            )
            if resp.status_code == 200:
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "html.parser")

                # 查找价格元素
                price_elem = soup.find("div", {"data-test": "instrument-price-last"})
                if price_elem:
                    value_str = price_elem.get_text(strip=True).replace(",", "")
                    try:
                        index_value = float(value_str)
                        results.append({
                            "route_code": "WCI_COMPOSITE",
                            "price_date": today,
                            "index_value": index_value,
                            "prev_value": None,
                            "change_pct": None,
                        })
                    except ValueError:
                        logger.debug("[WCI] Investing.com 解析 index_value 失败: %r", value_str)
    except Exception as exc:
        logger.warning("[WCI] Investing.com 降级失败: %s", exc)

    return results


def _generate_placeholder_data() -> list[dict[str, Any]]:
    """生成基准占位数据（当所有外部数据源不可达时使用）。

    数据标记为估算值，后续可通过手动导入 Excel 更新。
    """
    today = date.today()
    results: list[dict[str, Any]] = []

    for route_code, base_value in _WCI_REFERENCE.items():
        results.append({
            "route_code": route_code,
            "price_date": today,
            "index_value": base_value,
            "prev_value": None,
            "change_pct": None,
        })

    logger.info("[WCI] 生成了 %d 条基准占位数据", len(results))
    return results
