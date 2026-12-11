"""
Subrayado（乌拉圭 Canal 10 新闻网）Scrapy Spider

来源：https://www.subrayado.com.uy
频道：首页全量新闻（农牧新闻混编于 Nacionales，无独立农牧栏目）

爬取策略：
  1. 抓首页文章链接（URL 模式：<slug>-n<7位数字>）
  2. 进入详情页提取 JSON-LD 或 BS4 解析
  3. 西班牙语关键词过滤（is_beef_related_es）
  4. TranslatePipeline 负责翻译标题和摘要

注意：
  - 站点有 UA/TLS 反爬（普通 requests 403），必须走 curl_cffi 指纹模拟
  - 媒体子域 media.subrayado.com.uy，文章链接直接挂在主域下
  - 文章 URL 无日期信息，发布时间从详情页提取
"""

import json
import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup
from scrapy import signals

from backend.src.apps.industry_news_crawler.infrastructure.proxy_config import get_proxy_for_spider
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.industry_keywords import (
    is_beef_related_es,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.subrayado.com.uy"
LIST_URL = f"{BASE_URL}/"

MAX_ARTICLES = 200

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
# 文章 URL 模式：/xxx-xxx-n1025315（-n + 6~8 位数字结尾）
_ARTICLE_URL_RE = re.compile(r"-n\d{5,9}$")


class SubrayadoScrapySpider(IndustryNewsBaseMixin, scrapy.Spider):
    """Subrayado（乌拉圭）新闻爬虫"""

    name = "subrayado"
    source = "Subrayado（乌拉圭）"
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
        self._proxy = get_proxy_for_spider(self.name)  # 站点对本地 IP 有封锁，有代理就走代理
        self._load_crawl_state()

    def start_requests(self):
        meta = {
            "dont_verify_ssl": True,
            # 反爬站点：全链路 curl_cffi 指纹模拟
            "use_curl_cffi": True,
            "impersonate": "chrome124",
        }
        if self._proxy:
            meta["proxies"] = self._proxy
        yield scrapy.Request(
            LIST_URL,
            callback=self.parse_list,
            meta=meta,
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
            # 仅匹配主域文章链接 <slug>-nNNNNNNN
            if not full_url.startswith("https://www.subrayado.com.uy/"):
                continue
            path = full_url.replace("https://www.subrayado.com.uy/", "").split("?")[0].split("#")[0]
            if not path or not _ARTICLE_URL_RE.search(path):
                continue
            if full_url in seen:
                continue
            seen.add(full_url)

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

            self._count += 1
            found += 1
            detail_meta = {
                "dont_verify_ssl": True,
                "use_curl_cffi": True,
                "impersonate": "chrome124",
                "title_fallback": title,
            }
            if self._proxy:
                detail_meta["proxies"] = self._proxy
            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta=detail_meta,
                headers=self._get_default_headers(referer=response.url),
            )

        logger.info(f"[subrayado] 首页: {found} 篇候选文章，累计 {self._count}")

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
            # 乌拉圭惯用 dd/mm/yyyy
            m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", soup.get_text(" ", strip=True)[:3000])
            if m:
                pub_time = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")
        if not summary:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            body = soup.select_one("article, .article-body, .note-body, .entry-content")
            if body:
                paras = body.find_all("p")
                text = " ".join(p.get_text(strip=True) for p in paras[:6] if p.get_text(strip=True))
                summary = text[:400]
        if not summary:
            summary = "Subrayado 乌拉圭新闻资讯，详情请点击原文。"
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
