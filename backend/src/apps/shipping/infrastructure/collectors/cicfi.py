"""CICFI 采集器 —— 中国进口集装箱运价指数。

数据源：上海航运交易所（SSE）CICFI
网址：https://en.sse.net.cn/indices/cicfinew2.jsp
备用网址：https://www.sse.net.cn/index/singleIndex?indexType=cicfi

采集 4 条核心进口航线：南美、澳新、美西、美东 → 中国。
"""

from __future__ import annotations

import logging
from datetime import date as date_type

from backend.src.apps.shipping.domain.value_objects import DataSource
from backend.src.apps.shipping.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_CICFI_PRIMARY_URL = "https://en.sse.net.cn/indices/cicfinew2.jsp"
_CICFI_FALLBACK_URL = "https://www.sse.net.cn/index/singleIndex?indexType=cicfi"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_CICFI_ROUTES: list[dict] = [
    {
        "route_code": "CICFI_SAM",
        "route_name": "南美航线（进口）",
        "origin_region": "South_America_East",
        "origin_countries": ["Brazil", "Argentina", "Uruguay"],
        "destination": "China",
        "unit": "index_points",
    },
    {
        "route_code": "CICFI_AUS",
        "route_name": "澳新航线（进口）",
        "origin_region": "Oceania",
        "origin_countries": ["Australia", "New_Zealand"],
        "destination": "China",
        "unit": "index_points",
    },
    {
        "route_code": "CICFI_USW",
        "route_name": "美西航线（进口）",
        "origin_region": "North_America_West",
        "origin_countries": ["United_States"],
        "destination": "China",
        "unit": "index_points",
    },
    {
        "route_code": "CICFI_USE",
        "route_name": "美东航线（进口）",
        "origin_region": "North_America_East",
        "origin_countries": ["United_States", "Canada"],
        "destination": "China",
        "unit": "index_points",
    },
]

# 航线名称关键词 → route_code 映射（用于 HTML 表格行匹配）
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "南美": "CICFI_SAM",
    "澳新": "CICFI_AUS",
    "美西": "CICFI_USW",
    "美东": "CICFI_USE",
}


class CicfiCollector(BaseCollector):
    """CICFI（中国进口集装箱运价指数）采集器。

    从上海航运交易所网站采集进口集装箱运价指数数据，
    覆盖南美、澳新、美西、美东四条核心航线。
    """

    source: DataSource = DataSource.CICFI

    def get_routes(self) -> list[dict]:
        """返回 CICFI 数据源覆盖的航线定义。"""
        return _CICFI_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 CICFI 运价数据。

        采集策略：
        1. 先尝试主 URL，失败则尝试备用 URL
        2. 解析 HTML 中的运价表格
        3. 按航线名称关键词匹配 4 条核心航线
        4. price_date 取当前日期

        Returns:
            采集到的运价数据列表
        """
        logger.info("[CICFI] 开始采集运价数据...")

        # 尝试主 URL
        html = await self._http_get(_CICFI_PRIMARY_URL)
        if html is None:
            logger.warning("[CICFI] 主 URL 请求失败，尝试备用 URL...")
            html = await self._http_get(_CICFI_FALLBACK_URL)

        if html is None:
            logger.error("[CICFI] 所有 URL 均请求失败，返回空列表")
            return []

        # 解析 HTML 表格
        try:
            records = self._parse_cicfi_html(html)
            logger.info("[CICFI] 采集完成，共 %d 条记录", len(records))
            return records
        except Exception as exc:
            logger.error("[CICFI] HTML 解析失败: %s", exc)
            return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_cicfi_html(self, html: str) -> list[dict]:
        """解析 CICFI 网页中的运价表格。

        网页结构推测：包含一个 HTML 表格，每行代表一条航线，
        列顺序大致为：航线名称 | 最新指数 | 上期指数 | 环比变化(%)。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []

        # 尝试多种常见表格选择器
        table_data = self._parse_html_table(html, css_selector="table")
        if not table_data:
            # 尝试更宽泛的选择器
            table_data = self._parse_html_table(html, css_selector="table.table, table.data-table, .index-table table")

        if not table_data:
            logger.warning("[CICFI] 未找到 HTML 表格数据，尝试文本解析...")
            return self._parse_cicfi_text_fallback(html)

        today_str = date_type.today().isoformat()

        # 遍历表格行，匹配已知航线
        for row in table_data:
            if len(row) < 2:
                continue

            # 尝试匹配航线名称
            route_code = self._match_route_by_name(row[0])
            if route_code is None:
                continue

            # 解析数值列（假设列顺序：名称, 最新指数, 上期指数, 环比）
            index_value = self._safe_float(row[1]) if len(row) > 1 else None
            prev_value = self._safe_float(row[2]) if len(row) > 2 else None
            change_pct = self._safe_float(row[3]) if len(row) > 3 else None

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

    def _parse_cicfi_text_fallback(self, html: str) -> list[dict]:
        """文本解析降级方案 —— 当表格解析失败时，尝试从页面文本中提取数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        # 提取所有可见文本行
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
                    numbers = []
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

    def _match_route_by_name(self, name: str) -> str | None:
        """根据航线名称文本匹配 route_code。

        Args:
            name: 表格中的航线名称

        Returns:
            匹配到的 route_code，未匹配时返回 None
        """
        for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
            if pattern in name:
                return route_code
        return None
