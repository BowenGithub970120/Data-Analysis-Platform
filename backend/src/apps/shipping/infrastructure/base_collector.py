"""采集器抽象基类。

定义所有数据源采集器的统一接口和通用工具方法。
子类只需实现 fetch() 和 get_routes() 两个抽象方法。
"""

from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod

import httpx
from bs4 import BeautifulSoup

from backend.src.apps.shipping.domain.repositories import ShippingRepository
from backend.src.apps.shipping.domain.value_objects import DataSource

logger = logging.getLogger(__name__)

# 默认请求头，模拟浏览器行为避免反爬
_DEFAULT_HEADERS: dict[str, str] = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Connection": "keep-alive",
}


class BaseCollector(ABC):
    """采集器抽象基类。

    封装了 HTTP 请求、HTML 解析等通用能力，子类只需关注具体网页的解析逻辑。

    Attributes:
        source: 数据来源枚举值
        _repository: 仓储实例（用于航线查找等操作）
        _max_retries: 最大重试次数
        _retry_delay: 重试间隔（秒）
        _timeout: HTTP 请求超时时间（秒）
    """

    source: DataSource

    def __init__(
        self,
        repository: ShippingRepository,
        max_retries: int = 3,
        retry_delay: float = 3.0,
        timeout: float = 30.0,
    ) -> None:
        """初始化采集器。

        Args:
            repository: 仓储实例
            max_retries: 请求失败最大重试次数
            retry_delay: 每次重试间隔秒数
            timeout: HTTP 请求超时秒数
        """
        self._repository = repository
        self._max_retries = max_retries
        self._retry_delay = retry_delay
        self._timeout = timeout

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 抽象方法（子类必须实现）
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @abstractmethod
    async def fetch(self) -> list[dict]:
        """采集数据，返回原始数据列表。

        每条数据为 dict，包含以下字段：
            - route_code: str   — 航线编码（用于匹配数据库中的航线）
            - price_date: str   — 价格日期（YYYY-MM-DD 格式）
            - index_value: float — 运价指数值
            - prev_value: float | None  — 前一期指数值（可选）
            - change_pct: float | None  — 环比变化百分比（可选）

        Returns:
            采集到的原始数据列表，采集失败时返回空列表
        """
        ...

    @abstractmethod
    def get_routes(self) -> list[dict]:
        """返回该数据源覆盖的航线定义。

        每条航线 dict 包含：
            - route_code: str      — 航线编码
            - route_name: str      — 航线名称
            - origin_region: str   — 起运地区
            - origin_countries: list[str] — 起运国家列表
            - destination: str     — 目的港/目的地
            - unit: str            — 运价单位

        Returns:
            航线定义列表
        """
        ...

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 通用工具方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    async def _http_get(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        follow_redirects: bool = True,
    ) -> str | None:
        """发送 HTTP GET 请求（带重试），返回响应文本。

        Args:
            url: 目标 URL
            headers: 自定义请求头（与默认头合并）
            follow_redirects: 是否跟随重定向

        Returns:
            响应文本，所有重试失败时返回 None
        """
        merged_headers = {**_DEFAULT_HEADERS, **(headers or {})}

        for attempt in range(1, self._max_retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=self._timeout,
                    follow_redirects=follow_redirects,
                ) as client:
                    response = await client.get(url, headers=merged_headers)

                    # 403/503 等不可恢复错误
                    if response.status_code in (403, 503):
                        logger.warning(
                            "[%s] HTTP %d 状态码，URL=%s（第 %d/%d 次尝试）",
                            self.source.value,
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
                        "[%s] HTTP GET 成功: %s (status=%d, size=%d)",
                        self.source.value,
                        url,
                        response.status_code,
                        len(response.text),
                    )
                    return response.text

            except httpx.HTTPStatusError as exc:
                logger.warning(
                    "[%s] HTTP 错误 %s，URL=%s（第 %d/%d 次尝试）",
                    self.source.value,
                    exc.response.status_code,
                    url,
                    attempt,
                    self._max_retries,
                )
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay)
                else:
                    logger.error("[%s] 所有重试均失败: %s", self.source.value, exc)
                    return None

            except (httpx.RequestError, httpx.TimeoutException) as exc:
                logger.warning(
                    "[%s] 网络错误: %s（第 %d/%d 次尝试）",
                    self.source.value,
                    exc,
                    attempt,
                    self._max_retries,
                )
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_delay)
                else:
                    logger.error("[%s] 所有重试均失败: %s", self.source.value, exc)
                    return None

        return None

    @staticmethod
    def _parse_html_table(
        html: str,
        css_selector: str = "table",
    ) -> list[list[str]]:
        """使用 BeautifulSoup4 解析 HTML 中的表格数据。

        Args:
            html: HTML 文本
            css_selector: CSS 选择器，用于定位表格元素

        Returns:
            二维列表，外层为行，内层为单元格文本（已 strip 空白）
        """
        soup = BeautifulSoup(html, "lxml")
        tables = soup.select(css_selector)

        result: list[list[str]] = []
        for table in tables:
            rows = table.select("tr")
            for row in rows:
                # 获取 th 和 td 单元格
                cells = row.select("th, td")
                cell_texts = [cell.get_text(strip=True) for cell in cells]
                if cell_texts:  # 跳过全空行
                    result.append(cell_texts)

        return result

    @staticmethod
    def _parse_html_text(html: str, css_selector: str) -> list[str]:
        """使用 BeautifulSoup4 提取匹配选择器的元素文本。

        Args:
            html: HTML 文本
            css_selector: CSS 选择器

        Returns:
            匹配元素的文本列表
        """
        soup = BeautifulSoup(html, "lxml")
        elements = soup.select(css_selector)
        return [el.get_text(strip=True) for el in elements]

    @staticmethod
    def _safe_float(value: str) -> float | None:
        """安全地将字符串转为浮点数。

        Args:
            value: 待转换的字符串

        Returns:
            浮点数值，转换失败时返回 None
        """
        if not value:
            return None
        try:
            # 移除常见干扰字符（逗号、百分号、空格）
            cleaned = value.replace(",", "").replace("%", "").replace(" ", "").strip()
            return float(cleaned)
        except (ValueError, TypeError):
            return None
