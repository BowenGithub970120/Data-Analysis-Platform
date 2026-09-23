"""
FEGASACRUZ / 玻利维亚肉牛新闻 Scrapy Spider

数据源调整说明：
  - 原 fegasacruz.com 官网 SSL 证书损坏（TLS EOF），无法直接抓取
  - 改用 publiagro.com.bo — 玻利维亚农牧专业媒体，持续报道 FEGASACRUZ 新闻
  - 备用：lostiempos.com/organizacion/federacion-ganaderos-santa-cruz-fegasacruz

爬取策略：
  1. publiagro.com.bo 新闻列表页翻页抓取
  2. 过滤关键词包含"FEGASACRUZ"或牛肉/肉牛相关
  3. 进详情页提取正文
  4. 西班牙语关键词过滤
  5. TranslatePipeline 负责翻译标题和摘要
"""

import logging
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import (
    is_beef_related_es,
    is_valid_article_url,
)
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.utils import parse_date_multi

logger = logging.getLogger(__name__)

# fegasacruz.com SSL 损坏，使用 publiagro.com.bo 替代
BASE_URL = "https://publiagro.com.bo"
# 搜索 fegasacruz 标签
NEWS_URL = "https://publiagro.com.bo/?s=fegasacruz"
# 直接肉牛/牛肉相关列表
# /category/ganaderia/ 存在 504 超时问题，改用主页 + 标签搜索页双路入口
CATTLE_URL = "https://publiagro.com.bo/"
CATTLE_URL_ALT = "https://publiagro.com.bo/?cat=ganaderia"

# 增加文章数限制，支持全量爬取
MAX_ARTICLES = 500  # 默认上限（调度器会通过 _per_spider_limit 覆盖）


class FegasacruzScrapySpider(BeefBaseMixin, scrapy.Spider):
    """玻利维亚肉牛 / FEGASACRUZ 相关新闻爬虫（via publiagro.com.bo）"""

    name = "fegasacruz"
    source = "FEGASACRUZ / Publiagro（玻利维亚）"
    category = "新闻"
    accept_lang = "es-BO,es;q=0.9,en;q=0.7"

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 30,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = MAX_ARTICLES

    # ── 入口 ────────────────────────────────────────────────
    def start_requests(self):
        for url in [NEWS_URL, CATTLE_URL]:
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta={"dont_verify_ssl": True},
                headers=self._get_default_headers(extra={"Accept-Encoding": "gzip, deflate"}),
            )

    # ── 列表页 ────────────────────────────────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles():
            return

        # 确保响应是文本（publiagro.com.bo 可能返回二进制/gzip压缩响应）
        text = self._ensure_text(response)
        soup = BeautifulSoup(text, "html.parser")
        seen = set()
        found = 0

        # publiagro.com.bo 不使用 <article> 标签，文章以 h2/h3 标题链接呈现
        # 选择器策略：先尝试 h3 a（首页结构），再回退到更宽泛的匹配
        card_candidates = []
        for sel in ["h3 a", "h2 a", ".entry-title a", "article a"]:
            found_cards = soup.select(sel)
            if found_cards:
                card_candidates = found_cards
                break

        for a in card_candidates:
            if self._count >= self._get_max_articles():
                break

            title = a.get_text(strip=True)
            href = a.get("href", "")
            if not title or not href:
                continue
            url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if url in seen:
                continue

            # 过滤非文章详情页链接
            if not is_valid_article_url(url):
                logger.debug(f"[{self.name}] 跳过非详情页链接: {url}")
                continue

            # 关键词过滤
            kw_pass = "fegasacruz" in title.lower() or "ganadero" in title.lower() or is_beef_related_es(title.lower())
            if not kw_pass:
                continue

            seen.add(url)

            # 日期（列表页直接读）
            pub_time = ""
            parent = a.find_parent(["div", "article", "li"])
            if parent:
                time_el = parent.select_one("time[datetime]")
                if time_el:
                    pub_time = parse_date_multi(time_el.get("datetime", "") or time_el.get_text())
            if not pub_time:
                pub_time = datetime.now().strftime("%Y-%m-%d")

            # 摘要（列表页）
            summary_es = ""
            if parent:
                summ_el = parent.select_one(".entry-summary, .excerpt, p")
                summary_es = summ_el.get_text(strip=True)[:200] if summ_el else ""

            self._count += 1
            found += 1

            yield scrapy.Request(
                url,
                callback=self.parse_detail,
                meta={
                    "dont_verify_ssl": True,
                    "title": title,
                    "pub_time": pub_time,
                    "summary_es": summary_es,
                },
                headers=self._get_default_headers(),
            )

        logger.info(f"[{self.name}] {response.url}: {found} 条，累计 {self._count}")

        # 翻页（WordPress 标准翻页）
        if found and self._count < self._get_max_articles():
            next_link = soup.select_one("a.next.page-numbers, .nav-previous a, a[rel='next']")
            if next_link:
                next_url = next_link.get("href", "")
                if next_url:
                    yield scrapy.Request(
                        next_url,
                        callback=self.parse_list,
                        meta={"dont_verify_ssl": True},
                        headers=self._get_default_headers(extra={"Accept-Encoding": "gzip, deflate"}),
                    )

    # ── 详情页 ────────────────────────────────────────────────
    @staticmethod
    def _ensure_text(response) -> str:
        """确保响应体被解码为文本（处理 gzip 压缩 / 二进制响应）"""
        if hasattr(response, "text"):
            return response.text
        import gzip as _gzip

        body = response.body or b""
        try:
            body = _gzip.decompress(body)
        except Exception:
            pass
        return body.decode("utf-8", errors="replace")

    def parse_detail(self, response):
        title = response.meta.get("title", "")
        pub_time = response.meta.get("pub_time", "")
        summary_fb = response.meta.get("summary_es", "")

        text = self._ensure_text(response)
        soup = BeautifulSoup(text, "html.parser")

        # 提取正文摘要
        summary = ""
        for sel in [".entry-content", "article .post-content", "main article", "div.content"]:
            el = soup.select_one(sel)
            if el:
                paras = [p.get_text(strip=True) for p in el.select("p") if len(p.get_text(strip=True)) > 40]
                if paras:
                    summary = " ".join(paras[:3])[:400]
                    break
        if not summary:
            summary = summary_fb

        if not self._is_within_date_range(pub_time):
            return

        item = ArticleItem(
            title=title,
            url=response.url,
            source=self.source,
            category=self.category,
            summary=summary,
            publish_time=pub_time or datetime.now().strftime("%Y-%m-%d"),
            product_type="",
        )
        yield item
