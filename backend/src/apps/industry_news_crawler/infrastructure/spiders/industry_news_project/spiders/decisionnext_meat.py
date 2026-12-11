"""
DecisionNext（美国）Agribusiness Meat Scrapy Spider

来源：https://www.decisionnext.com/category/agribusiness-meat-other-food/
发布方：DecisionNext（面向食品和农业的预测分析 SaaS 平台）

爬取策略：
  1. 从 /category/agribusiness-meat-other-food/ 列表页抓取文章卡片
  2. 翻页：&page=N 或 /page/N/（自动探测 URL 中是否已有 ?page=）
  3. 进入详情页提取 JSON-LD 结构化数据（优先）或 BS4 解析
  4. 英文关键词过滤（is_beef_related_en）
  5. TranslatePipeline 负责翻译标题和摘要
  6. 增量模式：命中历史日期后收口停止翻页

特殊注意：
  - DecisionNext 是商业咨询站点，反爬较严，DOWNLOAD_DELAY 设为 3.0 秒
  - 建议使用代理访问，避免被 Cloudflare 拦截
  - 文章标题通常包含行业分析师观点，对价格预测有参考价值
  - 部分文章只对订阅用户开放，公开页面的 JSON-LD 中只有标题和摘要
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
    is_beef_related_en,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.decisionnext.com"
LIST_URL = f"{BASE_URL}/category/agribusiness-meat-other-food/"

MAX_ARTICLES = 150
MAX_CONSECUTIVE_OLD_PAGES = 2
MAX_CONSECUTIVE_EMPTY_PAGES = 2

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
# 美/英 mm/dd/yyyy 或 mm-dd-yyyy 格式
_US_DATE_RE = re.compile(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})")


class DecisionNextMeatSpider(IndustryNewsBaseMixin, scrapy.Spider):
    """DecisionNext 肉类专题爬虫"""

    name = "decisionnext_meat"
    source = "DecisionNext（美国）"
    category = "分析评论"

    MAX_ARTICLES = MAX_ARTICLES
    accept_lang = "en-US,en;q=0.9"

    custom_settings = {
        "DOWNLOAD_DELAY": 3.0,
        "CONCURRENT_REQUESTS": 1,
        "DOWNLOAD_TIMEOUT": 30,
        "RANDOMIZE_DOWNLOAD_DELAY": True,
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
        self._per_spider_limit = self.MAX_ARTICLES
        self._load_crawl_state()

    # ── 入口 ────────────────────────────────────────────────
    def start_requests(self):
        page = 1
        while self._count < self._get_max_articles():
            if self._stop_pagination:
                logger.info(f"[{self.name}] 已命中增量收口条件，停止继续翻页")
                break
            # DecisionNext 翻页：第一页根 URL，后续 /page/N/ 格式
            url = LIST_URL if page == 1 else f"{LIST_URL}page/{page}/"
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta={
                    "dont_verify_ssl": True,
                    "page": page,
                    "use_curl_cffi": True,
                    "impersonate": "chrome124",
                },
                headers=self._get_default_headers(referer=BASE_URL + "/"),
            )
            page += 1

    # ── 列表页解析 ────────────────────────────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles() or self._stop_pagination:
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0
        old_articles_in_page = 0

        # Wordpress / Elementor 主题常见卡片结构
        articles = soup.select(
            "article, .post, .blog-post, .card, .entry-summary, .elementor-post, .post-item, .news-item"
        )
        if not articles:
            articles = [
                a.parent
                for a in soup.select("a[href*='decisionnext.com/']")
                if len(a.get_text(strip=True)) > 15
                and any(seg in a.get("href", "") for seg in ("/beef", "/meat", "/news", "/article"))
            ]

        for card in articles:
            if self._count >= self._get_max_articles():
                break

            a = card.select_one("h2 a, h3 a, h4 a, a[href*='decisionnext.com/']")
            if not a:
                a = card if card.name == "a" else None
            if not a:
                continue

            href = a.get("href", "").strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)

            # 过滤非文章链接
            skip_patterns = (
                "/tag/",
                "/category/",
                "/author/",
                "/page/",
                "/feed",
                ".pdf",
                "#",
                "javascript:",
                "/wp-json",
            )
            if any(p in full_url.lower() for p in skip_patterns):
                continue
            if not full_url.startswith(BASE_URL):
                continue
            if full_url in seen or full_url in (BASE_URL, LIST_URL):
                continue

            title = a.get_text(strip=True)
            if not title or len(title) < 10:
                for h in card.select("h1, h2, h3, h4"):
                    t = h.get_text(strip=True)
                    if len(t) > 10:
                        title = t
                        break
            if not title or len(title) < 10:
                continue

            # 英文关键词预过滤
            if not is_beef_related_en(title.lower(), skip_filter=False):
                continue

            seen.add(full_url)

            # 列表页尝试获取日期
            pub_time = ""
            time_el = card.select_one("time[datetime], .date, .publish-date, .entry-date")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                pub_time = self._normalize_date(raw)

            if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                self._last_article_date = pub_time

            if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                old_articles_in_page += 1
                continue

            self._count += 1
            found += 1

            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "dont_verify_ssl": True,
                    "title_fallback": title,
                    "pub_time_fallback": pub_time,
                },
                headers=self._get_default_headers(referer=response.url),
            )

        # 增量收口逻辑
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
            f"[{self.name}] 第 {response.meta.get('page', '?')} 页: "
            f"{found} 篇新文章，{old_articles_in_page} 篇历史文章，累计 {self._count}"
        )

    # ── 详情页解析 ────────────────────────────────────────────
    def parse_detail(self, response):
        title_fallback = response.meta.get("title_fallback", "")
        pub_time_fallback = response.meta.get("pub_time_fallback", "")

        soup = BeautifulSoup(response.text, "html.parser")

        title = ""
        summary = ""
        pub_time = ""

        # ① JSON-LD 优先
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

        # ② BS4 回退
        if not title:
            h1 = soup.find("h1")
            title = h1.get_text(strip=True) if h1 else title_fallback
            if not title or len(title) < 5:
                return

        if not pub_time:
            pub_time = pub_time_fallback
        if not pub_time:
            time_el = soup.select_one("time[datetime], .date, .publish-date, .entry-date")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                pub_time = self._normalize_date(raw)
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        if not summary:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            body = soup.select_one(
                "article, .article-body, .entry-content, .post-content, .content, .elementor-widget-theme-post-content"
            )
            if body:
                paras = body.find_all("p")
                text = " ".join(p.get_text(strip=True) for p in paras[:6] if p.get_text(strip=True))
                summary = text[:400]
        if not summary:
            summary = "DecisionNext 肉类行业分析，详情请点击原文。"
        if len(summary) > 400:
            summary = summary[:400] + "……"

        # 关键词二次过滤
        combined_text = (title + " " + summary).lower()
        if not is_beef_related_en(combined_text, skip_filter=False):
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
        """爬虫结束时保存状态"""
        self._save_crawl_state()

    # ── 工具方法 ──────────────────────────────────────────────
    @staticmethod
    def _normalize_date(raw: str) -> str:
        """将各种日期格式统一为 YYYY-MM-DD"""
        if not raw:
            return ""
        m = _ISO_DATE_RE.search(raw)
        if m:
            return m.group(1)
        # 美/英 mm/dd/yyyy 或 mm-dd-yyyy
        m = _US_DATE_RE.search(raw)
        if m:
            return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
        return ""
