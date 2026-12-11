"""
FAO GLOBEFISH（FAO 全球水产贸易信息交换）Scrapy Spider

来源：https://www.fao.org/in-action/globefish/zh
发布方：联合国粮农组织（FAO）GLOBEFISH — 全球渔业和水产养殖贸易信息系统

爬取策略：
  1. 从 GLOBEFISH 中文和英文主页提取报告/文章/PDF 下载链接
  2. 抓取两类内容：
     - GLOBEFISH Highlights（季度水产贸易回顾报告，PDF）
     - GLOBEFISH Market Reports（水产专题市场报告）
  3. 列表页直接产出 Item，无需进详情页
  4. 关键词暂时用 is_beef_related 通用检测（skip_filter=True 全放行）
  5. TranslatePipeline 负责翻译中文/英文标题和摘要

特殊注意：
  - ⚠️ 该 Spider 为水产业提前实现，关键词库尚无水产专用词汇，
    当前用通用 is_beef_related(skip_filter=True) 全放行，后续应新增
    is_aquaculture_related / is_seafood_related 等水产专用关键词函数
  - GLOBEFISH Highlights 每季出版，是全球水产贸易权威数据来源
  - 报告包含水产品（虾、鲑鱼、金枪鱼等）国际贸易数据，与牛肉产业链
    同属动物蛋白市场分析范畴
  - FAO 域名（fao.org）反爬温和，正常速率即可
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin, urlparse

import scrapy
from bs4 import BeautifulSoup
from scrapy import signals

from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.industry_keywords import (
    is_beef_related,
)
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.items import ArticleItem
from backend.src.apps.industry_news_crawler.infrastructure.spiders.industry_news_project.spiders._base import (
    IndustryNewsBaseMixin,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.fao.org"
# 中英文 GLOBEFISH 入口（不同语言页面结构基本相同）
LIST_URLS = [
    ("zh", f"{BASE_URL}/in-action/globefish/zh"),
    ("en", f"{BASE_URL}/in-action/globefish"),
]

MAX_ARTICLES = 100

_ISO_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
# 文件名/标题中的紧凑日期
_COMPACT_DATE_RE = re.compile(r"(20\d{2})[-_年]?\s*(\d{1,2})[-_月]?\s*(\d{1,2})")
# 英文月份 + 年份
_MONTH_YEAR_RE = re.compile(
    r"(january|february|march|april|may|june|july|august|september|october|november|december|"
    r"\bjan\b|\bfeb\b|\bmar\b|\bapr\b|\bjun\b|\bjul\b|\baug\b|\bsep\b|\boct\b|\bnov\b|\bdec\b)\s+"
    r"(20\d{2})",
    re.IGNORECASE,
)
# 中文年月
_CN_MONTH_YEAR_RE = re.compile(r"(20\d{2})年\s*(\d{1,2})月")
# 季度模式：Q1 2024 或 2024 Q1
_QUARTER_RE = re.compile(r"(q[1-4])\s*(20\d{2})|(20\d{2})\s*(q[1-4])", re.IGNORECASE)


class FaoGlobefishSpider(IndustryNewsBaseMixin, scrapy.Spider):
    """FAO GLOBEFISH 水产贸易分析爬虫"""

    name = "fao_globefish"
    source = "FAO GLOBEFISH全球水产贸易"
    category = "研究报告"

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
        self._load_crawl_state()

    # ── 入口（中英文双语入口页） ────────────────────────────────
    def start_requests(self):
        for lang, list_url in LIST_URLS:
            yield scrapy.Request(
                list_url,
                callback=self.parse_list,
                meta={
                    "dont_verify_ssl": True,
                    "lang": lang,
                },
                headers=self._get_default_headers(
                    referer=f"{BASE_URL}/",
                    extra={"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
                    if lang == "zh"
                    else {"Accept-Language": "en-US,en;q=0.9"},
                ),
            )

    # ── 列表页解析 ────────────────────────────────────────────
    def parse_list(self, response):
        if self._count >= self._get_max_articles():
            return

        soup = BeautifulSoup(response.text, "html.parser")
        seen = set()
        found = 0
        lang = response.meta.get("lang", "zh")

        # 收集所有候选 PDF 和文章链接
        candidates = []

        for a in soup.find_all("a", href=True):
            href = a.get("href", "").strip()
            if not href:
                continue
            full_url = href if href.startswith("http") else urljoin(response.url, href)

            # 只关心 GLOBEFISH 相关内容
            if "globefish" not in full_url.lower():
                # 也可能是 /fishery/ 下的报告
                text = a.get_text(strip=True).lower()
                if not any(
                    kw in text for kw in ("globefish", "fish", "seafood", "水产", "渔业", "highlights", "market report")
                ):
                    continue

            candidates.append((a, full_url))

        logger.info(f"[{self.name}] [{lang}] 发现 {len(candidates)} 个候选链接")

        for a_tag, link_url in candidates:
            if self._count >= self._get_max_articles():
                break

            # 去重（用 URL 路径或文件名）
            filename = urlparse(link_url).path.rsplit("/", 1)[-1]
            dedup_key = filename.lower() if filename else link_url.lower()
            if dedup_key in seen:
                continue
            seen.add(dedup_key)

            # 过滤：太短的 URL 或锚点
            if link_url.endswith("#") or link_url.endswith("#top"):
                continue

            # 标题
            title = a_tag.get_text(strip=True)
            if not title or len(title) < 5:
                title = filename.replace(".pdf", "").replace(".html", "").replace("_", " ").replace("-", " ")
            if not title or len(title) < 5:
                continue

            # 日期提取
            pub_time = self._extract_date(link_url, title)
            if not pub_time:
                parent = a_tag.find_parent(["li", "article", "div", "tr"])
                if parent:
                    pub_time = self._extract_date(link_url, parent.get_text(" ", strip=True))
            if not pub_time:
                pub_time = datetime.now().strftime("%Y-%m-%d")

            # summary
            if lang == "zh":
                if "highlights" in title.lower() or "回顾" in title:
                    summary = f"FAO GLOBEFISH《{title}》季度水产贸易回顾报告，分析全球水产品供需和贸易走势。"
                else:
                    summary = f"FAO GLOBEFISH 水产贸易分析：{title}。"
            else:
                if "highlights" in title.lower():
                    summary = f"FAO GLOBEFISH Highlights report: {title}, quarterly review of global aquaculture trade."
                else:
                    summary = f"FAO GLOBEFISH market analysis: {title}."
            if len(summary) > 400:
                summary = summary[:400] + "……"

            # PDF 链接收集
            pdf_urls = [link_url] if link_url.lower().endswith(".pdf") else []

            # 关键词过滤（⚠️ 当前 skip_filter=True 全放行，待水产关键词库就绪后应改为 skip_filter=False）
            combined_text = (title + " " + summary).lower()
            if not is_beef_related(combined_text, skip_filter=True):
                continue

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
                url=link_url,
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

        logger.info(f"[{self.name}] [{lang}] 共产出 {found} 篇报告/文章，累计 {self._count}")

    def spider_closed(self, reason):
        """爬虫结束时保存状态"""
        self._save_crawl_state()

    # ── 工具方法 ──────────────────────────────────────────────
    @staticmethod
    def _extract_date(url: str, title_or_text: str) -> str:
        """从 URL 和标题/文本中提取日期"""
        combined = f"{url} {title_or_text}"

        # 1. ISO 格式
        m = _ISO_DATE_RE.search(combined)
        if m:
            return m.group(1)

        # 2. 紧凑格式 YYYYMMDD / YYYY-MM-DD
        m = _COMPACT_DATE_RE.search(combined)
        if m:
            year = int(m.group(1))
            month = int(m.group(2))
            day = int(m.group(3))
            if 2000 <= year <= 2099 and 1 <= month <= 12 and 1 <= day <= 31:
                return f"{year:04d}-{month:02d}-{day:02d}"

        # 3. 季度模式（映射到该季度中间月）
        # Q1 → 02, Q2 → 05, Q3 → 08, Q4 → 11
        q_map = {"q1": "02", "q2": "05", "q3": "08", "q4": "11"}
        m = _QUARTER_RE.search(combined)
        if m:
            if m.group(1) and m.group(2):
                month_num = q_map[m.group(1).lower()]
                return f"{m.group(2)}-{month_num}-15"
            elif m.group(3) and m.group(4):
                month_num = q_map[m.group(4).lower()]
                return f"{m.group(3)}-{month_num}-15"

        # 4. 英文月份 + 年份
        MONTH_MAP = {
            "january": "01",
            "jan": "01",
            "february": "02",
            "feb": "02",
            "march": "03",
            "mar": "03",
            "april": "04",
            "apr": "04",
            "may": "05",
            "june": "06",
            "jun": "06",
            "july": "07",
            "jul": "07",
            "august": "08",
            "aug": "08",
            "september": "09",
            "sep": "09",
            "october": "10",
            "oct": "10",
            "november": "11",
            "nov": "11",
            "december": "12",
            "dec": "12",
        }
        m = _MONTH_YEAR_RE.search(combined)
        if m:
            month_num = MONTH_MAP[m.group(1).lower()]
            return f"{m.group(2)}-{month_num}-01"

        # 5. 中文 2024年6月
        m = _CN_MONTH_YEAR_RE.search(combined)
        if m:
            return f"{m.group(1)}-{int(m.group(2)):02d}-01"

        return ""
