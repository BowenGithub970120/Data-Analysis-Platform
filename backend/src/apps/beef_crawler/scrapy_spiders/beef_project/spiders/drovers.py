"""
Drovers（美国）肉牛新闻 Scrapy Spider

来源：https://www.drovers.com
频道：Beef 分类（/type/beef/）

爬取策略：
  1. 从列表页翻页抓取，直至达到文章上限或无更多内容
  2. 进入详情页提取 JSON-LD 结构化数据（优先）或 BS4 解析
  3. 英文关键词过滤
  4. TranslatePipeline 负责翻译标题和摘要
  5. 增量模式下，命中历史日期页后尽快停止翻页与详情抓取

注意：
  - Drovers 无公开 RSS Feed，需要爬列表页
  - 需要代理（部分请求需要走 127.0.0.1:7890）
  - 支持 JSON-LD @type=NewsArticle 结构化数据提取
"""

import json
import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup
from scrapy import signals

from backend.src.apps.beef_crawler.proxy_config import get_proxy_for_spider
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import is_beef_related_en
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_URL = "https://www.drovers.com"
# Drovers 已从 /type/beef 改版为 /news（SPA渲染）
LIST_URL = "https://www.drovers.com/news"

MAX_ARTICLES = 300
MAX_CONSECUTIVE_OLD_PAGES = 2
MAX_CONSECUTIVE_EMPTY_PAGES = 2
MAX_PROXY_ERRORS = 3

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")


