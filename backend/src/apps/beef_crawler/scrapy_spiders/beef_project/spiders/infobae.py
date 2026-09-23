"""
Infobae（阿根廷）campo 频道 Scrapy Spider

列表页收集候选链接 → 详情页提取 JSON-LD 结构化数据（优先）或 BS4 解析
西班牙语 + 英文关键词过滤
"""

import json
import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_URL = "https://www.infobae.com"
LIST_URL = f"{BASE_URL}/economia/campo/"
# 增加文章数限制，支持全量爬取
MAX_ARTICLES = 500  # 默认上限（调度器会通过 _per_spider_limit 覆盖）

# 关键词过滤已全局放开，保留空列表供兼容
KEYWORDS = []

_ISO_DATE_RE = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


class InfobaeScrapySpider(BeefBaseMixin, scrapy.Spider):
    """Infobae campo 频道爬虫（阿根廷）"""

    name = "infobae"
    source = "Infobae（阿根廷）"
    category = "新闻"

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 45,
        "RETRY_TIMES": 2,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = MAX_ARTICLES

    def start_requests(self):
        yield scrapy.Request(
            LIST_URL,
            callback=self.parse_list,
            meta={"dont_verify_ssl": True},
            headers={
                "Referer": BASE_URL + "/",
                "Accept-Language": "es-AR,es;q=0.9",
            },
        )

    def parse_list(self, response):
        """收集 /economia/ 下含关键词的文章链接"""
        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()

        for a in soup.find_all("a", href=True):
            if self._count >= self._get_max_articles():
                break

            href = a["href"]
            text = a.get_text(strip=True)
            if not href or len(text) < 15:
                continue
            if "/economia/" not in href:
                continue

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full_url in seen:
                continue
            if not self._is_relevant(text + " " + href):
                continue

            seen.add(full_url)
            self._count += 1
            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={"dont_verify_ssl": True},
                headers={
                    "Referer": LIST_URL,
                    "Accept-Language": "es-AR,es;q=0.9",
                },
            )

    def parse_detail(self, response):
        """详情页：优先 JSON-LD，回退 BS4"""
        soup = BeautifulSoup(response.text, "html.parser")

        # JSON-LD 优先
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                if data.get("@type") in ("NewsArticle", "Article"):
                    title = data.get("headline", "").strip()
                    description = data.get("description", "").strip()
                    article_body = data.get("articleBody", "").strip()
                    pub_raw = data.get("datePublished", "") or data.get("dateModified", "")

                    pub_time = ""
                    m = _ISO_DATE_RE.search(pub_raw)
                    if m:
                        pub_time = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

                    if title and self._is_relevant(title + " " + response.url):
                        if not self._is_within_date_range(pub_time):
                            return
                        summary = description or article_body[:300]
                        if len(summary) > 300:
                            summary = summary[:300] + "……"
                        yield ArticleItem(
                            title=title,
                            url=response.url,
                            source=self.source,
                            category=self.category,
                            summary=summary or "Infobae campo 农业资讯，详情请点击原文。",
                            publish_time=pub_time or datetime.now().strftime("%Y-%m-%d"),
                            product_type="",
                        )
                        return
            except Exception as _exc:
                logger.exception("Suppressed error in infobae")
                continue

        # BS4 回退
        h1 = soup.find("h1")
        title = h1.get_text(strip=True) if h1 else ""
        if not title or not self._is_relevant(title + " " + response.url):
            return

        pub_time = ""
        time_tag = soup.find("time")
        if time_tag:
            m = _ISO_DATE_RE.search(time_tag.get("datetime", "") or time_tag.get_text())
            if m:
                pub_time = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        desc_meta = soup.find("meta", attrs={"name": "description"})
        summary = desc_meta.get("content", "")[:300] if desc_meta else ""
        if not summary:
            body = soup.find("div", class_=lambda c: c and "article" in str(c).lower())
            if body:
                text = " ".join(p.get_text(strip=True) for p in body.find_all("p")[:5])
                summary = text[:300]
        if not summary:
            summary = "Infobae campo 农业资讯，详情请点击原文。"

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
