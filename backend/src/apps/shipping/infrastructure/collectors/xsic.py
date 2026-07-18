"""XSIC 采集器 —— Xeneta Shipping Index by Compass (XSI-C)。

数据源：Xeneta Shipping Index (XSI-C)
网址：https://xsi.xeneta.com/

采集远东→南美东岸和美国西岸→远东两条核心航线。
注意：Xeneta 页面可能为 JS 渲染，httpx 无法获取动态内容时记录警告并返回空列表。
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

_XSIC_URL = "https://xsi.xeneta.com/"
_XSIC_CSV_URL_TEMPLATE = "https://xsi.xeneta.com/api/data/csv"  # 推测的 CSV 接口

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_XSIC_ROUTES: list[dict] = [
    {
        "route_code": "XSIC_FE_ECSA",
        "route_name": "远东→南美东岸（XSI-C）",
        "origin_region": "East_Asia",
        "origin_countries": ["China"],
        "destination": "South_America_East",
        "unit": "usd_per_feu",
    },
    {
        "route_code": "XSIC_USWC_FE",
        "route_name": "美国西岸→远东（XSI-C）",
        "origin_region": "North_America_West",
        "origin_countries": ["United_States"],
        "destination": "East_Asia",
        "unit": "usd_per_feu",
    },
]

# 航线名称关键词 → route_code 映射
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "Far East": "XSIC_FE_ECSA",
    "远东": "XSIC_FE_ECSA",
    "East Coast South America": "XSIC_FE_ECSA",
    "南美东岸": "XSIC_FE_ECSA",
    "US West Coast": "XSIC_USWC_FE",
    "美国西岸": "XSIC_USWC_FE",
    "USWC": "XSIC_USWC_FE",
}


class XsicCollector(BaseCollector):
    """XSI-C（Xeneta Shipping Index by Compass）采集器。

    从 Xeneta 网站采集集装箱运价指数数据，
    核心关注远东→南美东岸航线。

    注意：Xeneta 页面可能依赖 JavaScript 渲染，
    如果 httpx 拿不到有效数据，会记录警告并返回空列表。
    """

    source: DataSource = DataSource.XSIC

    def get_routes(self) -> list[dict]:
        """返回 XSI-C 数据源覆盖的航线定义。"""
        return _XSIC_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 XSI-C 运价数据。

        采集策略：
        1. 先尝试直接请求网页，解析 HTML 表格
        2. 如果网页无有效数据（可能是 JS 渲染），尝试 CSV 接口
        3. 两者都失败时记录警告，返回空列表

        Returns:
            采集到的运价数据列表
        """
        logger.info("[XSIC] 开始采集运价数据...")

        # 策略1：直接请求网页
        html = await self._http_get(_XSIC_URL)
        if html is not None:
            records = self._parse_xsic_html(html)
            if records:
                logger.info("[XSIC] HTML 解析成功，共 %d 条记录", len(records))
                return records
            logger.warning("[XSIC] HTML 解析未获得有效数据，页面可能为 JS 渲染")
        else:
            logger.warning("[XSIC] 网页请求失败")

        # 策略2：尝试 CSV 接口
        records = await self._try_csv_fallback()
        if records:
            logger.info("[XSIC] CSV 接口解析成功，共 %d 条记录", len(records))
            return records

        logger.warning("[XSIC] 所有采集方式均未获得有效数据，Xeneta 页面可能为 JS 渲染或需要登录。返回空列表。")
        return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_xsic_html(self, html: str) -> list[dict]:
        """解析 XSI-C 网页中的运价数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []

        # 检查是否为 JS 渲染的空壳页面
        if self._is_js_shell(html):
            logger.warning("[XSIC] 检测到 JS 渲染页面（缺少实质内容）")
            return records

        today_str = date_type.today().isoformat()

        # 尝试解析表格
        table_data = self._parse_html_table(html, css_selector="table")
        if not table_data:
            table_data = self._parse_html_table(html, css_selector=".data-table, .rate-table, .index-table")

        if table_data:
            for row in table_data:
                if len(row) < 2:
                    continue

                route_code = self._match_route(row)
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

        # 如果没有表格数据，尝试从页面文本中提取
        if not records:
            records = self._parse_text_fallback(html)

        return records

    def _parse_text_fallback(self, html: str) -> list[dict]:
        """文本解析降级方案。"""
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        from bs4 import BeautifulSoup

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

    async def _try_csv_fallback(self) -> list[dict]:
        """尝试从 CSV 接口获取数据。"""
        csv_text = await self._http_get(_XSIC_CSV_URL_TEMPLATE)
        if csv_text is None:
            return []

        return self._parse_csv_data(csv_text)

    def _parse_csv_data(self, csv_text: str) -> list[dict]:
        """解析 CSV 格式的运价数据。

        Args:
            csv_text: CSV 文本

        Returns:
            解析出的运价记录列表
        """
        import csv
        import io

        records: list[dict] = []
        today_str = date_type.today().isoformat()

        try:
            reader = csv.reader(io.StringIO(csv_text))
            rows = list(reader)
            if not rows:
                return records

            # 尝试识别表头行
            header = rows[0]
            name_col = self._find_column(header, ["route", "name", "航线", "名称"])
            value_col = self._find_column(header, ["index", "rate", "price", "指数", "运价"])
            prev_col = self._find_column(header, ["prev", "previous", "上期", "前值"])
            change_col = self._find_column(header, ["change", "pct", "变化", "涨跌"])

            for row in rows[1:]:
                if len(row) <= max(filter(None, [name_col, value_col, prev_col, change_col])):
                    continue

                route_name = row[name_col] if name_col is not None else ""
                route_code = self._match_route(route_name)
                if route_code is None:
                    continue

                index_value = self._safe_float(row[value_col]) if value_col is not None else None
                prev_value = self._safe_float(row[prev_col]) if prev_col is not None else None
                change_pct = self._safe_float(row[change_col]) if change_col is not None else None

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

        except Exception as exc:
            logger.warning("[XSIC] CSV 解析失败: %s", exc)

        return records

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 辅助方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _is_js_shell(html: str) -> bool:
        """检测页面是否为 JS 渲染的空壳。

        判断依据：
        - 页面文本内容极少（< 200 字符，除去标签）
        - 包含大量 <script> 标签但 <body> 内无实质内容

        Args:
            html: HTML 文本

        Returns:
            True 表示可能是 JS 渲染空壳
        """
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "lxml")
        body = soup.find("body")
        if body is None:
            return True

        text = body.get_text(strip=True)
        # 如果 body 内文本少于 50 字符，很可能是 JS 渲染页面
        return len(text) < 50

    @staticmethod
    def _match_route(text: str) -> str | None:
        """根据文本匹配航线 route_code。"""
        text_lower = text.lower()
        for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
            if pattern.lower() in text_lower:
                return route_code
        return None

    @staticmethod
    def _find_column(header: list[str], keywords: list[str]) -> int | None:
        """在 CSV 表头中查找匹配关键词的列索引。

        Args:
            header: 表头行
            keywords: 要匹配的关键词列表

        Returns:
            匹配到的列索引，未匹配时返回 None
        """
        for keyword in keywords:
            for idx, col_name in enumerate(header):
                if keyword.lower() in col_name.lower():
                    return idx
        return None
