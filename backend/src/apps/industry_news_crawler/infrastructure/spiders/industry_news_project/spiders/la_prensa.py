"""
La Prensa（阿根廷，1819 年创刊）Scrapy Spider

来源：https://www.laprensa.com.ar
频道：Campo 栏目（/category.aspx?category=142）

爬取策略：
  1. 抓 Campo 栏目列表页，提取 *.note.aspx 文章链接
  2. 进入详情页提取 JSON-LD 或 BS4 解析（老式 ASP.NET 站点）
  3. 西班牙语关键词过滤
  4. TranslatePipeline 负责翻译标题和摘要

注意：
  - 站点为老式 ASP.NET 架构，文章 URL 模式：<Title>-<ID>.note.aspx
  - 列表页静态 HTML（HTTP 200，普通 Chrome UA 即可访问）
  - 注意与已注册的 La Nación（la_nacion）是不同媒体，勿混淆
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
    is_beef_related_es,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.laprensa.com.ar"
LIST_URL = f"{BASE_URL}/category.aspx?category=142"

MAX_ARTICLES = 200

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
# 文章 URL 模式：<Title>-<ID>.note.aspx
_ARTICLE_URL_RE = re.compile(r"-?\d{4,8}\.note\.aspx$")


class LaPrensaScrapySpider(IndustryNewsBaseMixin, scrapy.Spider):
    """La Prensa（阿根廷）Campo 栏目爬虫"""

    name = "la_prensa"
    source = "La Prensa（阿根廷）"
    category = "新闻"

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

    def start_requests(self):
        yield scrapy.Request(
            LIST_URL,
            callback=self.parse_list,
            meta={"dont_verify_ssl": True},
            headers=self._get_default_headers(referer=BASE_URL + "/"),
        )

    def parse_list(self, response):
        if self._count >= self._get_max_articles():
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0

        for a in soup.find_all("a", href=True):
            if self._count >= self._get_max_articles():
                break

            href = a["href"].strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            # 仅匹配 *.note.aspx 文章链接
            if not full_url.startswith(("https://www.laprensa.com.ar/", "https://laprensa.com.ar/")):
                continue
            path = full_url.split("?")[0].split("#")[0]
            if not _ARTICLE_URL_RE.search(path):
                continue
            if full_url in seen:
                continue
            seen.add(full_url)

            title = a.get_text(strip=True)
            if not title or len(title) < 10:
                card = a.find_parent(["article", "div"])
                if card:
                    for h in card.select("h1, h2, h3, h4"):
                        t = h.get_text(strip=True)
                        if len(t) > 10:
                            title = t
                            break
            if not title or len(title) < 10:
                # URL slug 兜底（<Title>-<ID>.note.aspx → Title）
                slug = path.rsplit("/", 1)[-1].split(".note.aspx")[0]
                slug = re.sub(r"-\d+$", "", slug).replace("-", " ")
                if len(slug) > 10:
                    title = slug

            self._count += 1
            found += 1
            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "dont_verify_ssl": True,
                    "title_fallback": title,
                },
                headers=self._get_default_headers(referer=response.url),
            )

        logger.info(f"[la_prensa] Campo 栏目: {found} 篇候选文章，累计 {self._count}")

    def parse_detail(self, response):
        title_fallback = response.meta.get("title_fallback", "")

        soup = BeautifulSoup(response.text, "html.parser")

        title = title_fallback
        summary = ""
        pub_time = ""

        # ① JSON-LD 优先
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                if isinstance(data, list):
                    data = next((d for d in data if d.get("@type") in ("NewsArticle", "Article")), {})
                if data.get("@type") in ("NewsArticle", "Article"):
                    title = data.get("headline", "").strip() or title_fallback
                    description = data.get("description", "").strip()
                    article_body = data.get("articleBody", "").strip()
                    pub_raw = data.get("datePublished", "") or data.get("dateModified", "")
                    m = _ISO_DATE_RE.search(pub_raw)
                    if m:
                        pub_time = m.group(1)
                    summary = description or article_body[:400]
                    break
            except Exception:
                continue

        # ② BS4 回退
        if not title:
            h1 = soup.find("h1")
            title = h1.get_text(strip=True) if h1 else ""
            if not title:
                return
        if not pub_time:
            time_el = soup.select_one("time[datetime]")
            if time_el:
                m = _ISO_DATE_RE.search(time_el.get("datetime", "") or time_el.get_text(strip=True))
                if m:
                    pub_time = m.group(1)
        if not pub_time:
            # 老站点常见 dd/mm/yyyy 或 dd-mm-yyyy
            m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", soup.get_text(" ", strip=True)[:3000])
            if m:
                pub_time = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")
        if not summary:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            body = soup.select_one("article, .article-body, .note-body, .entry-content, .content")
            if body:
                paras = body.find_all("p")
                text = " ".join(p.get_text(strip=True) for p in paras[:6] if p.get_text(strip=True))
                summary = text[:400]
        if not summary:
            summary = "La Prensa 阿根廷农牧资讯，详情请点击原文。"
        if len(summary) > 400:
            summary = summary[:400] + "……"

        if not self._is_relevant(title + " " + summary):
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

    def _is_relevant(self, text: str) -> bool:
        return is_beef_related_es(text.lower())

    def spider_closed(self, reason):
        """爬虫结束时保存状态"""
        self._save_crawl_state()
