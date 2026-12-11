"""
Portal do Agronegócio（巴西农业综合门户）Scrapy Spider

来源：https://www.portaldoagronegocio.com.br/
发布方：Portal do Agronegócio（巴西最大农业综合信息门户之一）

爬取策略：
  1. 同时抓取两个频道：/agronegocio（综合农业）和 /agricultura（种植业）
  2. 每个频道独立翻页（/page/N/ 或 &page=N）
  3. 进入详情页提取 JSON-LD 结构化数据（优先）或 BS4 解析
  4. 葡萄牙语关键词过滤（is_beef_related_pt）
  5. TranslatePipeline 负责翻译标题和摘要
  6. 增量模式：命中历史日期后收口停止翻页

特殊注意：
  - 巴西农业与畜牧业并重，/agronegocio 覆盖肉牛产业链（pecuária、abate、cotação do boi）
  - 站点为 Wordpress 架构，100+ 链接/列表页，JSON-LD 可靠
  - 巴西境内访问较快，海外需注意延迟（建议配合代理）
  - 葡萄牙语（pt-BR），关键词库已覆盖巴西特有术语（abiec、cepea、boi gordo 等）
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
    is_beef_related_pt,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.portaldoagronegocio.com.br"

# 两个目标频道（同时抓取）
SECTIONS = [
    ("agronegocio", f"{BASE_URL}/agronegocio"),
    ("agricultura", f"{BASE_URL}/agricultura"),
]

MAX_ARTICLES = 250
MAX_CONSECUTIVE_OLD_PAGES = 2
MAX_CONSECUTIVE_EMPTY_PAGES = 2

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
# 巴西常见日期 dd/mm/yyyy 或 dd-mm-yyyy
_BR_DATE_RE = re.compile(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})")


class PortalDoAgronegocioSpider(IndustryNewsBaseMixin, scrapy.Spider):
    """巴西农业综合门户爬虫"""

    name = "portaldoagronegocio"
    source = "Portal do Agronegócio（巴西）"
    category = "新闻"

    MAX_ARTICLES = MAX_ARTICLES
    accept_lang = "pt-BR,pt;q=0.9,en;q=0.8"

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
        self._stop_pagination = False
        self._consecutive_old_pages = 0
        self._consecutive_empty_pages = 0
        self._per_spider_limit = self.MAX_ARTICLES
        self._load_crawl_state()

    # ── 入口（同时抓取两个频道） ────────────────────────────────
    def start_requests(self):
        for sec_name, sec_url in SECTIONS:
            page = 1
            while self._count < self._get_max_articles():
                if self._stop_pagination:
                    break
                url = sec_url if page == 1 else f"{sec_url}/page/{page}/"
                yield scrapy.Request(
                    url,
                    callback=self.parse_list,
                    meta={
                        "dont_verify_ssl": True,
                        "page": page,
                        "sec_name": sec_name,
                        "sec_url": sec_url,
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
        sec_name = response.meta.get("sec_name", "unknown")

        # Wordpress / Elementor 常见结构
        articles = soup.select(
            "article, .post, .blog-post, .card, .entry-summary, .noticia, .materia, .reportagem, .article-item"
        )
        if not articles:
            # 宽泛回退
            articles = [a.parent for a in soup.select(f"a[href*='{sec_name}']") if len(a.get_text(strip=True)) > 15]

        for card in articles:
            if self._count >= self._get_max_articles():
                break

            a = card.select_one("h2 a, h3 a, h4 a, a[href*='portaldoagronegocio']")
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
                "/tags/",
                "/categoria/",
                "/categorias/",
                "/category/",
                "/categories/",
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
            if full_url in seen or full_url == BASE_URL:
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

            # 葡语关键词预过滤
            if not is_beef_related_pt(title.lower(), skip_filter=False):
                continue

            seen.add(full_url)

            # 列表页尝试获取日期
            pub_time = ""
            time_el = card.select_one("time[datetime], .date, .publish-date, .data-publicacao, .entry-date")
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
                logger.info(
                    f"[{self.name}] 频道 {sec_name} 第 {response.meta.get('page', '?')} 页无内容，可能频道已结束"
                )
        else:
            self._consecutive_empty_pages = 0

        logger.info(
            f"[{self.name}] [{sec_name}] 第 {response.meta.get('page', '?')} 页: "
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
            time_el = soup.select_one("time[datetime], .date, .publish-date, .data-publicacao")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                pub_time = self._normalize_date(raw)
        if not pub_time:
            # 巴西 dd/mm/yyyy 格式
            m = _BR_DATE_RE.search(soup.get_text(" ", strip=True)[:3000])
            if m:
                pub_time = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        if not summary:
            meta_desc = soup.find("meta", attrs={"name": "description"})
            if meta_desc:
                summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            body = soup.select_one(
                "article, .article-body, .entry-content, .post-content, .content, .materia, .corpo-noticia"
            )
            if body:
                paras = body.find_all("p")
                text = " ".join(p.get_text(strip=True) for p in paras[:6] if p.get_text(strip=True))
                summary = text[:400]
        if not summary:
            summary = "Portal do Agronegócio 巴西农业资讯，详情请点击原文。"
        if len(summary) > 400:
            summary = summary[:400] + "……"

        # 葡语关键词二次过滤
        combined_text = (title + " " + summary).lower()
        if not is_beef_related_pt(combined_text, skip_filter=False):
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
        # 巴西 dd/mm/yyyy
        m = _BR_DATE_RE.search(raw)
        if m:
            return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        return ""
