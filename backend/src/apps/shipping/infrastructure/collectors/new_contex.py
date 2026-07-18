"""New ConTex 采集器 —— 集装箱租船费率指数。

数据源：Vereinigung Hamburger Schiffsmakler（vhbs.de）
网址：https://www.vhbs.de/

采集 6 条集装箱船型的租船费率（USD/day）。
注意：vhbs.de 页面可能为 JS 渲染，httpx 无法获取动态内容时优雅降级返回空列表。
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

_NEW_CONTEX_URL = "https://www.vhbs.de/"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_NEW_CONTEX_ROUTES: list[dict] = [
    {
        "route_code": "CONTEX_1100",
        "route_name": "New ConTex 1100 TEU",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_1700",
        "route_name": "New ConTex 1700 TEU",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_2500",
        "route_name": "New ConTex 2500 TEU",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_2700",
        "route_name": "New ConTex 2700 TEU",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_3500",
        "route_name": "New ConTex 3500 TEU",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "USD/day",
    },
    {
        "route_code": "CONTEX_4250",
        "route_name": "New ConTex 4250 TEU",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "USD/day",
    },
]

# 船型 TEU → route_code 映射（用于 HTML 匹配）
_VESSEL_TEU_MAP: dict[int, str] = {
    1100: "CONTEX_1100",
    1700: "CONTEX_1700",
    2500: "CONTEX_2500",
    2700: "CONTEX_2700",
    3500: "CONTEX_3500",
    4250: "CONTEX_4250",
}

# 船型关键词 → route_code 映射（用于文本降级匹配）
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "1100 TEU": "CONTEX_1100",
    "1100TEU": "CONTEX_1100",
    "1700 TEU": "CONTEX_1700",
    "1700TEU": "CONTEX_1700",
    "2500 TEU": "CONTEX_2500",
    "2500TEU": "CONTEX_2500",
    "2700 TEU": "CONTEX_2700",
    "2700TEU": "CONTEX_2700",
    "3500 TEU": "CONTEX_3500",
    "3500TEU": "CONTEX_3500",
    "4250 TEU": "CONTEX_4250",
    "4250TEU": "CONTEX_4250",
}


class NewContexCollector(BaseCollector):
    """New ConTex 集装箱租船费率采集器。

    从 VHBS (Vereinigung Hamburger Schiffsmakler) 网站采集集装箱船型的
    租船费率数据，覆盖 1100 ~ 4250 TEU 六个船型。

    注意：vhbs.de 页面可能依赖 JavaScript 渲染，
    如果 httpx 拿不到有效数据，会记录警告并返回空列表。
    """

    source: DataSource = DataSource.NEW_CONTEX

    def get_routes(self) -> list[dict]:
        """返回 New ConTex 数据源覆盖的航线定义。"""
        return _NEW_CONTEX_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 New ConTex 租船费率数据。

        采集策略：
        1. HTTP GET 请求 vhbs.de 主页
        2. 检测是否为 JS 渲染的空壳页面
        3. 解析 HTML 中的运价表格
        4. 表格解析失败时降级为文本解析

        Returns:
            采集到的运价数据列表
        """
        logger.info("[NEW_CONTEX] 开始采集租船费率数据...")

        html = await self._http_get(_NEW_CONTEX_URL)
        if html is None:
            logger.error("[NEW_CONTEX] HTTP 请求失败，返回空列表")
            return []

        try:
            records = self._parse_html(html)
            if records:
                logger.info("[NEW_CONTEX] 采集完成，共 %d 条记录", len(records))
                return records

            logger.warning("[NEW_CONTEX] HTML 解析未获得有效数据，尝试文本降级...")
            records = self._parse_text_fallback(html)
            logger.info("[NEW_CONTEX] 文本降级完成，共 %d 条记录", len(records))
            return records
        except Exception as exc:
            logger.error("[NEW_CONTEX] 解析失败: %s", exc)
            return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_html(self, html: str) -> list[dict]:
        """解析 New ConTex 网页中的运价数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []

        # 检查是否为 JS 渲染的空壳页面
        if self._is_js_shell(html):
            logger.warning("[NEW_CONTEX] 检测到 JS 渲染页面（缺少实质内容）")
            return records

        today_str = date_type.today().isoformat()

        # 尝试解析表格
        table_data = self._parse_html_table(html, css_selector="table")
        if not table_data:
            table_data = self._parse_html_table(
                html,
                css_selector=".data-table, .rate-table, .index-table, .new-contex-table",
            )

        if table_data:
            for row in table_data:
                if len(row) < 2:
                    continue

                route_code = self._match_route_by_teu(row[0])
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

        for line in lines:
            for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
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
                    break

        return records

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 辅助方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _is_js_shell(html: str) -> bool:
        """检测页面是否为 JS 渲染的空壳。

        判断依据：
        - body 内文本内容极少（< 50 字符）
        - body 元素可能不存在

        Args:
            html: HTML 文本

        Returns:
            True 表示可能是 JS 渲染空壳
        """
        soup = BeautifulSoup(html, "lxml")
        body = soup.find("body")
        if body is None:
            return True

        text = body.get_text(strip=True)
        return len(text) < 50

    @staticmethod
    def _match_route_by_teu(text: str) -> str | None:
        """根据文本中的 TEU 数值匹配 route_code。

        Args:
            text: 待匹配的文本

        Returns:
            匹配到的 route_code，未匹配时返回 None
        """
        for teu, route_code in _VESSEL_TEU_MAP.items():
            if str(teu) in text:
                return route_code
        return None
