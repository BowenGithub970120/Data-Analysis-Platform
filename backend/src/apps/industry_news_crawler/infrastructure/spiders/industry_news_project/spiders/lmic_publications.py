"""
LMIC (Livestock Marketing Information Center) Publications Scrapy Spider

来源：https://lmic.info/resources/publications/
发布方：美国畜牧市场情报中心（LMIC，科罗拉多州立大学 / 农业部合作机构）

爬取策略：
  1. 直接从 /resources/publications/ 页面提取 PDF 报告链接
  2. 不走详情页，在列表页就完成所有提取（报告页本身就是 PDF 下载页）
  3. 标题从 PDF 链接文本或父元素 heading 提取
  4. 日期从 PDF 文件名、列表页日期标签或页面描述中解析
  5. summary 使用页头描述或报告标题
  6. 英文关键词过滤（is_beef_related_en）
  7. TranslatePipeline 负责翻译标题和摘要

特殊注意：
  - LMIC 发布行业深度研究报告（如牛肉市场展望、活牛价格预测等），PDF 为主
  - 报告通常较大（5-30 MB），本爬虫只收集元数据和下载链接，不下载 PDF 正文
  - public-facing 页面只列近 1-2 年报告，历史报告需查 archives
  - 该站对 AI / 爬虫访问有一定限制，建议配合代理使用
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin, urlparse

import scrapy
from bs4 import BeautifulSoup
from scrapy import signals

from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.industry_keywords import (
    is_beef_related_en,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://lmic.info"
LIST_URL = f"{BASE_URL}/resources/publications/"

MAX_ARTICLES = 100

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
_YEAR_ONLY_RE = re.compile(r"\b(19|20)\d{2}\b")
# 文件名中的日期模式：YYYY-MM-DD 或 YYYYMMDD 或 YYMMDD
_FILENAME_DATE_RE = re.compile(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})")
_FILENAME_SHORT_DATE_RE = re.compile(r"(20\d{2})(\d{2})(\d{2})")


class LmicPublicationsSpider(IndustryNewsBaseMixin, scrapy.Spider):
    """LMIC 畜牧市场情报出版物爬虫（PDF 报告）"""

    name = "lmic_publications"
    source = "LMIC美国畜牧市场情报中心"
    category = "研究报告"

    MAX_ARTICLES = MAX_ARTICLES
    accept_lang = "en-US,en;q=0.9"

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 30,
    }

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        crawler.signals.connect(spider.spider_closed, signal=signals.spider_closed)
        return spider

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        self._new_article_count = 0
        self._last_article_date = ""
        self._last_crawl_date = ""
        self._incremental_mode = True
        self._per_spider_limit = self.MAX_ARTICLES
        self._load_crawl_state()

    # ── 入口 ────────────────────────────────────────────────
    def start_requests(self):
        yield scrapy.Request(
            LIST_URL,
            callback=self.parse_list,
            meta={
                "dont_verify_ssl": True,
                "use_curl_cffi": True,
                "impersonate": "chrome124",
            },
            headers=self._get_default_headers(referer=BASE_URL + "/"),
        )

    # ── 列表页解析（PDF 报告直接在列表页产出 Item） ─────────────
    def parse_list(self, response):
        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0

        # 找到所有 PDF 链接
        pdf_links = []
        for a in soup.find_all("a", href=True):
            href = a.get("href", "").strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(response.url, href)
            if not full_url.lower().endswith(".pdf"):
                continue
            pdf_links.append((a, full_url))

        logger.info(f"[{self.name}] 发现 {len(pdf_links)} 个 PDF 链接")

        for a_tag, pdf_url in pdf_links:
            if self._count >= self._get_max_articles():
                break
            if pdf_url in seen:
                continue
            seen.add(pdf_url)

            # 标题：优先 a 标签文本，回退到父元素 heading
            title = a_tag.get_text(strip=True)
            if not title or len(title) < 5:
                parent = a_tag.find_parent(["div", "li", "article", "section"])
                if parent:
                    for h in parent.select("h1, h2, h3, h4, h5"):
                        t = h.get_text(strip=True)
                        if len(t) > 5:
                            title = t
                            break
            if not title or len(title) < 5:
                # 从文件名提取
                filename = urlparse(pdf_url).path.rsplit("/", 1)[-1].replace(".pdf", "")
                title = filename.replace("_", " ").replace("-", " ")
            if not title or len(title) < 3:
                continue

            # 英文关键词过滤
            if not is_beef_related_en(title.lower(), skip_filter=False):
                continue

            # 日期提取：优先 a 标签父元素，回退到文件名
            pub_time = self._extract_date_from_element(a_tag)
            if not pub_time:
                pub_time = self._extract_date_from_url(pdf_url)
            if not pub_time:
                pub_time = datetime.now().strftime("%Y-%m-%d")

            # summary：尝试附近描述
            summary = self._extract_summary(a_tag)
            if not summary:
                summary = f"LMIC 畜牧市场报告: {title}。"
            if len(summary) > 400:
                summary = summary[:400] + "……"

            if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                self._last_article_date = pub_time

            if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                continue

            if not self._is_within_date_range(pub_time):
                continue

            self._count += 1
            found += 1

            item = ArticleItem(
                title=title,
                url=pdf_url,
                source=self.source,
                category=self.category,
                summary=summary,
                publish_time=pub_time,
                product_type="",
                pdf_urls=[pdf_url],
                pdf_count=1,
            )
            self._new_article_count += 1
            yield item

        logger.info(f"[{self.name}] 共产出 {found} 篇报告，累计 {self._count}")

    def spider_closed(self, reason):
        """爬虫结束时保存状态"""
        self._save_crawl_state()

    # ── 工具方法 ──────────────────────────────────────────────
    @staticmethod
    def _extract_date_from_element(a_tag) -> str:
        """从 PDF 链接附近的 DOM 元素提取日期"""
        parent = a_tag.find_parent(["li", "article", "div", "tr"])
        if parent:
            # 尝试 time 元素
            time_el = parent.find("time")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                m = _ISO_DATE_RE.search(raw)
                if m:
                    return m.group(1)
            # 搜索 ISO 格式日期文本
            text = parent.get_text(" ", strip=True)[:1000]
            m = _ISO_DATE_RE.search(text)
            if m:
                return m.group(1)
            # 搜索年份 + 月份名（如 January 2024）
            month_names = r"(january|february|march|april|may|june|july|august|september|october|november|december)"
            m = re.search(rf"{month_names}\s+(\d{{4}})", text, re.I)
            if m:
                month_num = {
                    "january": "01",
                    "february": "02",
                    "march": "03",
                    "april": "04",
                    "may": "05",
                    "june": "06",
                    "july": "07",
                    "august": "08",
                    "september": "09",
                    "october": "10",
                    "november": "11",
                    "december": "12",
                }[m.group(1).lower()]
                return f"{m.group(2)}-{month_num}-01"
        return ""

    @staticmethod
    def _extract_date_from_url(url: str) -> str:
        """从 PDF URL / 文件名提取日期"""
        path = urlparse(url).path
        # YYYY-MM-DD 或 YYYY_MM_DD
        m = _FILENAME_DATE_RE.search(path)
        if m:
            return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        # YYYYMMDD
        m = _FILENAME_SHORT_DATE_RE.search(path)
        if m:
            return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        return ""

    @staticmethod
    def _extract_summary(a_tag) -> str:
        """从 PDF 链接附近提取描述文本"""
        parent = a_tag.find_parent(["li", "article", "div", "tr"])
        if not parent:
            return ""
        # 找 p 或 .description 元素
        desc_el = parent.find(["p"]) or parent.select_one(".description, .summary, .excerpt")
        if desc_el:
            text = desc_el.get_text(strip=True)
            if len(text) > 10:
                return text[:400]
        # 去掉标题后的所有文本
        title = a_tag.get_text(strip=True)
        full_text = parent.get_text(" ", strip=True)
        if title and title in full_text:
            rest = full_text.split(title, 1)[1].strip()
            if len(rest) > 10:
                return rest[:400]
        return ""
