"""
MLA 澳大利亚肉类与畜牧业 Scrapy Spider

爬取策略：
  1. 翻页抓取列表（?page=N），直至达到文章上限或无更多内容
  2. 每篇文章进入详情页提取完整摘要 + 精确发布时间
  3. 英文关键词过滤
  4. TranslatePipeline 负责翻译标题和摘要
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import (
    extract_text_trafilatura,
    is_valid_article_url,
)
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.utils import normalize_date

logger = logging.getLogger(__name__)

BASE_URL = "https://www.mla.com.au"
LIST_BASE = "https://www.mla.com.au/news-and-events/industry-news/?species=beef-cattle"
LIST_PAGE_TPL = "https://www.mla.com.au/news-and-events/industry-news/?species=beef-cattle&page={page}"


class MlaScrapySpider(BeefBaseMixin, scrapy.Spider):
    """MLA 澳大利亚肉类与畜牧业新闻爬虫"""

    name = "mla_au"
    source = "MLA澳大利亚肉类与畜牧业"
    category = "行业资讯"

    MAX_ARTICLES = 200

    custom_settings = {
        "DOWNLOAD_DELAY": 1.5,
        "CONCURRENT_REQUESTS": 3,
        "DOWNLOAD_TIMEOUT": 20,
    }

    _LIST_HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.9",
        "Accept-Language": "en-AU,en;q=0.9",
        "Referer": "https://www.mla.com.au/",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        self._seen_urls = set()
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = self.MAX_ARTICLES

    def start_requests(self):
        page = 1
        while self._count < self._get_max_articles():
            url = LIST_BASE if page == 1 else LIST_PAGE_TPL.format(page=page)
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta={"custom_ua": True, "dont_verify_ssl": True, "page": page},
                headers=self._LIST_HEADERS,
            )
            page += 1

    def parse_list(self, response):
        """解析列表页，提取文章链接"""
        if self._count >= self._get_max_articles():
            return

        soup = BeautifulSoup(response.text, "html.parser")

        # 多种选择器兼容
        selectors = [
            "article a[href*='/news']",
            ".news-listing a[href*='/news']",
            ".article-list a[href*='/news']",
            "a[href*='/news-and-events/']",
        ]
        links = []
        for sel in selectors:
            links = soup.select(sel)
            if links:
                break
        if not links:
            links = [
                a for a in soup.select("a[href]") if "/news" in a.get("href", "") and len(a.get_text(strip=True)) > 10
            ]

        found = 0
        for a in links:
            if self._count >= self._get_max_articles():
                break

            href = a.get("href", "").strip()
            title = a.get_text(strip=True)
            if not title or not href or len(title) < 10:
                continue

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full_url.rstrip("/") in (response.url.rstrip("/"), BASE_URL.rstrip("/")):
                continue

            # 过滤非文章详情页链接
            if not is_valid_article_url(full_url):
                logger.debug(f"[{self.name}] 跳过非详情页链接: {full_url}")
                continue

            if full_url in self._seen_urls:
                continue
            self._seen_urls.add(full_url)

            # 提取同级日期
            parent = a.parent
            date_text = ""
            for _ in range(3):
                if parent is None:
                    break
                text = parent.get_text()
                m = re.search(r"(\d{1,2}\s+\w+\s+\d{4})", text)
                if m:
                    date_text = self._parse_date(m.group(1))
                    if date_text:
                        break
                m2 = re.search(r"(\d{4}-\d{2}-\d{2})", text)
                if m2:
                    date_text = m2.group(1)
                    break
                parent = parent.parent

            self._count += 1
            found += 1
            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "custom_ua": True,
                    "dont_verify_ssl": True,
                    "title_en": title,
                    "pub_time": date_text,
                },
                headers=self._LIST_HEADERS,
            )

        if found == 0:
            self.crawler.engine.close_spider(self, "no_more_content")
        logger.info(f"[{self.name}] 第 {response.meta['page']} 页: {found} 篇通过筛选，累计 {self._count}")

    def parse_detail(self, response):
        """解析详情页，提取摘要和精确发布时间"""
        title_en = response.meta.get("title_en", "")
        pub_time = response.meta.get("pub_time", "")
        soup = BeautifulSoup(response.text, "html.parser")

        # 从详情页补充发布时间
        if not pub_time:
            for sel in ["time[datetime]", ".article-date", ".publish-date", ".date"]:
                el = soup.select_one(sel)
                if el:
                    raw = el.get("datetime", "") or el.get_text(strip=True)
                    pub_time = self._parse_date(raw)
                    if pub_time:
                        break

        # 提取摘要 - 优先使用 trafilatura（更干净）
        summary_en = extract_text_trafilatura(response.text)
        if summary_en:
            summary_en = summary_en[:500]

        # 降级：使用 BeautifulSoup 提取
        if not summary_en:
            for sel in [".article__body", ".article-content", ".content", "article", ".main-content"]:
                el = soup.select_one(sel)
                if el:
                    text = el.get_text(separator=" ", strip=True)
                    if len(text) > 50:
                        summary_en = text[:400]
                        break
        if not summary_en:
            for p in soup.select("p"):
                text = p.get_text(strip=True)
                if len(text) > 50:
                    summary_en = text[:400]
                    break

        # 提取PDF链接
        pdf_urls = []
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.lower().endswith(".pdf"):
                if href.startswith("http"):
                    pdf_urls.append(href)
                else:
                    pdf_urls.append(urljoin(BASE_URL, href))

        if not self._is_within_date_range(pub_time):
            return

        item = ArticleItem(
            title=title_en,
            url=response.url,
            source=self.source,
            category=self.category,
            summary=summary_en,
            publish_time=pub_time or datetime.now().strftime("%Y-%m-%d"),
            product_type="",
            pdf_urls=pdf_urls,
        )
        yield item

    @staticmethod
    def _parse_date(raw: str) -> str:
        return normalize_date(raw)
