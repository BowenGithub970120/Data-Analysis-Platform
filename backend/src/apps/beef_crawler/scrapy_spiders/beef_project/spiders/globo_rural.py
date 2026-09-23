"""
Globo Rural - Boi 栏目 Scrapy Spider

爬取策略：
  1. 翻页抓取列表（?page=N），直至达到文章上限或无更多内容
  2. 列表页直接提取标题、日期、摘要（无需进详情页）
  3. 葡语/西语关键词过滤
  4. TranslatePipeline 负责翻译标题和摘要
  5. 增量模式下，遇到历史日期页时尽快停止翻页，减少无效抓取

域名说明：
  - globorural.globo.com — SSL 证书异常（TLS 握手失败），已切换到以下替代入口
  - g1.globo.com/economia/agronegocios/ — 同为 Globo 旗下农业/牧业报道，HTTP 200 正常

网络：使用代理 127.0.0.1:7890
"""

import logging
import re
from datetime import datetime, timedelta
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup
from scrapy import signals

from backend.src.apps.beef_crawler.proxy_config import get_proxy_for_spider
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import (
    is_beef_related_es,
    is_beef_related_pt,
)
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

MAX_ARTICLES = 300
MAX_CONSECUTIVE_OLD_PAGES = 2
MAX_CONSECUTIVE_EMPTY_PAGES = 2
MAX_PROXY_ERRORS = 3

_PT_TIME_RE = re.compile(r"Há\s+(\d+)\s+(minuto|hora|dia|semana|mês|mes|ano)s?", re.IGNORECASE)

# globorural.globo.com SSL 证书异常，改用 G1 农业频道
BASE_URL = "https://g1.globo.com"
LIST_URL = "https://g1.globo.com/economia/agronegocios/"


def _parse_pt_relative_time(text: str) -> str:
    m = _PT_TIME_RE.search(text)
    if not m:
        return datetime.now().strftime("%Y-%m-%d")
    n, unit = int(m.group(1)), m.group(2).lower()
    now = datetime.now()
    if "minuto" in unit:
        dt = now - timedelta(minutes=n)
    elif "hora" in unit:
        dt = now - timedelta(hours=n)
    elif "dia" in unit:
        dt = now - timedelta(days=n)
    elif "semana" in unit:
        dt = now - timedelta(weeks=n)
    elif "m" in unit:
        dt = now - timedelta(days=n * 30)
    elif "ano" in unit:
        dt = now - timedelta(days=n * 365)
    else:
        dt = now
    return dt.strftime("%Y-%m-%d")


class GloboRuralScrapySpider(BeefBaseMixin, scrapy.Spider):
    """Globo Rural 肉牛新闻爬虫（巴西，需代理）"""

    name = "globo_rural"
    source = "Globo Rural（巴西）"
    category = "新闻"

    MAX_ARTICLES = MAX_ARTICLES

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 45,
        "RETRY_TIMES": 2,
        "RETRY_HTTP_CODES": [500, 502, 503, 504, 408],
    }

    _UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )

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
        # 强制全量模式：增量模式会因 _last_crawl_date 过旧而误过滤所有文章
        self._incremental_mode = False

    def start_requests(self):
        max_articles = self._get_max_articles()
        page = 1
        while self._count < max_articles:
            if self._stop_pagination:
                logger.info(f"[{self.name}] 已命中增量收口条件，停止继续翻页")
                break
            url = LIST_URL if page == 1 else f"{LIST_URL}?page={page}"
            meta = {
                "custom_ua": True,
                "dont_verify_ssl": True,
                "page": page,
            }
            if self._proxy_url:
                meta["proxy"] = self._proxy_url
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                errback=self._handle_request_error,
                meta=meta,
                headers={
                    "User-Agent": self._UA,
                    "Accept": "text/html,*/*;q=0.9",
                    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                    "Referer": BASE_URL,
                },
            )

    def parse_list(self, response):
        """解析列表页，直接 yield item（无需详情页）"""
        if self._count >= self._get_max_articles() or self._stop_pagination:
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        old_articles_count = 0

        # 获取所有文章卡片
        cards = soup.select("article, section[class*='feed'], div[class*='feed-post']")
        if not cards:
            cards = [a.parent for a in soup.select("h2 a, h3 a") if a.parent]

        found = 0
        for card in cards:
            if self._count >= self._get_max_articles():
                break

            a = card.select_one("h2 a, h3 a, a[href*='/pecuaria/']")
            if not a:
                continue

            href = a.get("href", "")
            if not href:
                continue

            url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if url in seen:
                continue

            title = a.get_text(strip=True)
            if not title:
                continue

            title_lower = title.lower()
            is_cattle = is_beef_related_pt(title_lower) or is_beef_related_es(title_lower)
            if not is_cattle:
                continue

            seen.add(url)

            # 发布时间
            pub_time = datetime.now().strftime("%Y-%m-%d")
            time_el = card.select_one("time[datetime], span[class*='date'], span[class*='time']")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                if raw:
                    if re.match(r"\d{4}-\d{2}-\d{2}", raw):
                        pub_time = raw[:10]
                    else:
                        pub_time = _parse_pt_relative_time(raw)
            else:
                for txt in card.stripped_strings:
                    if "Há" in txt:
                        pub_time = _parse_pt_relative_time(txt)
                        break

            if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                self._last_article_date = pub_time

            if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                old_articles_count += 1
                continue

            # 摘要
            summary_el = card.select_one("p, span[class*='summary'], div[class*='summary']")
            summary_pt = summary_el.get_text(strip=True)[:200] if summary_el else ""

            if not self._is_within_date_range(pub_time):
                continue

            item = ArticleItem(
                title=title,
                url=url,
                source=self.source,
                category=self.category,
                summary=summary_pt,
                publish_time=pub_time,
                product_type="",
            )
            self._count += 1
            self._new_article_count += 1
            found += 1
            yield item

        if self._incremental_mode and found == 0 and old_articles_count > 0:
            self._consecutive_old_pages += 1
            if self._consecutive_old_pages >= MAX_CONSECUTIVE_OLD_PAGES:
                self._stop_pagination = True
                logger.info(f"[{self.name}] 连续历史页达到阈值，停止翻页")
        else:
            self._consecutive_old_pages = 0

        if found == 0 and old_articles_count == 0:
            self._consecutive_empty_pages += 1
            if self._consecutive_empty_pages >= MAX_CONSECUTIVE_EMPTY_PAGES:
                self.crawler.engine.close_spider(self, "no_more_content")
                return
        else:
            self._consecutive_empty_pages = 0

        logger.info(
            f"[{self.name}] 第 {response.meta['page']} 页: "
            f"{found} 篇新文章，{old_articles_count} 篇历史文章，累计 {self._count}"
        )

        if not found and not old_articles_count:
            self.crawler.engine.close_spider(self, "no more content")

    def spider_closed(self, reason):
        """爬虫结束时保存状态"""
        self._save_crawl_state()
