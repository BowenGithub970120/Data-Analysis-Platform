"""
IFFO（International Fishmeal and Fish Oil Organisation 鱼粉鱼油组织）Scrapy Spider

来源：https://www.iffo.org/
发布方：IFFO — 全球鱼粉鱼油行业权威组织
语言：英语（en）

爬取策略：
  1. 主入口首页（https://www.iffo.org/）抓取文章/新闻卡片
  2. 可能的 news / publications 频道作为补充入口
  3. 详情页 JSON-LD 优先 + BS4 回退
  4. 全站即鱼粉鱼油行业，关键词过滤全放行（skip_filter=True）
  5. TranslatePipeline 负责翻译英文标题/摘要为中文

特殊注意（brotli 压缩）：
  - Python requests 无法直接解 brotli 压缩响应（和 Braford 网站是同一问题），
    但 Scrapy + curl_cffi 中间件天然支持 brotli 解压，必须确保项目已启用该中间件
  - braford_novedades.py 有更详细注释，可参考
  - 请求需带 use_curl_cffi=True 和 impersonate="chrome124" 以确保正确解压
  - dont_verify_ssl=True（IFFO 证书链可能不完整）
  - DOWNLOAD_DELAY=2
"""

import json
import logging
import re
from datetime import datetime
from urllib.parse import urljoin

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

BASE_URL = "https://www.iffo.org"
ENTRIES = [
    f"{BASE_URL}/",
    f"{BASE_URL}/news/",
    f"{BASE_URL}/publications/",
]

MAX_ARTICLES = 200

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
_US_DATE_RE = re.compile(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})")


class IffoOrgSpider(IndustryNewsBaseMixin, scrapy.Spider):
    """IFFO 鱼粉鱼油组织新闻爬虫（brotli 压缩注意）"""

    name = "iffo_org"
    source = "IFFO 国际鱼粉鱼油组织"
    category = "新闻"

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
        # brotli 压缩站点必须走 curl_cffi 中间件
        for entry in ENTRIES:
            yield scrapy.Request(
                entry,
                callback=self.parse_list,
                meta={
                    "dont_verify_ssl": True,
                    "use_curl_cffi": True,
                    "impersonate": "chrome124",
                },
                headers=self._get_default_headers(referer=BASE_URL + "/"),
            )

    # ── 列表页解析 ────────────────────────────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles():
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0

        skip_patterns = (
            "/tag/",
            "/tags/",
            "/category/",
            "/categories/",
            "/author/",
            "/page/",
            "/search/",
            "/feed",
            ".pdf",
            ".jpg",
            ".png",
            ".gif",
            ".css",
            ".js",
            "#",
            "javascript:",
            "mailto:",
        )

        cards = soup.select("article, .article, .news-item, .news-card, .post, .entry, .story, .item")
        if not cards:
            cards = [a.parent for a in soup.find_all("a", href=True) if len(a.get_text(strip=True)) > 15]

        for card in cards:
            if self._count >= self._get_max_articles():
                break

            a = card.select_one("h1 a, h2 a, h3 a, h4 a, a[href]")
            if not a and card.name == "a":
                a = card
            if not a:
                continue

            href = a.get("href", "").strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)

            if not full_url.startswith(BASE_URL):
                continue
            path = full_url.split("?")[0].split("#")[0]
            if path.rstrip("/") in (BASE_URL.rstrip("/"), f"{BASE_URL}/news", f"{BASE_URL}/publications"):
                continue
            if any(p in full_url.lower() for p in skip_patterns):
                continue

            path_parts = [p for p in path.replace(BASE_URL, "").split("/") if p]
            if len(path_parts) <= 1:
                continue

            if full_url in seen:
                continue
            seen.add(full_url)

            title = a.get_text(strip=True)
            if not title or len(title) < 8:
                for h in card.select("h1, h2, h3, h4"):
                    t = h.get_text(strip=True)
                    if len(t) > 8:
                        title = t
                        break
            if not title or len(title) < 8:
                continue

            pub_time = ""
            time_el = card.select_one("time[datetime], .date, .pub-date, .entry-date")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                pub_time = self._normalize_date(raw)

            if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                self._last_article_date = pub_time

            if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                continue

            self._count += 1
            found += 1

            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "dont_verify_ssl": True,
                    "use_curl_cffi": True,
                    "impersonate": "chrome124",
                    "title_fallback": title,
                    "pub_time_fallback": pub_time,
                },
                headers=self._get_default_headers(referer=response.url),
            )

        logger.info(f"[{self.name}] {response.url}: {found} 篇候选文章，累计 {self._count}")

    # ── 详情页解析 ────────────────────────────────────────────
    def parse_detail(self, response):
        title_fallback = response.meta.get("title_fallback", "")
        pub_time_fallback = response.meta.get("pub_time_fallback", "")

        soup = BeautifulSoup(response.text, "html.parser")

        title = ""
        summary = ""
        pub_time = ""

        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                if isinstance(data, list):
                    data = next((d for d in data if d.get("@type") in ("NewsArticle", "Article", "BlogPosting")), {})
                if data.get("@type") in ("NewsArticle", "Article", "BlogPosting"):
                    title = data.get("headline", "").strip() or title_fallback
                    description = data.get("description", "").strip()
                    article_body = data.get("articleBody", "").strip()
                    pub_raw = data.get("datePublished", "") or data.get("dateModified", "")
                    pub_time = self._normalize_date(pub_raw) or pub_time_fallback
                    summary = description or article_body[:400]
                    break
            except Exception:
                continue

        if not title:
            h1 = soup.find("h1")
            title = h1.get_text(strip=True) if h1 else title_fallback
            if not title or len(title) < 5:
                return

        if not pub_time:
            pub_time = pub_time_fallback
        if not pub_time:
            time_el = soup.select_one("time[datetime], .date, .pub-date, .entry-date")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                pub_time = self._normalize_date(raw)
        if not pub_time:
            m = _US_DATE_RE.search(soup.get_text(" ", strip=True)[:3000])
            if m:
                pub_time = f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        if not summary:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            body = soup.select_one("article, .article-body, .entry-content, .post-content, .content")
            if body:
                paras = body.find_all("p")
                text = " ".join(p.get_text(strip=True) for p in paras[:6] if p.get_text(strip=True))
                summary = text[:400]
        if not summary:
            summary = "IFFO 鱼粉鱼油行业资讯，详情请点击原文。"
        if len(summary) > 400:
            summary = summary[:400] + "……"

        if not is_beef_related(title + " " + summary, skip_filter=True):
            return

        if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
            self._last_article_date = pub_time

        if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
            return

        if not self._is_within_date_range(pub_time):
            return

        item = ArticleItem(
            title=title,
            url=response.url,
            source=self.source,
            category=self.category,
            summary=summary,
            publish_time=pub_time,
            product_type="",
        )
        self._new_article_count += 1
        yield item

    def spider_closed(self, reason):
        self._save_crawl_state()

    @staticmethod
    def _normalize_date(raw: str) -> str:
        if not raw:
            return ""
        m = _ISO_DATE_RE.search(raw)
        if m:
            return m.group(1)
        m = _US_DATE_RE.search(raw)
        if m:
            return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        return ""
