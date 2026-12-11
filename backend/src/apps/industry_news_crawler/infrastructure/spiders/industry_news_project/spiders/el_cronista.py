"""
El Cronista（阿根廷）Scrapy Spider

来源：https://www.cronista.com（注意：elcronista.com 是旧域名）
频道：Campo 主题页（/tema/campo/）

爬取策略：
  1. 从 Campo 主题列表页抓取文章链接（cronista.com/<section>/<slug>/ 模式）
  2. 进入详情页优先提取 JSON-LD（Arc Publishing 结构化数据）
  3. 西班牙语关键词过滤
  4. TranslatePipeline 负责翻译标题和摘要

注意：
  - 列表页为静态 HTML（HTTP 200，普通 Chrome UA 即可访问）
  - Arc 站点 /tema/campo/?page=N 实测返回相同内容，实际只有第一页有效
  - 列表卡片日期为西语格式（"lunes, 30 de Noviembre de 2026"）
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

BASE_URL = "https://www.cronista.com"
LIST_URL = "https://www.cronista.com/tema/campo/"

MAX_ARTICLES = 200
MAX_CONSECUTIVE_EMPTY_PAGES = 2

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")

# Arc 站点需排除的非文章路径
_EXCLUDE_PATTERNS = ("/autor/", "/tema/", "/temas/", "/video/", "/podcast/")


class ElCronistaScrapySpider(IndustryNewsBaseMixin, scrapy.Spider):
    """El Cronista（阿根廷）Campo 频道爬虫"""

    name = "el_cronista"
    source = "El Cronista（阿根廷）"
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
        self._consecutive_empty_pages = 0
        self._per_spider_limit = self.MAX_ARTICLES
        self._load_crawl_state()

    def start_requests(self):
        yield scrapy.Request(
            LIST_URL,
            callback=self.parse_list,
            meta={"dont_verify_ssl": True, "page": 1},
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
            # 仅匹配 cronista.com 文章详情路径（/<section>/<slug>/ 两段以上）
            if not full_url.startswith("https://www.cronista.com/"):
                continue
            path = full_url.replace("https://www.cronista.com/", "")
            if not path or path.endswith(("tema/campo/", "/tema/campo")):
                continue
            parts = [p for p in path.split("/") if p]
            if len(parts) < 2 or any(full_url.count(ex) for ex in _EXCLUDE_PATTERNS if ex in full_url):
                continue
            # 过滤导航分类页：真实文章 slug 为长标题式（≥3 个连字符）
            slug = parts[-1]
            if slug.endswith(".html") or slug.count("-") < 3:
                continue

            title = a.get_text(strip=True)
            if not title or len(title) < 10:
                # 向上找标题容器
                card = a.find_parent(["article", "div"])
                if card:
                    for h in card.select("h1, h2, h3, h4"):
                        t = h.get_text(strip=True)
                        if len(t) > 10:
                            title = t
                            break
            if not title or len(title) < 10:
                continue
            if full_url in seen:
                continue
            seen.add(full_url)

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

        if found == 0:
            self._consecutive_empty_pages += 1
            if self._consecutive_empty_pages >= MAX_CONSECUTIVE_EMPTY_PAGES:
                self.crawler.engine.close_spider(self, "no_more_content")
                return
        else:
            self._consecutive_empty_pages = 0

        logger.info(f"[el_cronista] 列表页: {found} 篇文章，累计 {self._count}")

    def parse_detail(self, response):
        title_fallback = response.meta.get("title_fallback", "")

        soup = BeautifulSoup(response.text, "html.parser")

        title = title_fallback
        summary = ""
        pub_time = ""
        has_jsonld_article = False

        # ① JSON-LD 优先（仅接受真正的文章结构，分类页是 CollectionPage）
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                if isinstance(data, list):
                    data = next((d for d in data if d.get("@type") in ("NewsArticle", "Article")), {})
                if data.get("@type") not in ("NewsArticle", "Article"):
                    continue
                has_jsonld_article = True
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
            pub_time = datetime.now().strftime("%Y-%m-%d")
        if not summary:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            body = soup.select_one("article, .article-body, .entry-content")
            if body:
                paras = body.find_all("p")
                text = " ".join(p.get_text(strip=True) for p in paras[:6] if p.get_text(strip=True))
                summary = text[:400]
        # 非 JSON-LD 且无正文的页面视为导航/聚合页，直接跳过
        if not has_jsonld_article and len(summary) < 60:
            return
        if not summary:
            summary = "El Cronista 农牧财经资讯，详情请点击原文。"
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
