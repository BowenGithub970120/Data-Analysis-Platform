"""SCFI 采集器 —— 上海出口集装箱运价指数。

数据源：上海航运交易所（SSE）SCFI
网址：https://www.sse.net.cn/index/singleIndex?indexType=scfi
备用网址：https://en.sse.net.cn/indices/scfinew.jsp

采集 16 条航线（15 条分航线 + 1 条综合指数 SCFI_COMP）。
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

_SCFI_PRIMARY_URL = "https://www.sse.net.cn/index/singleIndex?indexType=scfi"
_SCFI_FALLBACK_URL = "https://en.sse.net.cn/indices/scfinew.jsp"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_SCFI_ROUTES: list[dict] = [
    {
        "route_code": "SCFI_COMP",
        "route_name": "综合指数",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Global",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_EUR",
        "route_name": "欧洲航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Europe",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_MED",
        "route_name": "地中海航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Mediterranean",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_USW",
        "route_name": "美西航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "North_America_West",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_USE",
        "route_name": "美东航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "North_America_East",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_PG",
        "route_name": "波斯湾航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Persian_Gulf",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_ANZ",
        "route_name": "澳新航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Oceania",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_SAF",
        "route_name": "南非航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "South_Africa",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_SAM",
        "route_name": "南美航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "South_America_East",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_WAF",
        "route_name": "西非航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "West_Africa",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_JPN_KOR",
        "route_name": "日本关西航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Japan_Kansai",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_SEA",
        "route_name": "东南亚航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Southeast_Asia",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_KOR",
        "route_name": "韩国航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Korea",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_TAIWAN",
        "route_name": "台湾航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Taiwan",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_HKG",
        "route_name": "香港航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "Hong_Kong",
        "unit": "USD",
    },
    {
        "route_code": "SCFI_EAST_AFR",
        "route_name": "东非航线（出口）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "East_Africa",
        "unit": "USD",
    },
]

# 航线名称关键词 → route_code 映射（用于 HTML 表格行匹配）
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "综合指数": "SCFI_COMP",
    "欧洲": "SCFI_EUR",
    "地中海": "SCFI_MED",
    "美西": "SCFI_USW",
    "美东": "SCFI_USE",
    "波斯湾": "SCFI_PG",
    "澳新": "SCFI_ANZ",
    "南非": "SCFI_SAF",
    "南美": "SCFI_SAM",
    "西非": "SCFI_WAF",
    "日本关西": "SCFI_JPN_KOR",
    "东南亚": "SCFI_SEA",
    "韩国": "SCFI_KOR",
    "台湾": "SCFI_TAIWAN",
    "香港": "SCFI_HKG",
    "东非": "SCFI_EAST_AFR",
}


class ScfiCollector(BaseCollector):
    """SCFI（上海出口集装箱运价指数）采集器。

    从上海航运交易所网站采集出口集装箱运价指数数据，
    覆盖 15 条分航线 + 1 条综合指数，共 16 条航线。
    """

    source: DataSource = DataSource.SCFI

    def get_routes(self) -> list[dict]:
        """返回 SCFI 数据源覆盖的航线定义。"""
        return _SCFI_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 SCFI 运价数据。

        采集策略：
        1. 先尝试主 URL，失败则尝试备用 URL
        2. 解析 HTML 中的运价表格
        3. 按航线名称关键词匹配 16 条航线
        4. HTML 解析失败时降级为文本解析
        5. price_date 取当前日期

        Returns:
            采集到的运价数据列表
        """
        logger.info("[SCFI] 开始采集运价数据...")

        # 尝试主 URL
        html = await self._http_get(_SCFI_PRIMARY_URL)
        if html is None:
            logger.warning("[SCFI] 主 URL 请求失败，尝试备用 URL...")
            html = await self._http_get(_SCFI_FALLBACK_URL)

        if html is None:
            logger.error("[SCFI] 所有 URL 均请求失败，返回空列表")
            return []

        # 解析 HTML 表格
        try:
            records = self._parse_scfi_html(html)
            logger.info("[SCFI] 采集完成，共 %d 条记录", len(records))
            return records
        except Exception as exc:
            logger.error("[SCFI] HTML 解析失败: %s", exc)
            return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_scfi_html(self, html: str) -> list[dict]:
        """解析 SCFI 网页中的运价表格。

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
            logger.warning("[SCFI] 未找到 HTML 表格数据，尝试文本解析...")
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

            # 从匹配行中提取数值（跳过名称列，找第一个有效数值作为 index_value）
            index_value: float | None = None
            prev_value: float | None = None
            change_pct: float | None = None

            numeric_values: list[float] = []
            for cell in row:
                val = self._safe_float(cell)
                if val is not None:
                    numeric_values.append(val)

            if len(numeric_values) >= 1:
                index_value = numeric_values[0]
            if len(numeric_values) >= 2:
                prev_value = numeric_values[1]
            if len(numeric_values) >= 3:
                change_pct = numeric_values[2]

            if index_value is None:
                continue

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
