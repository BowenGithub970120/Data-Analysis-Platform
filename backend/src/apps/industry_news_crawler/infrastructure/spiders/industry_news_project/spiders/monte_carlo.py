"""
Radio Monte Carlo CX20-AM930（乌拉圭）Scrapy Spider

来源：https://www.radiomontecarlo.com.uy
频道：Nacionales（农牧新闻混编于此，标签"Agro"）+ Empresas（企业/农业商业）

爬取策略：
  1. 同时抓 Nacionales 和 Empresas 两个栏目列表页
  2. 续抓 /articulos/?pagina=N 存档分页（链式翻页，连续旧页/空页即停）
  3. 文章 URL 自带日期（/YYYY/MM/DD/<section>/<slug>/），直接解析
  4. 进入详情页提取 JSON-LD 或 BS4 解析
  5. 西班牙语关键词过滤
  6. TranslatePipeline 负责翻译标题和摘要

注意：
  - 无独立 /rurales/ 栏目（实测 403），农牧新闻在 Nacionales 下
  - 列表页静态 HTML（HTTP 200，普通 Chrome UA 即可访问）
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

BASE_URL = "https://www.radiomontecarlo.com.uy"
LIST_URLS = [
    f"{BASE_URL}/nacionales/",
    f"{BASE_URL}/empresas/",
]
# 存档分页（pagina 从 1 开始，每页约 19 篇文章）
ARCHIVE_URL = f"{BASE_URL}/articulos/"

MAX_ARTICLES = 200
MAX_CONSECUTIVE_EMPTY_PAGES = 2
MAX_CONSECUTIVE_OLD_PAGES = 2
# 存档翻页硬上限（防站点循环返回重复内容导致无限翻页）
MAX_ARCHIVE_PAGES = 30

# 文章 URL 模式：/YYYY/MM/DD/<section>/<slug>/
_ARTICLE_URL_RE = re.compile(r"^(\d{4})/(\d{2})/(\d{2})/(nacionales|empresas|deportes|internacionales)/")

_MONTHS_ES = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}


def _parse_es_date(text: str) -> str:
    """解析西语日期（"lunes, 30 de Noviembre de 2026"）→ YYYY-MM-DD"""
    m = re.search(r"(\d{1,2})\s+de\s+([A-Za-zÁ-ú]+)\s+de\s+(\d{4})", text or "")
    if m:
        month = _MONTHS_ES.get(m.group(2).lower().strip())
        if month:
            return f"{m.group(3)}-{month:02d}-{int(m.group(1)):02d}"
    return ""


class MonteCarloScrapySpider(IndustryNewsBaseMixin, scrapy.Spider):
    """Radio Monte Carlo（乌拉圭）新闻爬虫"""

    name = "monte_carlo"
    source = "Radio Monte Carlo（乌拉圭）"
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
        self._consecutive_old_pages = 0
        self._stop_pagination = False
        self._per_spider_limit = self.MAX_ARTICLES
        self._seen_urls: set[str] = set()  # 跨页去重：栏目页与存档页文章大量重叠
        self._load_crawl_state()

    def start_requests(self):
        for i, list_url in enumerate(LIST_URLS):
            yield scrapy.Request(
                list_url,
                callback=self.parse_list,
                meta={"dont_verify_ssl": True, "section": list_url},
                headers=self._get_default_headers(referer=BASE_URL + "/"),
            )
        # 存档分页第 1 页（后续页由 parse_list 链式续抓）
        yield scrapy.Request(
            f"{ARCHIVE_URL}?pagina=1&zona=0",
            callback=self.parse_list,
            meta={"dont_verify_ssl": True, "pagina": 1},
            headers=self._get_default_headers(referer=BASE_URL + "/"),
        )

    def parse_list(self, response):
        if self._count >= self._get_max_articles() or self._stop_pagination:
            return

        soup = BeautifulSoup(response.text, "html.parser")
        found = 0
        old_articles_in_page = 0
        dup_articles_in_page = 0

        for a in soup.find_all("a", href=True):
            if self._count >= self._get_max_articles():
                break

            href = a["href"].strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            # 仅匹配主域带日期的文章链接
            if not full_url.startswith("https://www.radiomontecarlo.com.uy/"):
                continue
            path = full_url.replace("https://www.radiomontecarlo.com.uy/", "").split("?")[0].split("#")[0]
            m = _ARTICLE_URL_RE.match(path)
            if not m:
                continue
            # 跨页去重：栏目页与存档页文章大量重叠，重复链接不计入任何计数
            if full_url in self._seen_urls:
                dup_articles_in_page += 1
                continue
            self._seen_urls.add(full_url)

            # URL 自带发布日期（先于标题判定：存档页锚文本常过短，
            # 但日期/旧文收口必须照常计数）
            pub_time = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"

            if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                self._last_article_date = pub_time

            if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                old_articles_in_page += 1
                continue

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
                # URL slug 兜底（/YYYY/MM/DD/<section>/<长标题slug>/）
                slug = path.rstrip("/").split("/")[-1]
                if len(slug) > 10:
                    title = slug.replace("-", " ")
            if not title or len(title) < 10:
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

        # ── 存档分页续抓与增量收口 ──────────────────────────────
        pagina = response.meta.get("pagina")
        if pagina is not None and not self._stop_pagination:
            # 连续旧页（该页全部文章都早于上次爬取日期）达到阈值 → 停止翻页
            if self._incremental_mode and found == 0 and old_articles_in_page > 0:
                self._consecutive_old_pages += 1
                if self._consecutive_old_pages >= MAX_CONSECUTIVE_OLD_PAGES:
                    self._stop_pagination = True
                    logger.info("[monte_carlo] 连续历史页达到阈值，停止翻页")
            else:
                self._consecutive_old_pages = 0

            # 空页（连重复链接都没有，即超出存档范围）达到阈值 → 关闭爬虫
            if found == 0 and old_articles_in_page == 0 and dup_articles_in_page == 0:
                self._consecutive_empty_pages += 1
                if self._consecutive_empty_pages >= MAX_CONSECUTIVE_EMPTY_PAGES:
                    self.crawler.engine.close_spider(self, "no_more_content")
                    return
            else:
                self._consecutive_empty_pages = 0

            # 硬上限 / 未收口 → 续抓下一页
            if not self._stop_pagination and pagina < MAX_ARCHIVE_PAGES and self._count < self._get_max_articles():
                yield scrapy.Request(
                    f"{ARCHIVE_URL}?pagina={pagina + 1}&zona=0",
                    callback=self.parse_list,
                    meta={"dont_verify_ssl": True, "pagina": pagina + 1},
                    headers=self._get_default_headers(referer=response.url),
                )
            elif pagina >= MAX_ARCHIVE_PAGES:
                logger.info(f"[monte_carlo] 已达存档翻页上限 {MAX_ARCHIVE_PAGES} 页，停止")

        logger.info(
            f"[monte_carlo] {response.url}: {found} 篇新文章，"
            f"{old_articles_in_page} 篇历史文章，{dup_articles_in_page} 篇重复链接，累计 {self._count}"
        )

    def parse_detail(self, response):
        title_fallback = response.meta.get("title_fallback", "")
        pub_time_fallback = response.meta.get("pub_time_fallback", "")

        soup = BeautifulSoup(response.text, "html.parser")

        title = title_fallback
        summary = ""
        pub_time = pub_time_fallback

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
                    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", pub_raw)
                    if m:
                        pub_time = m.group(0)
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
                m = re.search(r"(\d{4})-(\d{2})-(\d{2})", time_el.get("datetime", "") or time_el.get_text(strip=True))
                if m:
                    pub_time = m.group(0)
        if not pub_time:
            pub_time = _parse_es_date(soup.get_text(" ", strip=True)[:3000])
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
        if not summary:
            summary = "Radio Monte Carlo 乌拉圭新闻资讯，详情请点击原文。"
        if len(summary) > 400:
            summary = summary[:400] + "……"

        if not self._is_relevant(title + " " + summary):
            return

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

    def _is_relevant(self, text: str) -> bool:
        return is_beef_related_es(text.lower())

    def spider_closed(self, reason):
        """爬虫结束时保存状态"""
        self._save_crawl_state()
