"""Signal Ocean 采集器 —— 干散货铁矿石运费。

数据源：The Signal Group（thesignalgroup.com）
采集 C3（巴西图巴朗→青岛）和 C5（西澳→青岛）两条铁矿石运费航线。
数据可能嵌入在 HTML 表格或 <script> 标签的 JS 变量中。
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date as date_type

from backend.src.apps.shipping.domain.value_objects import DataSource
from backend.src.apps.shipping.infrastructure.collectors.base import BaseCollector

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_SIGNAL_PRIMARY_URL = "https://www.thesignalgroup.com/"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_SIGNAL_ROUTES: list[dict] = [
    {
        "route_code": "SIGNAL_C3",
        "route_name": "C3 巴西图巴朗→青岛（铁矿石）",
        "origin_region": "South_America_East",
        "origin_countries": ["Brazil"],
        "destination": "China (Qingdao)",
        "unit": "USD/ton",
    },
    {
        "route_code": "SIGNAL_C5",
        "route_name": "C5 西澳→青岛（铁矿石）",
        "origin_region": "Oceania",
        "origin_countries": ["Australia"],
        "destination": "China (Qingdao)",
        "unit": "USD/ton",
    },
]

# 航线名称关键词 → route_code 映射
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "C3": "SIGNAL_C3",
    "Tubarao": "SIGNAL_C3",
    "图巴朗": "SIGNAL_C3",
    "Brazil": "SIGNAL_C3",
    "C5": "SIGNAL_C5",
    "Western Australia": "SIGNAL_C5",
    "西澳": "SIGNAL_C5",
    "Australia": "SIGNAL_C5",
}


class SignalOceanCollector(BaseCollector):
    """Signal Ocean 采集器。

    从 The Signal Group 网站采集干散货铁矿石运费数据，
    覆盖 C3（巴西图巴朗→青岛）和 C5（西澳→青岛）两条航线。
    数据单位为 USD/ton。
    """

    source: DataSource = DataSource.SIGNAL_OCEAN

    def get_routes(self) -> list[dict]:
        """返回 Signal Ocean 数据源覆盖的航线定义。"""
        return _SIGNAL_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 Signal Ocean 运价数据。

        采集策略：
        1. HTTP GET 主页面
        2. 优先尝试从 <script> 标签提取 JSON 数据
        3. 然后尝试 HTML 表格解析
        4. 降级为文本解析

        Returns:
            采集到的运价数据列表
        """
        logger.info("[SIGNAL_OCEAN] 开始采集运价数据...")

        html = await self._http_get(_SIGNAL_PRIMARY_URL)
        if html is None:
            logger.error("[SIGNAL_OCEAN] 页面请求失败，返回空列表")
            return []

        try:
            # 策略1：JSON 提取
            records = self._try_extract_json(html)
            if records:
                logger.info("[SIGNAL_OCEAN] JSON 提取成功，共 %d 条记录", len(records))
                return records

            # 策略2：HTML 表格解析
            records = self._parse_html(html)
            if records:
                logger.info("[SIGNAL_OCEAN] HTML 表格解析成功，共 %d 条记录", len(records))
                return records

            # 策略3：文本降级
            records = self._parse_text_fallback(html)
            if records:
                logger.info("[SIGNAL_OCEAN] 文本解析降级成功，共 %d 条记录", len(records))
                return records

            logger.warning("[SIGNAL_OCEAN] 所有解析策略均未匹配到数据，返回空列表")
            return []
        except Exception as exc:
            logger.error("[SIGNAL_OCEAN] 数据解析异常: %s", exc)
            return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _try_extract_json(self, html: str) -> list[dict]:
        """尝试从页面中的 <script> 标签提取 JSON 数据。

        Signal Ocean 页面可能将运价数据嵌入在 JS 变量中，
        例如：var rates = [{...}]; 或 window.__INITIAL_STATE__ = {...};

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "lxml")
        scripts = soup.find_all("script")

        for script in scripts:
            script_text = script.string or ""
            if not script_text:
                continue

            # 尝试匹配常见的 JS 数据模式
            json_objects = self._extract_json_from_js(script_text)
            for obj in json_objects:
                if not isinstance(obj, (dict, list)):
                    continue

                extracted = self._parse_json_structure(obj, today_str)
                records.extend(extracted)

        return records

    def _extract_json_from_js(self, script_text: str) -> list:
        """从 JS 脚本文本中提取 JSON 对象/数组。

        支持模式：
        - var xxx = {...};
        - window.xxx = {...};
        - const xxx = [...];
        - 直接嵌入的 JSON 对象

        Args:
            script_text: <script> 标签内的 JS 代码

        Returns:
            提取出的 Python 对象列表
        """
        results: list = []

        # 尝试找到赋值语句中的 JSON 对象
        # 模式：identifier = {...} 或 identifier = [...]
        assignment_pattern = re.compile(
            r"(?:var|let|const|window\.\w+)\s+\w*\s*=\s*(\[[^\]]*\]|\{[^}]*\})",
            re.DOTALL,
        )
        for match in assignment_pattern.finditer(script_text):
            json_str = match.group(1)
            try:
                obj = json.loads(json_str)
                results.append(obj)
            except json.JSONDecodeError:
                continue

        # 尝试提取更大范围的 JSON（跨多行）
        # 查找 { 到 } 或 [ 到 ] 的平衡括号结构
        brace_blocks = self._find_balanced_braces(script_text)
        for block in brace_blocks:
            try:
                obj = json.loads(block)
                if isinstance(obj, (dict, list)):
                    results.append(obj)
            except json.JSONDecodeError:
                continue

        return results

    @staticmethod
    def _find_balanced_braces(text: str, min_length: int = 20) -> list[str]:
        """在文本中查找平衡的 JSON 括号块。

        Args:
            text: 源文本
            min_length: 最小块长度（过滤过短的匹配）

        Returns:
            平衡括号块的字符串列表
        """
        blocks: list[str] = []
        start_chars = {"{": "}", "[": "]"}
        i = 0
        while i < len(text):
            if text[i] in start_chars:
                open_char = text[i]
                close_char = start_chars[open_char]
                depth = 0
                j = i
                while j < len(text):
                    if text[j] == open_char:
                        depth += 1
                    elif text[j] == close_char:
                        depth -= 1
                        if depth == 0:
                            block = text[i : j + 1]
                            if len(block) >= min_length:
                                blocks.append(block)
                            break
                    j += 1
            i += 1
        return blocks

    def _parse_json_structure(self, obj: dict | list, today_str: str) -> list[dict]:
        """递归解析 JSON 结构，查找运价数据。

        Args:
            obj: JSON 数据（dict 或 list）
            today_str: 价格日期字符串

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []

        items: list[dict] = []
        if isinstance(obj, list):
            items = [item for item in obj if isinstance(item, dict)]
        elif isinstance(obj, dict):
            # 尝试常见的数据容器键名
            for key in ("rates", "data", "routes", "results", "items", "freightRates"):
                if key in obj and isinstance(obj[key], list):
                    items = [item for item in obj[key] if isinstance(item, dict)]
                    break
            if not items:
                # 递归搜索嵌套对象
                for value in obj.values():
                    if isinstance(value, (dict, list)):
                        nested = self._parse_json_structure(value, today_str)
                        records.extend(nested)

        for item in items:
            route_name = str(item.get("route", item.get("name", item.get("route_name", ""))))
            route_code = self._match_route_by_name(route_name)
            if route_code is None:
                # 尝试匹配 route_code / code 字段
                raw_code = str(item.get("route_code", item.get("code", "")))
                route_code = self._match_route_by_name(raw_code)
                if route_code is None:
                    continue

            index_value = self._safe_float(str(item.get("rate", item.get("price", item.get("value", "")))))
            if index_value is None:
                continue

            prev_value = self._safe_float(str(item.get("prev_rate", item.get("prev_price", item.get("previous", "")))))
            change_pct = self._safe_float(str(item.get("change_pct", item.get("change", item.get("pct_change", "")))))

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

    def _parse_html(self, html: str) -> list[dict]:
        """使用 HTML 表格解析运价数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        # 尝试多种表格选择器
        table_data = self._parse_html_table(html, css_selector="table")
        if not table_data:
            table_data = self._parse_html_table(
                html,
                css_selector=(
                    "table.rate-table, table.freight-table, "
                    "table.rates, .rates-container table, "
                    ".freight-rates table, .signal-table"
                ),
            )

        for row in table_data:
            if len(row) < 2:
                continue

            # 在行中搜索航线关键词
            route_code = None
            for cell in row:
                route_code = self._match_route_by_name(cell)
                if route_code:
                    break

            if route_code is None:
                continue

            # 在行中提取数值
            values = []
            for cell in row:
                val = self._safe_float(cell)
                if val is not None:
                    values.append(val)

            if not values:
                continue

            records.append(
                {
                    "route_code": route_code,
                    "price_date": today_str,
                    "index_value": values[0],
                    "prev_value": values[1] if len(values) > 1 else None,
                    "change_pct": values[2] if len(values) > 2 else None,
                }
            )

        return records

    def _parse_text_fallback(self, html: str) -> list[dict]:
        """文本解析降级方案 —— 当 JSON 提取和表格解析均失败时使用。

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

        text = soup.get_text(separator="\n")
        lines = [line.strip() for line in text.splitlines() if line.strip()]

        # 已匹配的 route_code 集合，避免重复匹配
        matched_routes: set[str] = set()

        for line in lines:
            for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
                if route_code in matched_routes:
                    continue
                if pattern.lower() in line.lower():
                    # 从文本中提取数值
                    numbers = []
                    for word in line.replace(",", " ").replace("$", "").split():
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
    def _match_route_by_name(name: str) -> str | None:
        """根据航线名称文本匹配 route_code。

        注意：由于 C3 和 C5 的 pattern 中 "Australia" 是 C5 的弱匹配，
        而 "Brazil" 是 C3 的弱匹配。为避免误匹配，需要特殊处理：
        - 优先精确匹配 "C3"/"C5" 模式
        - 再匹配地域关键词
        - "Australia" 可能与 C3（图巴朗/Brazil）冲突，需要排除

        Args:
            name: 航线名称文本

        Returns:
            匹配到的 route_code，未匹配时返回 None
        """
        name_upper = name.upper()

        # 优先精确匹配 C3/C5 代码（最强信号）
        if "C3" in name_upper and "C5" not in name_upper:
            return "SIGNAL_C3"
        if "C5" in name_upper and "C3" not in name_upper:
            return "SIGNAL_C5"

        # 如果同时包含 C3 和 C5，尝试根据上下文判断
        if "C3" in name_upper and "C5" in name_upper:
            # 看哪个更靠近数字/运价值
            c3_pos = name_upper.find("C3")
            c5_pos = name_upper.find("C5")
            if c3_pos < c5_pos:
                return "SIGNAL_C3"
            else:
                return "SIGNAL_C5"

        # 地域关键词匹配（弱信号）
        if "TUBARAO" in name_upper or "图巴朗" in name:
            return "SIGNAL_C3"
        if "BRAZIL" in name_upper and "WESTERN" not in name_upper:
            return "SIGNAL_C3"
        if "WESTERN AUSTRALIA" in name_upper or "西澳" in name:
            return "SIGNAL_C5"
        if "AUSTRALIA" in name_upper and "BRAZIL" not in name_upper:
            return "SIGNAL_C5"

        return None
