"""
INAC（乌拉圭国家肉类研究所）Scrapy Spider

来源：https://www.inac.uy
频道：新闻 / 市场行情 / 统计数据

爬取策略：
  1. 同时请求新闻列表页和市场行情页（两个入口）
  2. 进入详情页提取完整内容
  3. 西班牙语关键词过滤
  4. TranslatePipeline 负责翻译标题和摘要

注意：
  - INAC 官网为西班牙语，部分页面有防爬，需代理
  - 日期格式：DD/MM/YYYY（乌拉圭惯用）
  - inac.uy 有自签证书，设 dont_verify_ssl=True
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from beef_crawler.scrapy_spiders.beef_project.beef_keywords import is_beef_related_es
from beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin
from beef_crawler.scrapy_spiders.beef_project.utils import parse_date_multi

logger = logging.getLogger(__name__)

BASE_URL = "https://www.inac.uy"
# 2026-07 更新: 原 innovaportal 动态页面已无法直接抓取（Java Portal 动态加载）
# 改用 INAC 可用的静态存档页面入口
# 新闻存档: /innovaportal/v/26801/37/innova.bs/noticias
# 市场指标: /innovaportal/v/5488/10/innova.front/indicadores-del-mercado.html (可能仍为动态)
NEWS_URL = "https://www.inac.uy/innovaportal/v/26801/37/innova.bs/noticias"
MARKET_URL = "https://www.inac.uy/innovaportal/v/5488/10/innova.front/indicadores-del-mercado.html"

# 增加文章数限制，支持全量爬取
MAX_ARTICLES = 500  # 默认上限（调度器会通过 _per_spider_limit 覆盖）


class InacScrapySpider(BeefBaseMixin, scrapy.Spider):
    """INAC 乌拉圭国家肉类研究所爬虫"""

    name = "inac"
    source = "INAC（乌拉圭）"
    category = "数据报告"
    accept_lang = "es-UY,es;q=0.9,en;q=0.7"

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

    # ── 入口：新闻列表 + 市场行情 ────────────────────────────
    def start_requests(self):
        for url, cat in [(NEWS_URL, "新闻"), (MARKET_URL, "数据报告")]:
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta={
                    "dont_verify_ssl": True,
                    "category": cat,
                },
                headers=self._get_default_headers(referer=BASE_URL + "/"),
            )

    # ── 列表页解析 ────────────────────────────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles():
            return

        category = response.meta.get("category", "新闻")
        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0

        # INAC 列表页通常是 <ul class="noticias"> 或 <div class="lista-noticias">
        # 宽泛选择：所有含 /noticias/ 或 /indicadores/ 的链接
        link_selectors = [
            "a[href*='/noticias/']",
            "a[href*='/indicadores-del-mercado/']",
            "a[href*='/precios/']",
            "a[href*='/estadisticas/']",
            ".lista-noticias a",
            ".news-list a",
            "article a",
            ".entry-title a",
        ]

        links = []
        for sel in link_selectors:
            links = soup.select(sel)
            if links:
                break

        # 如果仍然没找到，取所有站内文章链接
        if not links:
            links = [
                a
                for a in soup.select("a[href]")
                if "/inac.uy" in a.get("href", "")
                or (a.get("href", "").startswith("/") and len(a.get_text(strip=True)) > 15)
            ]

        for a in links:
            if self._count >= self._get_max_articles():
                break

            href = a.get("href", "").strip()
            if not href:
                continue

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full_url in seen or full_url in (BASE_URL, NEWS_URL, MARKET_URL):
                continue

            title = a.get_text(strip=True)
            if not title or len(title) < 8:
                # 查父节点 h 标签
                for h in a.find_parent().select("h1,h2,h3,h4") if a.find_parent() else []:
                    t = h.get_text(strip=True)
                    if len(t) > 8:
                        title = t
                        break

            if not title:
                continue

            if not is_beef_related_es(title.lower()) and not _is_inac_relevant(full_url):
                continue

            seen.add(full_url)
            self._count += 1
            found += 1

            # 列表页尝试获取日期
            pub_time = ""
            parent = a.find_parent()
            if parent:
                for txt in parent.stripped_strings:
                    if re.search(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4}", txt):
                        pub_time = parse_date_multi(txt)
                        break

            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "dont_verify_ssl": True,
                    "title_fallback": title,
                    "pub_time_fallback": pub_time,
                    "category": category,
                },
                headers=self._get_default_headers(referer=response.url),
            )

        logger.info(f"[inac] 列表 {response.url}: {found} 篇通过筛选，累计 {self._count}")

    # ── 详情页解析 ────────────────────────────────────────────
    def parse_detail(self, response):
        title_fallback = response.meta.get("title_fallback", "")
        pub_time_fallback = response.meta.get("pub_time_fallback", "")
        category = response.meta.get("category", "新闻")

        soup = BeautifulSoup(response.text, "html.parser")

        # 标题
        h1 = soup.find("h1")
        title = h1.get_text(strip=True) if h1 else title_fallback
        if not title:
            return

        # 发布时间
        pub_time = pub_time_fallback
        if not pub_time:
            time_el = soup.select_one("time[datetime], .fecha, .date, .publish-date, span.date")
            if time_el:
                raw = time_el.get("datetime", "") or time_el.get_text(strip=True)
                pub_time = parse_date_multi(raw)
        if not pub_time:
            # 从正文中提取
            for txt in soup.stripped_strings:
                if re.search(r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4}", txt):
                    pub_time = parse_date_multi(txt)
                    break
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        # 摘要
        summary = ""
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            summary = meta_desc.get("content", "").strip()[:400]
        if not summary:
            for sel in [
                ".contenido",
                ".article-body",
                ".entry-content",
                ".nota-contenido",
                "article .body",
                ".cuerpo",
                "#contenidoCentral",
                ".innova-noticia",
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
            summary = "INAC 乌拉圭肉类市场资讯，详情请点击原文。"

        item = ArticleItem(
            title=title,
            url=response.url,
            source=self.source,
            category=category,
            summary=summary,
            publish_time=pub_time,
            product_type="",
        )
        yield item


def _is_inac_relevant(url: str) -> bool:
    """INAC URL 路径本身就可以判断是否相关（肉类机构特定路径）"""
    patterns = [
        "/noticias/",
        "/indicadores/",
        "/precios/",
        "/estadisticas/",
        "/exportacion/",
        "/hacienda/",
        "/frigorificos/",
        "/mercado/",
    ]
    url_lower = url.lower()
    return any(p in url_lower for p in patterns)