class DroversScrapySpider(BeefBaseMixin, scrapy.Spider):
    """Drovers 美国肉牛新闻爬虫"""

    name = "drovers"
    source = "Drovers（美国）"
    category = "新闻"

    MAX_ARTICLES = MAX_ARTICLES

    custom_settings = {
        "DOWNLOAD_DELAY": 1.5,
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
        self._stop_pagination = False
        self._consecutive_old_pages = 0
        self._consecutive_empty_pages = 0
        self._proxy_error_count = 0
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = self.MAX_ARTICLES
        self._proxy_url = None
        proxy = get_proxy_for_spider(self.name)
        if proxy:
            self._proxy_url = proxy.get("https") or proxy.get("http")
        self._load_crawl_state()

    # ── 入口 ────────────────────────────────────────────────
    def start_requests(self):
        page = 0
        while self._count < self._get_max_articles():
            if self._stop_pagination:
                logger.info(f"[{self.name}] 已命中增量收口条件，停止继续翻页")
                break
            url = LIST_URL if page == 0 else f"{LIST_URL}?page={page}"
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                errback=self._handle_request_error,
                meta={
                    "dont_verify_ssl": True,
                    "page": page,
                    "use_curl_cffi": True,
                    "impersonate": "chrome124",
                },
                headers=self._get_default_headers(referer=BASE_URL + "/"),
            )

    # ── 列表页解析 ────────────────────────────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles() or self._stop_pagination:
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0
        old_articles_in_page = 0

        # Drovers 文章卡片：<article> 或 .article-card / .listing-item
        articles = soup.select("article, .article-card, .listing-item, .content-card")
        if not articles:
            # 宽泛回退：所有含 /beef 的 a 标签
            articles = [a.parent for a in soup.select("a[href*='/beef']") if len(a.get_text(strip=True)) > 15]

        for card in articles:
            if self._count >= self._get_max_articles():
                break

            # 提取链接
            a = card.select_one("h2 a, h3 a, h4 a, a[href*='/beef']")
            if not a:
                a = card if card.name == "a" else None
            if not a:
                continue

            href = a.get("href", "").strip()
            if not href:
                continue

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full_url in seen or full_url == BASE_URL:
                continue

            title = a.get_text(strip=True)
            if not title or len(title) < 10:
                # 向上找标题
                for h in card.select("h1, h2, h3, h4"):
                    t = h.get_text(strip=True)
                    if len(t) > 10:
                        title = t
                        break

            if not title or not is_beef_related_en(title.lower()):
                continue

            seen.add(full_url)

            # 列表页尝试获取日期
            pub_time = ""
            time_el = card.select_one("time[datetime], .date, .publish-date, .article-date")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                m = _ISO_DATE_RE.search(raw)
                if m:
                    pub_time = m.group(1)

            if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                self._last_article_date = pub_time

            if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                old_articles_in_page += 1
                continue

            self._count += 1
            found += 1

            request = scrapy.Request(
                full_url,
                callback=self.parse_detail,
                errback=self._handle_request_error,
                meta={
                    "dont_verify_ssl": True,
                    "title_fallback": title,
                    "pub_time_fallback": pub_time,
                },
                headers=self._get_default_headers(referer=response.url),
            )
            yield request

        if self._incremental_mode and found == 0 and old_articles_in_page > 0:
            self._consecutive_old_pages += 1
            if self._consecutive_old_pages >= MAX_CONSECUTIVE_OLD_PAGES:
                self._stop_pagination = True
                logger.info(f"[{self.name}] 连续历史页达到阈值，停止翻页")
        else:
            self._consecutive_old_pages = 0

        if found == 0 and old_articles_in_page == 0:
            self._consecutive_empty_pages += 1
            if self._consecutive_empty_pages >= MAX_CONSECUTIVE_EMPTY_PAGES:
                self.crawler.engine.close_spider(self, "no_more_content")
                return
        else:
            self._consecutive_empty_pages = 0

        logger.info(
            f"[drovers] 第 {response.meta['page']} 页: "
            f"{found} 篇新文章，{old_articles_in_page} 篇历史文章，累计 {self._count}"
        )

    # ── 详情页解析 ────────────────────────────────────────────
    def parse_detail(self, response):
        title_fallback = response.meta.get("title_fallback", "")
        pub_time_fallback = response.meta.get("pub_time_fallback", "")

        soup = BeautifulSoup(response.text, "html.parser")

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

                    pub_time = pub_time_fallback
                    m = _ISO_DATE_RE.search(pub_raw)
                    if m:
                        pub_time = m.group(1)

                    summary = description or article_body[:400]
                    if len(summary) > 400:
                        summary = summary[:400] + "……"

                    if title and is_beef_related_en((title + " " + summary).lower()):
                        if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                            self._last_article_date = pub_time

                        if (
                            self._incremental_mode
                            and pub_time
                            and self._last_crawl_date
                            and pub_time <= self._last_crawl_date
                        ):
                            return

                        if not self._is_within_date_range(pub_time):
                            return

                        item = ArticleItem(
                            title=title,
                            url=response.url,
                            source=self.source,
                            category=self.category,
                            summary=summary or "Drovers 肉牛资讯，详情请点击原文。",
                            publish_time=pub_time or datetime.now().strftime("%Y-%m-%d"),
                            product_type="",
                        )
                        self._new_article_count += 1
                        yield item
                        return
            except Exception as _exc:
                logger.exception("Suppressed error in drovers")
                continue

        # ② BS4 回退
        h1 = soup.find("h1")
        title = h1.get_text(strip=True) if h1 else title_fallback
        if not title:
            return

        # 发布时间
        pub_time = pub_time_fallback
        if not pub_time:
            time_el = soup.select_one("time[datetime], .date, .publish-date")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                m = _ISO_DATE_RE.search(raw)
                if m:
                    pub_time = m.group(1)
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        # 摘要
        summary = ""
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            for sel in [
                ".article__body",
                ".article-body",
                ".entry-content",
                ".field-items",
                "article .body",
                ".node__content",
            ]:
                el = soup.select_one(sel)
                if el:
                    text = el.get_text(separator=" ", strip=True)
                    if len(text) > 50:
                        summary = text[:400]
                        break
        if not summary:
            for p in soup.select("p"):
                text = p.get_text(strip=True)
                if len(text) > 50:
                    summary = text[:400]
                    break
        if not summary:
            summary = "Drovers 肉牛资讯，详情请点击原文。"

        # 全量爬取模式：记录最新日期但不跳过
        if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
            self._last_article_date = pub_time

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
        """爬虫结束时保存状态"""
        self._save_crawl_state()
