"""
La Nación（阿根廷）campo 频道 Scrapy Spider

列表页 → 详情页两级爬取
西班牙语，通过 TranslatePipeline 自动翻译为中文
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_URL = "https://www.lanacion.com.ar"
LIST_URL = f"{BASE_URL}/economia/campo/"
# 控制详情抓取数量，避免长时间超时
MAX_ARTICLES = 200

# 关键词过滤已全局放开，保留空列表供兼容
KEYWORDS = []

_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


class LaNacionScrapySpider(BeefBaseMixin, scrapy.Spider):
    """La Nación campo 频道爬虫（阿根廷）"""

    name = "la_nacion"
    source = "La Nación（阿根廷）"
    category = "新闻"

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 20,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        self._empty_pages = 0
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = MAX_ARTICLES

    def start_requests(self):
        page = 1
        while self._count < self._get_max_articles():
            url = LIST_URL if page == 1 else f"{LIST_URL}?page={page}"
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta={"dont_verify_ssl": True, "page": page},
                headers={
                    "Referer": BASE_URL + "/",
                    "Accept-Language": "es-AR,es;q=0.9",
                },
            )
            page += 1

    def parse_list(self, response):
        """解析列表页，提取 /economia/campo/ 下的文章链接"""
        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0

        for article in soup.find_all("article"):
            if self._count >= self._get_max_articles():
                break

            a = article.find("a", href=True)
            if not a:
                continue
            href = a["href"]
            if not href or "/economia/campo/" not in href:
                continue
            if href in seen:
                continue
            seen.add(href)

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)

            h = article.find(["h2", "h3", "h1"])
            title = h.get_text(strip=True) if h else a.get_text(strip=True)
            if not title or len(title) < 8:
                continue
            if not self._is_relevant(title + " " + full_url):
                continue

            pub_time = ""
            time_tag = article.find("time")
            if time_tag:
                m = _DATE_RE.search(time_tag.get("datetime", ""))
                if m:
                    pub_time = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

            self._count += 1
            found += 1
            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "fallback_title": title,
                    "fallback_date": pub_time,
                    "dont_verify_ssl": True,
                },
                headers={
                    "Referer": response.url,
                    "Accept-Language": "es-AR,es;q=0.9",
                },
            )

        if found == 0:
            self._empty_pages += 1
            if self._empty_pages >= 1:
                self.crawler.engine.close_spider(self, "no_more_content")
                return
        else:
            self._empty_pages = 0

    def parse_detail(self, response):
        """解析详情页"""
        fallback_title = response.meta.get("fallback_title", "")
        fallback_date = response.meta.get("fallback_date", "")

        soup = BeautifulSoup(response.text, "html.parser")

        h1 = soup.find("h1")
        title = h1.get_text(strip=True) if h1 else fallback_title
        if not title:
            return
        if not self._is_relevant(title + " " + response.url):
            return

        # 发布时间
        pub_time = fallback_date
        if not pub_time:
            time_tag = soup.find("time")
            if time_tag:
                m = _DATE_RE.search(time_tag.get("datetime", "") or time_tag.get_text())
                if m:
                    pub_time = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        if not pub_time:
            url_date = re.search(r"nid(\d{2})(\d{2})(\d{4})", response.url)
            if url_date:
                pub_time = f"{url_date.group(3)}-{url_date.group(2)}-{url_date.group(1)}"
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        # 摘要
        summary = ""
        body = soup.find(
            "div", class_=lambda c: c and any(k in c for k in ["article-body", "article__body", "ln-article"])
        )
        if not body:
            body = soup.find("article") or soup.find("main")
        if body:
            paras = body.find_all("p")
            text = " ".join(p.get_text(strip=True) for p in paras[:6] if p.get_text(strip=True))
            summary = text[:300].strip()
            if len(text) > 300:
                summary += "……"
        if not summary:
            desc = soup.find("meta", attrs={"name": "description"})
            if desc:
                summary = desc.get("content", "")[:300]
        if not summary:
            summary = "La Nación campo 农业资讯，详情请点击原文。"

        if not self._is_within_date_range(pub_time):
            return

        yield ArticleItem(
            title=title,
            url=response.url,
            source=self.source,
            category=self.category,
            summary=summary,
            publish_time=pub_time,
            product_type="",
        )

    def _is_relevant(self, text: str) -> bool:
        return True  # 关键词过滤已全放开，仅保留栏目路径过滤
