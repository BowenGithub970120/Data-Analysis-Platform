"""Compass Maritime 采集器 —— 干散货+油轮运价周报。

数据源：compassmar.com
数据以 PDF 周报形式发布，需要下载并解析 PDF 中的表格数据。
覆盖 BDI/BCI/BPI/BSI/BHSI（干散货）和 BDTI/BCTI（油轮）七项指数。
"""

from __future__ import annotations

import io
import logging
import re
from datetime import date as date_type

from backend.src.apps.shipping.domain.value_objects import DataSource
from backend.src.apps.shipping.infrastructure.collectors.base import BaseCollector

logger = logging.getLogger(__name__)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 数据源配置
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_COMPASS_PRIMARY_URL = "https://compassmar.com/"

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 航线/指数定义
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_COMPASS_ROUTES: list[dict] = [
    {
        "route_code": "COMPASS_BDI",
        "route_name": "Baltic Dry Index（波罗的海干散货指数）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BCI",
        "route_name": "Baltic Capesize Index（波罗的海好望角型船指数）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BPI",
        "route_name": "Baltic Panamax Index（波罗的海巴拿马型船指数）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BSI",
        "route_name": "Baltic Supramax Index（波罗的海超灵便型船指数）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BHSI",
        "route_name": "Baltic Handysize Index（波罗的海小灵便型船指数）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BDTI",
        "route_name": "Baltic Dirty Tanker Index（波罗的海原油油轮指数）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
    {
        "route_code": "COMPASS_BCTI",
        "route_name": "Baltic Clean Tanker Index（波罗的海成品油油轮指数）",
        "origin_region": "Global",
        "origin_countries": [],
        "destination": "Global",
        "unit": "index_points",
    },
]

# 指数名称关键词 → route_code 映射（按优先级排列）
_INDEX_NAME_PATTERNS: list[tuple[str, str]] = [
    # 干散货指数
    ("BDI", "COMPASS_BDI"),
    ("Baltic Dry", "COMPASS_BDI"),
    ("BCI", "COMPASS_BCI"),
    ("Capesize", "COMPASS_BCI"),
    ("BPI", "COMPASS_BPI"),
    ("Panamax", "COMPASS_BPI"),
    ("BSI", "COMPASS_BSI"),
    ("Supramax", "COMPASS_BSI"),
    ("BHSI", "COMPASS_BHSI"),
    ("Handysize", "COMPASS_BHSI"),
    # 油轮指数（放在后面避免 BDTI 被 BDI 误匹配）
    ("BDTI", "COMPASS_BDTI"),
    ("Dirty Tanker", "COMPASS_BDTI"),
    ("BCTI", "COMPASS_BCTI"),
    ("Clean Tanker", "COMPASS_BCTI"),
]


class CompassMaritimeCollector(BaseCollector):
    """Compass Maritime 采集器。

    从 compassmar.com 下载 PDF 周报，解析其中的干散货和油轮运价指数。
    使用 pdfplumber 提取表格数据，失败时降级为文本提取。
    """

    source: DataSource = DataSource.COMPASS_MARITIME

    def get_routes(self) -> list[dict]:
        """返回 Compass Maritime 数据源覆盖的指数定义。"""
        return _COMPASS_ROUTES

    async def fetch(self) -> list[dict]:
        """采集 Compass Maritime 运价指数数据。

        采集策略：
        1. HTTP GET 主页面
        2. 从页面中提取 PDF 文件 URL
        3. 下载 PDF 二进制数据
        4. 使用 pdfplumber 提取表格（优先）
        5. 表格提取失败时降级为文本提取
        6. 按指数名称关键词匹配

        Returns:
            采集到的运价指数数据列表
        """
        logger.info("[COMPASS_MARITIME] 开始采集运价数据...")

        try:
            # 步骤1：获取主页面
            html = await self._http_get(_COMPASS_PRIMARY_URL)
            if html is None:
                logger.error("[COMPASS_MARITIME] 主页面请求失败，返回空列表")
                return []

            # 步骤2：查找 PDF URL
            pdf_url = self._find_pdf_url(html)
            if pdf_url is None:
                logger.error("[COMPASS_MARITIME] 未在页面中找到 PDF 链接，返回空列表")
                return []

            logger.info("[COMPASS_MARITIME] 找到 PDF 链接: %s", pdf_url)

            # 步骤3：下载 PDF
            pdf_bytes = await self._download_pdf(pdf_url)
            if pdf_bytes is None:
                logger.error("[COMPASS_MARITIME] PDF 下载失败，返回空列表")
                return []

            logger.info("[COMPASS_MARITIME] PDF 下载成功，大小: %d bytes", len(pdf_bytes))

            # 步骤4：解析 PDF
            records = self._parse_pdf_table(pdf_bytes)
            if records:
                logger.info(
                    "[COMPASS_MARITIME] PDF 表格解析成功，共 %d 条记录",
                    len(records),
                )
                return records

            # 步骤5：降级为文本提取
            logger.warning("[COMPASS_MARITIME] 表格解析无结果，尝试文本降级...")
            records = self._parse_pdf_text(pdf_bytes)
            if records:
                logger.info(
                    "[COMPASS_MARITIME] PDF 文本降级成功，共 %d 条记录",
                    len(records),
                )
                return records

            logger.warning("[COMPASS_MARITIME] 所有解析策略均未匹配到数据，返回空列表")
            return []

        except Exception as exc:
            logger.error("[COMPASS_MARITIME] 采集过程异常: %s", exc, exc_info=True)
            return []

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # PDF 发现与下载
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _find_pdf_url(html: str) -> str | None:
        """从页面 HTML 中提取 PDF 文件 URL。

        搜索策略：
        1. 查找 href 属性中以 .pdf 结尾的链接
        2. 查找包含 "weekly"、"report"、"pdf" 等关键词的链接
        3. 处理相对路径 → 绝对路径

        Args:
            html: 网页 HTML 文本

        Returns:
            PDF 文件的完整 URL，未找到时返回 None
        """
        from urllib.parse import urljoin

        from bs4 import BeautifulSoup

        soup = BeautifulSoup(html, "lxml")
        base_url = _COMPASS_PRIMARY_URL

        # 收集所有候选链接
        candidates: list[tuple[str, int]] = []  # (url, priority)

        for link in soup.find_all("a", href=True):
            href = link["href"].strip()
            if not href:
                continue

            full_url = urljoin(base_url, href)
            link_text = link.get_text(strip=True).lower()
            href_lower = href.lower()

            # 优先级评分
            priority = 0
            if href_lower.endswith(".pdf"):
                priority += 100
            if any(kw in href_lower for kw in ("weekly", "report", "market")):
                priority += 50
            if any(kw in link_text for kw in ("weekly", "report", "download", "pdf")):
                priority += 30
            if "compassmar" in href_lower or "compass" in href_lower:
                priority += 20

            if priority > 0:
                candidates.append((full_url, priority))

        # 按优先级降序排列
        candidates.sort(key=lambda x: x[1], reverse=True)

        if candidates:
            logger.debug(
                "[COMPASS_MARITIME] 找到 %d 个 PDF 候选链接，优先选择: %s (priority=%d)",
                len(candidates),
                candidates[0][0],
                candidates[0][1],
            )
            return candidates[0][0]

        # 尝试用正则表达式搜索 PDF URL
        pdf_pattern = re.compile(
            r'https?://[^\s"\'<>]+\.pdf',
            re.IGNORECASE,
        )
        match = pdf_pattern.search(html)
        if match:
            return match.group(0)

        return None

    async def _download_pdf(self, pdf_url: str) -> bytes | None:
        """下载 PDF 文件二进制数据。

        Args:
            pdf_url: PDF 文件的 URL

        Returns:
            PDF 文件的二进制数据，下载失败时返回 None
        """
        import httpx

        merged_headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            "Accept": "application/pdf,*/*",
        }

        for attempt in range(1, self._max_retries + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=self._timeout,
                    follow_redirects=True,
                ) as client:
                    response = await client.get(pdf_url, headers=merged_headers)
                    response.raise_for_status()

                    # 验证返回的是 PDF 内容
                    content_type = response.headers.get("content-type", "").lower()
                    content = response.content

                    if len(content) == 0:
                        logger.warning(
                            "[COMPASS_MARITIME] PDF 下载返回空内容 （第 %d/%d 次尝试）",
                            attempt,
                            self._max_retries,
                        )
                        if attempt < self._max_retries:
                            import asyncio

                            await asyncio.sleep(self._retry_delay)
                            continue
                        return None

                    # 检查是否为 PDF（通过魔数 %PDF-）
                    if content[:5] == b"%PDF-" or "pdf" in content_type:
                        logger.debug(
                            "[COMPASS_MARITIME] PDF 下载成功: %s (size=%d)",
                            pdf_url,
                            len(content),
                        )
                        return content

                    # 即使 content-type 不对，也检查魔数
                    if content[:5] == b"%PDF-":
                        return content

                    logger.warning(
                        "[COMPASS_MARITIME] 返回内容不是 PDF (content-type=%s, 前5字节=%s)",
                        content_type,
                        content[:5],
                    )
                    return None

            except (httpx.RequestError, httpx.HTTPStatusError, httpx.TimeoutException) as exc:
                logger.warning(
                    "[COMPASS_MARITIME] PDF 下载失败: %s（第 %d/%d 次尝试）",
                    exc,
                    attempt,
                    self._max_retries,
                )
                if attempt < self._max_retries:
                    import asyncio

                    await asyncio.sleep(self._retry_delay)
                else:
                    logger.error("[COMPASS_MARITIME] PDF 下载所有重试均失败: %s", exc)
                    return None

        return None

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # PDF 解析方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    def _parse_pdf_table(self, pdf_bytes: bytes) -> list[dict]:
        """使用 pdfplumber 提取 PDF 中的表格数据。

        Args:
            pdf_bytes: PDF 文件二进制数据

        Returns:
            解析出的运价指数记录列表
        """
        try:
            import pdfplumber
        except ImportError:
            logger.error("[COMPASS_MARITIME] pdfplumber 未安装，无法解析 PDF 表格")
            return []

        records: list[dict] = []
        today_str = date_type.today().isoformat()

        try:
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    tables = page.extract_tables()
                    if not tables:
                        continue

                    for table in tables:
                        if not table:
                            continue
                        for row in table:
                            if not row:
                                continue

                            # 将行中所有单元格转为字符串
                            row_texts = [str(cell).strip() if cell is not None else "" for cell in row]

                            # 合并整行文本用于关键词匹配
                            row_combined = " ".join(row_texts)
                            route_code = self._match_index_name(row_combined)
                            if route_code is None:
                                # 也尝试逐个单元格匹配
                                for cell_text in row_texts:
                                    route_code = self._match_index_name(cell_text)
                                    if route_code:
                                        break

                            if route_code is None:
                                continue

                            # 在行中提取数值
                            values = []
                            for cell_text in row_texts:
                                val = self._safe_float(cell_text)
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

            logger.debug(
                "[COMPASS_MARITIME] PDF 表格解析完成，共 %d 条记录",
                len(records),
            )
        except Exception as exc:
            logger.warning("[COMPASS_MARITIME] pdfplumber 表格提取异常: %s", exc)
            # 不在此处返回 []，让调用者尝试降级方案

        return records

    def _parse_pdf_text(self, pdf_bytes: bytes) -> list[dict]:
        """PDF 文本提取降级方案 —— 当表格提取失败时使用。

        使用 pdfplumber 的 extract_text() 逐页提取文本，
        然后按行搜索指数关键词和数值。

        Args:
            pdf_bytes: PDF 文件二进制数据

        Returns:
            解析出的运价指数记录列表
        """
        try:
            import pdfplumber
        except ImportError:
            logger.error("[COMPASS_MARITIME] pdfplumber 未安装，无法解析 PDF 文本")
            return []

        records: list[dict] = []
        today_str = date_type.today().isoformat()
        matched_routes: set[str] = set()

        try:
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    text = page.extract_text()
                    if not text:
                        continue

                    lines = [line.strip() for line in text.splitlines() if line.strip()]

                    for line in lines:
                        for pattern, route_code in _INDEX_NAME_PATTERNS:
                            if route_code in matched_routes:
                                continue

                            if self._match_index_name(line) == route_code:
                                # 从文本行中提取数值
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
                                            "prev_value": (numbers[1] if len(numbers) > 1 else None),
                                            "change_pct": (numbers[2] if len(numbers) > 2 else None),
                                        }
                                    )
                                    matched_routes.add(route_code)
                                break

            logger.debug(
                "[COMPASS_MARITIME] PDF 文本降级解析完成，共 %d 条记录",
                len(records),
            )
        except Exception as exc:
            logger.error("[COMPASS_MARITIME] PDF 文本提取异常: %s", exc)

        return records

    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 辅助方法
    # ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

    @staticmethod
    def _match_index_name(text: str) -> str | None:
        """根据文本匹配指数名称，返回对应的 route_code。

        匹配规则（按优先级）：
        - "BDTI" / "Dirty Tanker" → COMPASS_BDTI
        - "BCTI" / "Clean Tanker" → COMPASS_BCTI
        - "BDI" / "Baltic Dry" → COMPASS_BDI
        - "BCI" / "Capesize" → COMPASS_BCI
        - "BPI" / "Panamax" → COMPASS_BPI
        - "BSI" / "Supramax" → COMPASS_BSI
        - "BHSI" / "Handysize" → COMPASS_BHSI

        注意：BDTI/BCTI 必须优先于 BDI/BCI 匹配，
        因为 "BDTI" 包含 "BDI" 子串，"BCTI" 包含 "BCI" 子串。

        Args:
            text: 待匹配的文本

        Returns:
            匹配到的 route_code，未匹配时返回 None
        """
        text_upper = text.upper()

        # 优先匹配 BDTI/BCTI（避免被 BDI/BCI 误匹配）
        if "BDTI" in text_upper or "DIRTY TANKER" in text_upper:
            return "COMPASS_BDTI"
        if "BCTI" in text_upper or "CLEAN TANKER" in text_upper:
            return "COMPASS_BCTI"

        # BHSI 优先于 BSI（避免 "BHSI" 被 "BSI" 误匹配）
        if "BHSI" in text_upper or "HANDYSIZE" in text_upper:
            return "COMPASS_BHSI"

        # BSI 匹配（在 BHSI 之后）
        if "BSI" in text_upper or "SUPRAMAX" in text_upper:
            # 排除 BHSI 误匹配
            if "BH" not in text_upper:
                return "COMPASS_BSI"

        # BDI 匹配（在 BDTI 之后）
        if "BDI" in text_upper or "BALTIC DRY" in text_upper:
            # 排除 BDTI 误匹配
            if "BDTI" not in text_upper:
                return "COMPASS_BDI"

        # BCI 匹配（在 BCTI 之后）
        if "BCI" in text_upper or "CAPESIZE" in text_upper:
            if "BCTI" not in text_upper:
                return "COMPASS_BCI"

        # BPI 匹配
        if "BPI" in text_upper or "PANAMAX" in text_upper:
            return "COMPASS_BPI"

        return None
