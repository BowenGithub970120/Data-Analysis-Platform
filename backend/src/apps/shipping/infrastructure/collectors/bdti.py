"""BDTI 采集器 —— 波罗的海油轮运价指数。

数据源：hibor.com.cn（与 BDI 同站）
网址：https://www.hibor.com.cn/（具体端点待确认，与 BDI 可能同页面或不同页面）

采集 2 条油轮运价指数（index_points）：
BDTI（原油油轮）、BCTI（成品油油轮）。

与 BDI 保持为两个独立采集器以隔离故障。
"""

from __future__ import annotations

import logging
from datetime import date as date_type

from bs4 import BeautifulSoup

from backend.src.apps.shipping.domain.value_objects import DataSource
from backend.src.apps.shipping.infrastructure.base_collector import BaseCollector

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_BDTI_PRIMARY_URL = "https://www.hibor.com.cn/"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_BDTI_ROUTES: list[dict] = [
    {
        "route_code": "BDTI_IDX",
        "route_name": "波罗的海原油油轮指数（BDTI）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "BCTI_IDX",
        "route_name": "波罗的海成品油油轮指数（BCTI）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
]

# 指数名称关键词 → route_code 映射（中英文双语匹配）
_INDEX_NAME_PATTERNS: dict[str, str] = {
    # BDTI 原油油轮
    "BDTI": "BDTI_IDX",
    "原油": "BDTI_IDX",
    "Dirty Tanker": "BDTI_IDX",
    # BCTI 成品油油轮
    "BCTI": "BCTI_IDX",
    "成品油": "BCTI_IDX",
    "Clean Tanker": "BCTI_IDX",
}


class BdtiCollector(BaseCollector):
    """BDTI（波罗的海油轮运价指数）采集器。

    从 hibor.com.cn 采集油轮运价指数数据，
    覆盖 BDTI（原油油轮）和 BCTI（成品油油轮）两条指数。

    与 BDI 保持独立以隔离故障：即使 BDI 采集失败，
    BDTI 仍可独立运行。
    """

    source: DataSource = DataSource.BDTI

    def get_routes(self) -> list[dict]:
        """返回 BDTI 数据源覆盖的指数定义。"""
        return _BDTI_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 BDTI 油轮运价指数数据。

        采集策略：
        1. HTTP GET 请求 hibor.com.cn
        2. 解析 HTML 中的运价表格
        3. 表格解析失败时降级为文本解析

        Returns:
            采集到的运价数据列表
        """
        logger.info("[BDTI] 开始采集油轮运价指数数据...")

        html = await self._http_get(_BDTI_PRIMARY_URL)
        if html is None:
            logger.error("[BDTI] HTTP 请求失败，返回空列表")
            return []

        try:
            records = self._parse_html(html)
            if records:
                logger.info("[BDTI] 采集完成，共 %d 条记录", len(records))
                return records

            logger.warning("[BDTI] HTML 解析未获得有效数据，尝试文本降级...")
            records = self._parse_text_fallback(html)
            logger.info("[BDTI] 文本降级完成，共 %d 条记录", len(records))
            return records
        except Exception as exc:
            logger.error("[BDTI] 解析失败: %s", exc)
            return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_html(self, html: str) -> list[dict]:
        """解析 BDTI 网页中的运价数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        # 尝试解析表格
        table_data = self._parse_html_table(html, css_selector="table")
        if not table_data:
            table_data = self._parse_html_table(
                html,
                css_selector=".data-table, .rate-table, .index-table, .tanker-table",
            )

        if table_data:
            for row in table_data:
                if len(row) < 2:
                    continue

                route_code = self._match_index_name(row[0])
                if route_code is None:
                    continue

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

    def _parse_text_fallback(self, html: str) -> list[dict]:
        """文本解析降级方案 —— 当表格解析失败时，从页面文本中提取数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        soup = BeautifulSoup(html, "lxml")
        for tag in soup(["script", "style", "meta", "link"]):
            tag.decompose()

        text = soup.get_text(separator="\n")
        lines = [line.strip() for line in text.splitlines() if line.strip()]

        # 已匹配的 route_code 集合，避免重复匹配
        matched_routes: set[str] = set()

        for line in lines:
            for pattern, route_code in _INDEX_NAME_PATTERNS.items():
                if route_code in matched_routes:
                    continue
                if pattern.lower() in line.lower():
                    numbers = []
                    for word in line.replace(",", " ").split():
                        val = self._safe_float(word)
                        if val is not None:
                            numbers.append(val)

                    if numbers:
                        records.append(
                            {
                                "route_code": route_code,
                                "price_date": today_str,
                                "index_value": numbers[0],
                                "prev_value": numbers[1] if len(numbers) > 1 else None,
                                "change_pct": numbers[2] if len(numbers) > 2 else None,
                            }
                        )
                        matched_routes.add(route_code)
                    break

        return records

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 辅助方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _match_index_name(text: str) -> str | None:
        """根据文本匹配指数 route_code。

        Args:
            text: 待匹配的文本

        Returns:
            匹配到的 route_code，未匹配时返回 None
        """
        text_lower = text.lower()

        # 先匹配长关键词（优先级更高）
        priority_patterns = [
            ("Dirty Tanker", "BDTI_IDX"),
            ("原油", "BDTI_IDX"),
            ("Clean Tanker", "BCTI_IDX"),
            ("成品油", "BCTI_IDX"),
        ]

        for pattern, route_code in priority_patterns:
            if pattern.lower() in text_lower:
                return route_code

        # 短代码匹配（后置，避免误匹配）
        short_patterns = [
            ("BDTI", "BDTI_IDX"),
            ("BCTI", "BCTI_IDX"),
        ]

        for pattern, route_code in short_patterns:
            if pattern.lower() in text_lower:
                return route_code

        return None
