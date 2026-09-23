"""
USDA FAS (fas.usda.gov) Scrapy Spider

爬取策略：
  1. 列表页翻页（&page=N），直至达到文章上限或无更多内容
  2. 列表页提取报告卡片（.c-view__row > .c-card），含标题、日期、摘要
  3. 进入摘要页提取真实报告链接（gain.fas.usda.gov / PDF）
  4. 标题和摘要通过 TranslatePipeline 翻译为中文
  5. 增量模式下，遇到已抓取日期的内容后尽快收口，减少无效翻页与详情请求

网络：
  - 使用 curl_cffi 模拟 Chrome TLS 指纹（绕过 Akamai WAF）
  - 通过本地代理 http://127.0.0.1:7890 访问（需本地 Clash/V2Ray 运行）
"""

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
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.utils import normalize_date

logger = logging.getLogger(__name__)


class UsdaFasScrapySpider(BeefBaseMixin, scrapy.Spider):
    """USDA 外国农业服务局爬虫"""

    name = "usda_fas"
    source = "USDA外国农业服务局"
    category = "研究报告"

    BASE_URL = "https://www.fas.usda.gov"
    LIST_URL = "https://www.fas.usda.gov/data/search?recent_report_type=All&commodity=Beef+and+Veal"

    MAX_ARTICLES = 500

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 2,  # USDA 反爬较强，降低并发
        "DOWNLOAD_TIMEOUT": 30,
    }

    _UA = (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        crawler.signals.connect(spider.spider_closed, signal=signals.spider_closed)
        return spider

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._article_count = 0
        self._new_article_count = 0
        self._last_article_date = ""
        self._last_crawl_date = ""
        self._incremental_mode = True
        self._stop_pagination = False
        self._per_spider_limit = self.MAX_ARTICLES
        self._proxy = get_proxy_for_spider(self.name)
        self._load_crawl_state()
        # 强制全量模式：增量模式会因 _last_crawl_date 过旧而误过滤所有文章
        self._incremental_mode = False

    def start_requests(self):
        use_proxy = bool(self._proxy)  # 有代理就用，没有就直连
        max_articles = self._get_max_articles()
        page = 0

        while self._article_count < max_articles:
            if self._stop_pagination:
                logger.info(f"[{self.name}] 已命中增量收口条件，停止继续翻页")
                break
            url = self.LIST_URL if page == 0 else f"{self.LIST_URL}&page={page}"

            meta = {
                "use_curl_cffi": True,
                "custom_ua": True,
                "impersonate": "chrome124",
                "page": page,
                "dont_verify_ssl": True,
            }

            if use_proxy:
                meta["proxies"] = self._proxy

            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta=meta,
                headers={"User-Agent": self._UA},
                dont_filter=False,
            )
            page += 1

    def parse_list(self, response):
        """解析列表页，提取报告卡片（带异常处理）"""
        try:
            if self._stop_pagination:
                return

            soup = BeautifulSoup(response.text, "html.parser")

            rows = soup.select(".c-view__row") or soup.select(".c-card")
            found = 0
            old_articles_in_page = 0

            max_articles = self._get_max_articles()
            for row in rows:
                if self._article_count >= max_articles:
                    logger.info(f"[{self.name}] 已达到限制数量 {max_articles}，停止处理")
                    return

                item_data = self._parse_card(row)
                if not item_data:
                    continue

                pub_time = item_data.get("pub_time") or ""
                if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                    self._last_article_date = pub_time

                if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                    old_articles_in_page += 1
                    continue

                found += 1
                self._article_count += 1

                # 进入摘要页获取报告链接
                meta = {
                    "use_curl_cffi": True,
                    "custom_ua": True,
                    "impersonate": "chrome124",
                    "item_data": item_data,
                    "dont_verify_ssl": True,
                }

                # 如果列表页用了代理，详情页也用
                if "proxies" in response.meta:
                    meta["proxies"] = response.meta["proxies"]

                yield scrapy.Request(
                    item_data["detail_url"],
                    callback=self.parse_detail,
                    meta=meta,
                    headers={"User-Agent": self._UA},
                )

            if self._incremental_mode and found == 0 and old_articles_in_page > 0:
                self._stop_pagination = True
                logger.info(f"[{self.name}] 当前页均为历史文章，增量收口停止翻页")

            logger.info(
                f"[{self.name}] 列表页第 {response.meta['page'] + 1} 页: "
                f"{found} 篇新文章，{old_articles_in_page} 篇历史文章"
            )
        except Exception as e:
            logger.error(f"[{self.name}] parse_list 异常（页 {response.meta['page'] + 1}）: {e}", exc_info=True)

    def parse_detail(self, response):
        """解析摘要页，提取真实报告链接（带异常处理）"""
        try:
            item_data = response.meta["item_data"]
            soup = BeautifulSoup(response.text, "html.parser")

            # 提取报告链接
            report_url = self._extract_report_link(soup, item_data["detail_url"])

            # 尝试补充摘要
            if not item_data.get("summary_en"):
                for sel in [".field--name-body .field__item", ".field--name-body", "article p"]:
                    el = soup.select_one(sel)
                    if el:
                        text = el.get_text(strip=True)
                        if len(text) > 30:
                            item_data["summary_en"] = text[:400]
                            break

            # 提取所有PDF链接
            pdf_urls = []
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if href.lower().endswith(".pdf"):
                    if href.startswith("http"):
                        pdf_urls.append(href)
                    else:
                        pdf_urls.append(urljoin(self.BASE_URL, href))

            # 更新最新文章日期
            pub_time = item_data.get("pub_time", datetime.now().strftime("%Y-%m-%d"))
            if pub_time > self._last_article_date:
                self._last_article_date = pub_time

            if not self._is_within_date_range(pub_time):
                return

            item = ArticleItem(
                title=item_data.get("title_en", ""),  # 待翻译
                url=report_url,
                source=self.source,
                category=self.category,
                summary=item_data.get("summary_en", ""),  # 待翻译
                publish_time=pub_time,
                product_type="",
                pdf_urls=pdf_urls,
            )
            self._new_article_count += 1
            yield item
        except Exception as e:
            logger.error(f"[{self.name}] parse_detail 异常: {e}", exc_info=True)

    def spider_closed(self, reason):
        """爬虫关闭时保存增量爬取状态"""
        self._save_crawl_state()

    # ── 解析工具 ──────────────────────────────────────────────

    def _parse_card(self, card) -> dict | None:
        """解析单个报告卡片"""
        _skip_paths = {
            "/data",
            "/data/search",
            "/data/commodities",
            "/data/scheduled-reports",
            "/data/databases-applications",
            "/data/geospatial",
            "/data/trade",
        }

        a = card.select_one(".c-card__url, a.c-card__url") or card.select_one("a[href^='/data/']")
        if not a:
            return None

        href = a.get("href", "")
        if not href or not href.startswith("/data/") or href in _skip_paths:
            return None

        detail_url = urljoin(self.BASE_URL, href)

        h3 = card.select_one(".c-card__title, h3, h2")
        title_en = h3.get_text(strip=True) if h3 else a.get_text(strip=True)

        if not is_beef_related_en(title_en):
            return None

        time_tag = card.select_one("time[datetime], .c-card__date time, time")
        pub_time = ""
        if time_tag:
            raw = time_tag.get("datetime", "") or time_tag.get_text(strip=True)
            pub_time = self._normalize_date(raw)

        content_el = card.select_one(".c-card__content")
        summary_en = content_el.get_text(strip=True)[:400] if content_el else ""

        return {
            "detail_url": detail_url,
            "title_en": title_en,
            "pub_time": pub_time,
            "summary_en": summary_en,
        }

    def _extract_report_link(self, soup, fallback_url: str) -> str:
        """从摘要页提取真实报告链接"""
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "gain.fas.usda.gov" in href and len(href) > len("https://gain.fas.usda.gov/"):
                return href
            if "newgainapi" in href:
                return href

        for a in soup.find_all("a", href=True):
            href = a["href"]
            if href.lower().endswith(".pdf"):
                return href if href.startswith("http") else urljoin(self.BASE_URL, href)

        for el in soup.find_all(string=re.compile(r"Link\s+to\s+report", re.I)):
            parent = el.parent
            for ancestor in [parent, parent.parent if parent else None]:
                if ancestor is None:
                    break
                a = ancestor.find("a", href=True)
                if a and a["href"]:
                    href = a["href"]
                    return href if href.startswith("http") else urljoin(self.BASE_URL, href)

        return fallback_url

    @staticmethod
    def _normalize_date(raw: str) -> str:
        return normalize_date(raw)
