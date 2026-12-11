"""
USMEF 美国肉类出口协会中文站 Scrapy Spider

来源：https://www.usmef.org.cn/mgrpxz/index_23.aspx
发布方：美国肉类出口协会（U.S. Meat Export Federation）

爬取策略：
  1. 从 /mgrpxz/index_23.aspx 抓取最新行业信息下载列表
  2. 列表页直接提取 PDF 链接（老式 ASP.NET 站点，无需进详情页）
  3. 标题从 PDF 链接文本解析（如 "2026年12月4日美国红肉新闻纵览"）
  4. 日期从文件名/链接文本中提取（支持 YYYY年MM月DD日 或 YYYYMMDD 格式）
  5. 中文关键词过滤（is_beef_related_zh）
  6. 中文源无需翻译

特殊注意：
  - USMEF 中文站以 PDF 形式发布周报/月报（如"美国红肉新闻纵览"、"美国肉类市场月报"）
  - 部分 PDF 文件名含中文日期格式，需特殊解析
  - ASP.NET 站点可能需要 __doPostback 翻页参数，需观察实际 HTML 结构
  - 该站对中文爬虫友好，但频率不宜过高
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin, urlparse

import scrapy
from bs4 import BeautifulSoup
from scrapy import signals

from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.industry_keywords import (
    is_beef_related_zh,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.usmef.org.cn"
LIST_URLS = [
    f"{BASE_URL}/mgrpxz/index_23.aspx",  # 最新行业信息
    f"{BASE_URL}/mgrpxz/index_24.aspx",  # 可能的其他栏目
]

MAX_ARTICLES = 200

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
# 中文日期格式：YYYY年MM月DD日
_CN_DATE_RE = re.compile(r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日?")
# 紧凑格式：YYYYMMDD 或 YYYY-MM-DD 或 YYYY_MM_DD
_COMPACT_DATE_RE = re.compile(r"(20\d{2})[-_年]?\s*(\d{1,2})[-_月]?\s*(\d{1,2})[日]?")


class UsmefCnSpider(IndustryNewsBaseMixin, scrapy.Spider):
    """USMEF 美国肉类出口协会中文站爬虫"""

    name = "usmef_cn"
    source = "USMEF美国肉类出口协会（中文）"
    category = "研究报告"
    needs_translate = False  # 中文源无需翻译
    accept_lang = "zh-CN,zh;q=0.9"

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
        self._per_spider_limit = self.MAX_ARTICLES
        self._load_crawl_state()

    # ── 入口 ────────────────────────────────────────────────
    def start_requests(self):
        for list_url in LIST_URLS:
            yield scrapy.Request(
                list_url,
                callback=self.parse_list,
                meta={"dont_verify_ssl": True},
                headers=self._get_default_headers(referer=BASE_URL + "/"),
            )

    # ── 列表页解析（直接在列表页产出 Item） ─────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles():
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0

        # ASP.NET GridView 结构：通常 <table> 内含 <a> 链接
        # 也可能是现代模板的 <div> + <a>
        pdf_links = []
        all_links = soup.find_all("a", href=True)

        for a in all_links:
            href = a.get("href", "").strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(response.url, href)
            pdf_links.append((a, full_url))

        logger.info(f"[{self.name}] 发现 {len(pdf_links)} 个链接")

        for a_tag, link_url in pdf_links:
            if self._count >= self._get_max_articles():
                break
            if link_url in seen:
                continue
            seen.add(link_url)

            # 过滤：只关心 PDF 和 aspx 详情页
            if not (link_url.lower().endswith(".pdf") or link_url.lower().endswith(".aspx")):
                continue

            # 标题：优先 a 标签文本
            title = a_tag.get_text(strip=True)
            if not title or len(title) < 4:
                # 回退到 href 中的文件名
                filename = urlparse(link_url).path.rsplit("/", 1)[-1]
                title = filename.replace(".pdf", "").replace(".aspx", "")
                # URL 解码
                from urllib.parse import unquote

                title = unquote(title)
            if not title or len(title) < 4:
                continue

            # 关键词过滤（中文）
            if not is_beef_related_zh(title, skip_filter=False):
                continue

            # 日期提取
            pub_time = self._extract_date(title, link_url)
            if not pub_time:
                # 尝试从父元素文本提取
                parent_text = a_tag.parent.get_text(" ", strip=True) if a_tag.parent else ""
                pub_time = self._extract_date(parent_text, "")
            if not pub_time:
                pub_time = datetime.now().strftime("%Y-%m-%d")

            # summary
            summary = f"{title}。来源：{self.source}。"
            if len(summary) > 400:
                summary = summary[:400] + "……"

            # 确定下载链接（如果是 .aspx 详情页，需要 href 包含 .pdf 才进）
            final_url = link_url
            pdf_urls = []
            if link_url.lower().endswith(".pdf"):
                pdf_urls = [link_url]

            if pub_time and (not self._last_article_date or pub_time > self._last_article_date):
                self._last_article_date = pub_time

            if self._incremental_mode and pub_time and self._last_crawl_date and pub_time <= self._last_crawl_date:
                continue

            if not self._is_within_date_range(pub_time):
                continue

            self._count += 1
            found += 1

            item = ArticleItem(
                title=title,
                url=final_url,
                source=self.source,
                category=self.category,
                summary=summary,
                publish_time=pub_time,
                product_type="",
                pdf_urls=pdf_urls if pdf_urls else None,
                pdf_count=len(pdf_urls) if pdf_urls else None,
            )
            self._new_article_count += 1
            yield item

        logger.info(f"[{self.name}] 列表页共产出 {found} 篇报告，累计 {self._count}")

    def spider_closed(self, reason):
        """爬虫结束时保存状态"""
        self._save_crawl_state()

    # ── 工具方法 ──────────────────────────────────────────────
    @staticmethod
    def _extract_date(text: str, url: str) -> str:
        """从文本和 URL 中提取日期"""
        combined = f"{text} {url}"

        # 1. 中文格式：YYYY年MM月DD日
        m = _CN_DATE_RE.search(combined)
        if m:
            return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

        # 2. ISO 格式：YYYY-MM-DD
        m = _ISO_DATE_RE.search(combined)
        if m:
            return m.group(1)

        # 3. 紧凑格式：YYYYMMDD / YYYY-MM-DD / YYYY_MM_DD
        m = _COMPACT_DATE_RE.search(combined)
        if m:
            year = int(m.group(1))
            month = int(m.group(2))
            day = int(m.group(3))
            # 合理范围校验
            if 2000 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 31:
                return f"{year:04d}-{month:02d}-{day:02d}"

        return ""
