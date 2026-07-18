"""CCFI 采集器 —— 中国出口集装箱运价指数。

数据源：上海航运交易所（SSE）英文站 CCFI
网址：https://en.sse.net.cn/indices/ccfinew.jsp

采集 13 条航线（12 条分航线 + 1 条综合指数 CCFI_COMP）。
"""

from __future__ import annotations

import logging
from datetime import date as date_type

from backend.src.apps.shipping.domain.value_objects import DataSource
from backend.src.apps.shipping.infrastructure.collectors.base import BaseCollector

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_CCFI_PRIMARY_URL = "https://en.sse.net.cn/indices/ccfinew.jsp"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_CCFI_ROUTES: list[dict] = [
    {
        "route_code": "CCFI_COMP",
        "route_name": "综合指数",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_EUR",
        "route_name": "欧洲航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Europe",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_MED",
        "route_name": "地中海航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Mediterranean",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_USW",
        "route_name": "美西航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "North_America_West",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_USE",
        "route_name": "美东航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "North_America_East",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_PG",
        "route_name": "波斯湾航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Persian_Gulf",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_ANZ",
        "route_name": "澳新航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Oceania",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_SAF",
        "route_name": "南非航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "South_Africa",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_SAM",
        "route_name": "南美航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "South_America_East",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_WA_EA",
        "route_name": "东西非航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "West_East_Africa",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_JPN",
        "route_name": "日本航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Japan",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_SEA",
        "route_name": "东南亚航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Southeast_Asia",
        "unit": "index_points",
    },
    {
        "route_code": "CCFI_KOR",
        "route_name": "韩国航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Korea",
        "unit": "index_points",
    },
]

# 航线名称关键词 → route_code 映射（用于 HTML 表格行匹配）
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "综合指数": "CCFI_COMP",
    "欧洲": "CCFI_EUR",
    "地中海": "CCFI_MED",
    "美西": "CCFI_USW",
    "美东": "CCFI_USE",
    "波斯湾": "CCFI_PG",
    "澳新": "CCFI_ANZ",
    "南非": "CCFI_SAF",
    "南美": "CCFI_SAM",
    "东西非": "CCFI_WA_EA",
    "日本": "CCFI_JPN",
    "东南亚": "CCFI_SEA",
    "韩国": "CCFI_KOR",
}


class CcfiCollector(BaseCollector):
    """CCFI（中国出口集装箱运价指数）采集器。

    从上海航运交易所英文站采集出口集装箱运价指数数据，
    覆盖 12 条分航线 + 1 条综合指数，共 13 条航线。
    """

    source: DataSource = DataSource.CCFI

    def get_routes(self) -> list[dict]:
        """返回 CCFI 数据源覆盖的航线定义。"""
        return _CCFI_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 CCFI 运价数据。

        采集策略：
        1. 请求主 URL
        2. 解析 HTML 中的运价表格
        3. 按航线名称关键词匹配 13 条航线
        4. HTML 解析失败时降级为文本解析
        5. price_date 取当前日期

        Returns:
            采集到的运价数据列表
        """
        logger.info("[CCFI] 开始采集运价数据...")

        html = await self._http_get(_CCFI_PRIMARY_URL)

        if html is None:
            logger.error("[CCFI] 请求失败，返回空列表")
            return []

        # 解析 HTML 表格
        try:
            records = self._parse_ccfi_html(html)
            logger.info("[CCFI] 采集完成，共 %d 条记录", len(records))
            return records
        except Exception as exc:
            logger.error("[CCFI] HTML 解析失败: %s", exc)
            return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_ccfi_html(self, html: str) -> list[dict]:
        """解析 CCFI 网页中的运价表格。

        网页结构推测：包含一个 HTML 表格，每行代表一条航线，
        列顺序大致为：航线名称 | 最新指数 | 上期指数 | 环比变化(%)。

        使用关键词模糊匹配航线名称，不硬编码表格行索引。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []

        # 使用通用表格解析
        table_data = self._parse_html_table(html, css_selector="table")
        if not table_data:
            # 尝试更宽泛的选择器
            table_data = self._parse_html_table(
                html,
                css_selector="table.table, table.data-table, .index-table table",
            )

        if not table_data:
            logger.warning("[CCFI] 未找到 HTML 表格数据，尝试文本解析...")
            return self._parse_text_fallback(html)

        today_str = date_type.today().isoformat()

        # 遍历表格行，用关键词模糊匹配航线名称
        for row in table_data:
            if len(row) < 2:
                continue

            # 尝试在所有单元格中匹配航线名称
            route_code = self._match_route_by_keywords(row)
            if route_code is None:
                continue

            # 从匹配行中提取数值
            numeric_values: list[float] = []
            for cell in row:
                val = self._safe_float(cell)
                if val is not None:
                    numeric_values.append(val)

            if len(numeric_values) < 1:
                continue

            index_value = numeric_values[0]
            prev_value = numeric_values[1] if len(numeric_values) > 1 else None
            change_pct = numeric_values[2] if len(numeric_values) > 2 else None

            records.append(
                {
                    "route_code": route_code,
                    "price_date": today_str,
                    "index_value": index_value,
                    "prev_value": prev_value,
                    "change_pct": change_pct,
                }
            )

        return records

    def _parse_text_fallback(self, html: str) -> list[dict]:
        """文本解析降级方案 —— 当表格解析失败时，尝试从页面文本中提取数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "lxml")
        # 移除 script/style 标签
        for tag in soup(["script", "style", "meta", "link"]):
            tag.decompose()

        text_lines = [line.strip() for line in soup.get_text(separator="\n").splitlines() if line.strip()]

        # 尝试在文本行中查找航线名称和数值
        for line in text_lines:
            for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
                if pattern in line:
                    # 尝试从文本中提取数值
                    numbers: list[float] = []
                    for word in line.replace(",", " ").split():
                        val = self._safe_float(word)
                        if val is not None:
                            numbers.append(val)

                    if len(numbers) >= 1:
                        records.append(
                            {
                                "route_code": route_code,
                                "price_date": today_str,
                                "index_value": numbers[0],
                                "prev_value": numbers[1] if len(numbers) > 1 else None,
                                "change_pct": numbers[2] if len(numbers) > 2 else None,
                            }
                        )
                    break

        return records

    def _match_route_by_keywords(self, row: list[str]) -> str | None:
        """遍历表格行中的所有单元格，用关键词映射匹配航线。

        不依赖列索引，而是检查每个单元格文本是否包含关键词。

        Args:
            row: 表格行数据（单元格文本列表）

        Returns:
            匹配到的 route_code，未匹配时返回 None
        """
        for cell_text in row:
            if not cell_text:
                continue
            for keyword, route_code in _ROUTE_NAME_PATTERNS.items():
                if keyword in cell_text:
                    return route_code
        return None
