"""
商务部贸易救济调查资讯 Scrapy Spider

目标站点：
  https://trb.mofcom.gov.cn/myjjdc/index.html

策略：
  1. 从首页和分页页提取列表文章链接
  2. 进入详情页提取标题、日期、正文摘要
  3. 仅保留与牛肉/肉类/畜牧/进口贸易相关的资讯，避免把无关调查全部入库
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_URL = "https://trb.mofcom.gov.cn"
LIST_URL = f"{BASE_URL}/myjjdc/index.html"
MAX_PAGES = 6
MAX_ARTICLES = 60
_DATE_RE = re.compile(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})")
_RELEVANT_KEYWORDS = [
    "牛",
    "牛肉",
    "肉类",
    "畜牧",
    "活牛",
    "冷冻牛肉",
    "进口牛肉",
    "反倾销",
    "保障措施",
    "贸易救济",
    "beef",
    "cattle",
    "bovine",
]


class MofcomTradeRemedySpider(BeefBaseMixin, scrapy.Spider):
    name = "mofcom_trade_remedy"
    source = "商务部贸易救济调查"
    category = "政策资讯"
    needs_translate = False  # 中文源无需翻译

    custom_settings = {
        "DOWNLOAD_DELAY": 1.0,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 30,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._per_spider_limit = MAX_ARTICLES
        self._scheduled_count = 0
        self._seen_urls = set()

    def start_requests(self):
        for page in range(1, MAX_PAGES + 1):
            url = LIST_URL if page == 1 else f"{BASE_URL}/myjjdc/index_{page - 1}.html"
            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta={"page": page, "dont_verify_ssl": True},
                headers={"Referer": BASE_URL + "/", "Accept-Language": "zh-CN,zh;q=0.9"},
                dont_filter=True,
            )

    def parse_list(self, response):
        if self._scheduled_count >= self._get_max_articles():
            return

        soup = BeautifulSoup(response.text, "html.parser")
        candidates = []

        for a in soup.find_all("a", href=True):
            href = (a.get("href") or "").strip()
            title = a.get("title", "") or a.get_text(" ", strip=True)
            if not href or not title:
                continue
            if href.startswith("javascript") or href.startswith("#"):
                continue
            if "/myjjdc/" not in href and not href.endswith(".html"):
                continue

            full_url = href if href.startswith("http") else urljoin(response.url, href)
            if full_url in self._seen_urls or full_url == response.url:
                continue
            if any(x in full_url for x in ["index.html", "index_", "javascript:"]):
                continue
            if len(title) < 6:
                continue

            item = self._build_list_candidate(a, title, full_url)
            if item is None:
                continue
            candidates.append(item)

        picked = 0
        for candidate in candidates:
            if self._scheduled_count >= self._get_max_articles():
                break
            self._scheduled_count += 1
            self._seen_urls.add(candidate["url"])
            picked += 1
            yield scrapy.Request(
                candidate["url"],
                callback=self.parse_detail,
                meta={
                    "title": candidate["title"],
                    "publish_time": candidate["publish_time"],
                    "dont_verify_ssl": True,
                },
                headers={"Referer": response.url},
            )

        logger.info(f"[{self.name}] 第{response.meta.get('page', 1)}页提取候选 {len(candidates)}，调度详情 {picked}")

    def parse_detail(self, response):
        soup = BeautifulSoup(response.text, "html.parser")

        title = self._extract_title(soup) or response.meta.get("title", "")
        if not title:
            logger.warning(f"[{self.name}] 标题为空，跳过: {response.url}")
            return

        publish_time = response.meta.get("publish_time", "") or self._extract_date(soup.get_text(" ", strip=True))
        if not publish_time:
            publish_time = datetime.now().strftime("%Y-%m-%d")

        content_root = (
            soup.select_one(".TRS_Editor")
            or soup.select_one(".article")
            or soup.select_one(".content")
            or soup.find("article")
            or soup.body
        )
        full_text = content_root.get_text("\n", strip=True) if content_root else ""
        summary = self._build_summary(full_text, title)
        if not summary:
            summary = "商务部贸易救济调查相关资讯，详情请点击原文。"

        yield ArticleItem(
            title=title,
            url=response.url,
            source=self.source,
            category=self.category,
            summary=summary,
            publish_time=publish_time,
            product_type="",
        )

    def _build_list_candidate(self, a_tag, title: str, full_url: str):
        nearby_texts = [title]
        parent = a_tag.parent
        if parent is not None:
            nearby_texts.append(parent.get_text(" ", strip=True))
            prev_sibling = parent.find_previous_sibling()
            if prev_sibling is not None:
                nearby_texts.append(prev_sibling.get_text(" ", strip=True))
        merged_text = " ".join(x for x in nearby_texts if x)

        if not self._is_relevant(merged_text):
            return None

        return {
            "title": title,
            "url": full_url,
            "publish_time": self._extract_date(merged_text),
        }

    @staticmethod
    def _extract_title(soup: BeautifulSoup) -> str:
        for selector in ["h1", ".arti_title", ".article-title", ".content-title", ".tit"]:
            node = soup.select_one(selector)
            if node:
                text = node.get_text(" ", strip=True)
                if text:
                    return text
        return ""

    @classmethod
    def _extract_date(cls, text: str) -> str:
        if not text:
            return ""
        m = cls._DATE_RE.search(text)
        if not m:
            return ""
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"

    @staticmethod
    def _build_summary(text: str, title: str) -> str:
        if not text:
            return ""
        lines = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line == title:
                continue
            if line.startswith("当前位置") or line.startswith("文章来源"):
                continue
            if line.startswith("打印") or line.startswith("关闭窗口"):
                continue
            lines.append(line)
        cleaned = "\n".join(lines).strip()
        if not cleaned:
            return ""
        return cleaned[:300] + ("……" if len(cleaned) > 300 else "")

    @classmethod
    def _is_relevant(cls, text: str) -> bool:
        lower = (text or "").lower()
        return any(keyword.lower() in lower for keyword in cls._RELEVANT_KEYWORDS)
