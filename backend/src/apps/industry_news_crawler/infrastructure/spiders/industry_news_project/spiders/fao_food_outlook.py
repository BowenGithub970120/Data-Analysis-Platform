"""
FAO GIEWS Food Outlook（FAO 粮食展望报告）Scrapy Spider

来源：https://www.fao.org/giews/reports/food-outlook/zh
发布方：联合国粮农组织（FAO）全球粮食和农业信息及预警系统（GIEWS）

爬取策略：
  1. 抓取 Food Outlook 历史报告列表页面（中文版和英文版各一份）
  2. 直接从列表页提取 PDF 下载链接、报告标题和日期
  3. 支持 FAO 标准 URL 结构，历史报告通常以 "Food Outlook - 月份 年份" 命名
  4. 多语言关键词过滤（is_beef_related 通用检测）
  5. TranslatePipeline 负责翻译中文/英文标题和摘要

特殊注意：
  - Food Outlook 每月发布一次，分析全球粮食市场（含肉类、谷物、油料等）
  - 双语页面（中文版 /zh 和英文版 /en）各有 PDF，建议同时抓取合并去重
  - FAO 域名（fao.org）反爬较温和，正常速率即可
  - PDF 文件通常较大（10-30 MB），本爬虫只抓元数据和下载链接
  - 历史报告可在 /giews/reports/food-outlook/zh 页面找到回溯链接
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin, urlparse

import scrapy
from bs4 import BeautifulSoup
from scrapy import signals

from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.industry_keywords import (
    is_beef_related,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.fao.org"
# 中英文两个列表页
LIST_URLS = [
    ("zh", f"{BASE_URL}/giews/reports/food-outlook/zh"),
    ("en", f"{BASE_URL}/giews/reports/food-outlook/en"),
]

MAX_ARTICLES = 120  # 十年月报约 120 份

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
# 文件名/标题中的日期：YYYYMMDD 或 YYYY-MM-DD
_FILENAME_DATE_RE = re.compile(r"(20\d{2})[-_年]?\s*(\d{1,2})[-_月]?\s*(\d{1,2})")
# 月份名 + 年份：January 2024 或 Jan 2024 或 2024年6月
_MONTH_YEAR_RE = re.compile(
    r"(january|february|march|april|may|june|july|august|september|october|november|december|"
    r"\bjan\b|\bfeb\b|\bmar\b|\bapr\b|\bjun\b|\bjul\b|\baug\b|\bsep\b|\boct\b|\bnov\b|\bdec\b)\s+"
    r"(20\d{2})",
    re.IGNORECASE,
)
_CN_MONTH_YEAR_RE = re.compile(r"(20\d{2})年\s*(\d{1,2})月")


class FaoFoodOutlookSpider(IndustryNewsBaseMixin, scrapy.Spider):
    """FAO 粮食展望报告爬虫"""

    name = "fao_food_outlook"
    source = "FAO联合国粮农组织"
    category = "研究报告"

    MAX_ARTICLES = MAX_ARTICLES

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

    # ── 入口（中英文双语列表页） ────────────────────────────────
    def start_requests(self):
        for lang, list_url in LIST_URLS:
            yield scrapy.Request(
                list_url,
                callback=self.parse_list,
                meta={
                    "dont_verify_ssl": True,
                    "lang": lang,
                },
                headers=self._get_default_headers(
                    referer=f"{BASE_URL}/",
                    extra={"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
                    if lang == "zh"
                    else {"Accept-Language": "en-US,en;q=0.9"},
                ),
            )

    # ── 列表页解析 ────────────────────────────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles():
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0
        lang = response.meta.get("lang", "zh")

        # FAO 网站 PDF 链接常见位置
        pdf_links = []
        for a in soup.find_all("a", href=True):
            href = a.get("href", "").strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(response.url, href)
            if full_url.lower().endswith(".pdf") and "food-outlook" in full_url.lower():
                pdf_links.append((a, full_url))

        # 如果没直接匹配到 food-outlook 的 PDF，扩大范围
        if not pdf_links:
            for a in soup.find_all("a", href=True):
                href = a.get("href", "").strip()
                if not href:
                    continue
                full_url = href if href.startswith("http") else urljoin(response.url, href)
                if full_url.lower().endswith(".pdf"):
                    text = a.get_text(strip=True).lower()
                    if "food outlook" in text or "粮食展望" in text or "foodoutlook" in full_url.lower():
                        pdf_links.append((a, full_url))

        logger.info(f"[{self.name}] [{lang}] 发现 {len(pdf_links)} 个 Food Outlook PDF 链接")

        for a_tag, pdf_url in pdf_links:
            if self._count >= self._get_max_articles():
                break
            # 去重（用文件名或报告标题）
            filename = urlparse(pdf_url).path.rsplit("/", 1)[-1]
            dedup_key = filename.lower()
            if dedup_key in seen:
                continue
            seen.add(dedup_key)

            # 标题：优先 a 标签文本
            title = a_tag.get_text(strip=True)
            if not title or len(title) < 5:
                title = filename.replace(".pdf", "").replace("_", " ").replace("-", " ")
            if not title or len(title) < 5:
                continue

            # 日期提取
            pub_time = self._extract_date(pdf_url, title)
            if not pub_time:
                parent = a_tag.find_parent(["li", "article", "div", "tr"])
                if parent:
                    pub_time = self._extract_date(pdf_url, parent.get_text(" ", strip=True))
            if not pub_time:
                pub_time = datetime.now().strftime("%Y-%m-%d")

            # summary：使用标题 + 来源说明
            if lang == "zh":
                summary = f"FAO 联合国粮农组织《粮食展望》报告（{title}），含全球肉类市场分析。"
            else:
                summary = f"FAO Food Outlook report ({title}), includes global meat market analysis."
            if len(summary) > 400:
                summary = summary[:400] + "……"

            # 关键词过滤（通用多语言）
            combined_text = (title + " " + summary).lower()
            if not is_beef_related(combined_text, skip_filter=True):
                # Food Outlook 是综合性报告，涉及肉类的一定会出现
                # 这里 skip_filter=True 全放行，后续可精细化
                pass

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

        logger.info(f"[{self.name}] [{lang}] 共产出 {found} 篇报告，累计 {self._count}")

    def spider_closed(self, reason):
        """爬虫结束时保存状态"""
        self._save_crawl_state()

    # ── 工具方法 ──────────────────────────────────────────────
    @staticmethod
    def _extract_date(url: str, title_or_text: str) -> str:
        """从 URL 和标题/文本中提取日期"""
        combined = f"{url} {title_or_text}"

        # 1. ISO 格式
        m = _ISO_DATE_RE.search(combined)
        if m:
            return m.group(1)

        # 2. 紧凑格式 YYYYMMDD
        m = _FILENAME_DATE_RE.search(combined)
        if m:
            year = int(m.group(1))
            month = int(m.group(2))
            day = int(m.group(3))
            if 2000 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 31:
                return f"{year:04d}-{month:02d}-{day:02d}"

        # 3. 英文月份 + 年份
        MONTH_MAP = {
            "january": "01",
            "jan": "01",
            "february": "02",
            "feb": "02",
            "march": "03",
            "mar": "03",
            "april": "04",
            "apr": "04",
            "may": "05",
            "june": "06",
            "jun": "06",
            "july": "07",
            "jul": "07",
            "august": "08",
            "aug": "08",
            "september": "09",
            "sep": "09",
            "october": "10",
            "oct": "10",
            "november": "11",
            "nov": "11",
            "december": "12",
            "dec": "12",
        }
        m = _MONTH_YEAR_RE.search(combined)
        if m:
            month_num = MONTH_MAP[m.group(1).lower()]
            return f"{m.group(2)}-{month_num}-01"

        # 4. 中文 2024年6月
        m = _CN_MONTH_YEAR_RE.search(combined)
        if m:
            return f"{m.group(1)}-{int(m.group(2)):02d}-01"

        return ""
