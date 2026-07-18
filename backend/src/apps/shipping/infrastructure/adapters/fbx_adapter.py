"""FBX (Freightos Baltic Index) 数据适配器。

负责 FBX 数据源的 HTTP 请求与 HTML/JSON 解析，
将网络通信和格式转换逻辑从采集器中分离。

数据源：Freightos Baltic Index (FBX)
网址：https://terminal.freightos.com/ 或 https://fbx.freightos.com/
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import date as date_type

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

FBX_PRIMARY_URL = "https://fbx.freightos.com/"
FBX_TERMINAL_URL = "https://terminal.freightos.com/"
FBX_API_URL = "https://fbx.freightos.com/api/v1/rates"

# 航线名称关键词 → route_code 映射
_ROUTE_NAME_PATTERNS: dict[str, str] = {
    "FBX02": "FBX02",
    "US West Coast": "FBX02",
    "美西": "FBX02",
    "USWC": "FBX02",
    "FBX04": "FBX04",
    "US East Coast": "FBX04",
    "美东": "FBX04",
    "USEC": "FBX04",
}

# 默认请求头
_DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


class FbxAdapter:
    """FBX 数据适配器。

    封装 FBX 数据源的 HTTP 请求与响应解析逻辑。
    采集器通过调用 fetch() 获取结构化运价记录。

    Usage:
        adapter = FbxAdapter(max_retries=3, timeout=30.0)
        records = await adapter.fetch()
    """

    def __init__(
        self,
        max_retries: int = 3,
        retry_delay: float = 3.0,
        timeout: float = 30.0,
    ) -> None:
        """初始化适配器。

        Args:
            max_retries: 请求失败最大重试次数
            retry_delay: 每次重试间隔秒数
            timeout: HTTP 请求超时秒数
        """
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._timeout = timeout

    async def fetch(self) -> list[dict]:
        """采集 FBX 运价数据。

        采集策略：
        1. 先尝试公开页面 fbx.freightos.com
        2. 如果失败，尝试 terminal.freightos.com
        3. 如果页面需要登录，尝试 API 接口
        4. 全部失败时记录警告，返回空列表

        Returns:
            采集到的运价数据列表，每条记录包含：
            - route_code: str
            - price_date: str
            - index_value: float
            - prev_value: float | None
            - change_pct: float | None
        """
        logger.info("[FBX Adapter] 开始采集运价数据...")

        # 策略1：公开页面
        records = await self._try_fetch_from_url(FBX_PRIMARY_URL, "公开页面")
        if records:
            return records

        # 策略2：Terminal 页面
        records = await self._try_fetch_from_url(FBX_TERMINAL_URL, "Terminal")
        if records:
            return records

        # 策略3：API 接口
        records = await self._try_api()
        if records:
            return records

        logger.warning("[FBX Adapter] 所有采集方式均未获得有效数据，Freightos 可能需要登录或 API Key。返回空列表。")
        return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 私有采集方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _try_fetch_from_url(self, url: str, label: str) -> list[dict]:
        """尝试从指定 URL 采集数据。

        Args:
            url: 目标 URL
            label: 日志标签

        Returns:
            采集到的记录列表
        """
        html = await self._http_get(url)
        if html is None:
            logger.warning("[FBX Adapter] %s 请求失败 (%s)", label, url)
            return []

        if self._requires_login(html):
            logger.warning("[FBX Adapter] %s 需要登录才能访问 (%s)", label, url)
            return []

        records = self._parse_html(html)
        if records:
            logger.info("[FBX Adapter] %s 解析成功，共 %d 条记录", label, len(records))
        return records

    async def _try_api(self) -> list[dict]:
        """尝试通过 API 接口获取数据。"""
        logger.info("[FBX Adapter] 尝试 API 接口...")
        html = await self._http_get(FBX_API_URL)
        if html is None:
            return []

        try:
            data = json.loads(html)
            return self._parse_json(data)
        except json.JSONDecodeError:
            return self._parse_html(html)

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # HTTP 请求
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _http_get(self, url: str) -> str | None:
        """发送 HTTP GET 请求（带重试）。

        Args:
            url: 目标 URL

        Returns:
            响应文本，所有重试失败时返回 None
        """
        for attempt in range(1, self._max_retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=self._timeout,
                    follow_redirects=True,
                ) as client:
                    response = await client.get(url, headers=_DEFAULT_HEADERS)

                    if response.status_code in (403, 503):
                        logger.warning(
                            "[FBX Adapter] HTTP %d，URL=%s（第 %d/%d 次尝试）",
                            response.status_code,
                            url,
                            attempt,
                            self._max_retries,
                        )
                        if attempt < self._max_retries:
                            await asyncio.sleep(self._retry_delay)
                            continue
                        return None

                    response.raise_for_status()
                    logger.debug(
                        "[FBX Adapter] HTTP GET 成功: %s (status=%d, size=%d)",
                        url,
                        response.status_code,
                        len(response.text),
                    )
                    return response.text

            except httpx.HTTPStatusError as exc:
                logger.warning(
                    "[FBX Adapter] HTTP 错误 %s，URL=%s（第 %d/%d 次尝试）",
                    exc.response.status_code,
                    url,
                    attempt,
                    self._max_retries,
                )
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay)
                else:
                    logger.error("[FBX Adapter] 所有重试均失败: %s", exc)
                    return None

            except (httpx.RequestError, httpx.TimeoutException) as exc:
                logger.warning(
                    "[FBX Adapter] 网络错误: %s（第 %d/%d 次尝试）",
                    exc,
                    attempt,
                    self._max_retries,
                )
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay)
                else:
                    logger.error("[FBX Adapter] 所有重试均失败: %s", exc)
                    return None

        return None

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_html(self, html: str) -> list[dict]:
        """解析 FBX 网页中的运价数据。

        Args:
            html: 网页 HTML 文本

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        soup = BeautifulSoup(html, "lxml")

        # 尝试多种表格选择器
        table_data: list[list[str]] = []
        for selector in [
            "table",
            "table.rate-table, table.freight-table, .rates-container table, .fbx-table",
        ]:
            tables = soup.select(selector)
            for table in tables:
                rows = table.select("tr")
                for row in rows:
                    cells = row.select("th, td")
                    cell_texts = [cell.get_text(strip=True) for cell in cells]
                    if cell_texts:
                        table_data.append(cell_texts)
            if table_data:
                break

        if table_data:
            for row in table_data:
                if len(row) < 2:
                    continue

                route_code = self._match_route(row[0])
                if route_code is None:
                    for cell in row:
                        route_code = self._match_route(cell)
                        if route_code:
                            break

                if route_code is None:
                    continue

                values = []
                for cell in row[1:]:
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

        if not records:
            records = self._parse_text_fallback(html)

        return records

    def _parse_json(self, data: dict | list) -> list[dict]:
        """解析 FBX API 返回的 JSON 数据。

        Args:
            data: JSON 数据（dict 或 list）

        Returns:
            解析出的运价记录列表
        """
        records: list[dict] = []
        today_str = date_type.today().isoformat()

        rates: list[dict] = []
        if isinstance(data, list):
            rates = data
        elif isinstance(data, dict):
            rates = data.get("rates", data.get("data", data.get("results", [])))
            if not rates and "routes" in data:
                rates = data["routes"]

        for item in rates:
            if not isinstance(item, dict):
                continue

            route_name = str(item.get("route", item.get("name", item.get("route_name", ""))))
            route_code = self._match_route(route_name)
            if route_code is None:
                raw_code = str(item.get("route_code", item.get("code", "")))
                route_code = self._match_route(raw_code)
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

    def _parse_text_fallback(self, html: str) -> list[dict]:
        """文本解析降级方案。"""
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
                    break

        return records

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 辅助方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _requires_login(html: str) -> bool:
        """检测页面是否需要登录。

        通过检查页面中是否包含登录相关关键词来判断。

        Args:
            html: HTML 文本

        Returns:
            True 表示需要登录
        """
        login_keywords = [
            "login",
            "sign in",
            "sign-in",
            "signin",
            "log in",
            "log-in",
            "register",
            "subscribe",
            "请登录",
            "登录",
            "注册",
            "auth required",
            "unauthorized",
            "access denied",
        ]
        html_lower = html.lower()
        count = sum(1 for kw in login_keywords if kw in html_lower)
        return count >= 2

    @staticmethod
    def _match_route(text: str) -> str | None:
        """根据文本匹配航线 route_code。"""
        text_upper = text.upper()
        for pattern, route_code in _ROUTE_NAME_PATTERNS.items():
            if pattern.upper() in text_upper:
                return route_code
        return None

    @staticmethod
    def _safe_float(value: str) -> float | None:
        """安全地将字符串转为浮点数。"""
        if not value:
            return None
        try:
            cleaned = value.replace(",", "").replace("%", "").replace(" ", "").strip()
            return float(cleaned)
        except (ValueError, TypeError):
            return None
