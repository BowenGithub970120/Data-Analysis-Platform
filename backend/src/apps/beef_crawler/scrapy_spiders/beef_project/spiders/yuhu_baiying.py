"""
玉湖百应 (frozengoods.com.hk) Scrapy Spider

聚焦牛产品频道，支持按列表自然翻页收口。
"""

import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem

logger = logging.getLogger(__name__)

BASE_URL = "https://www.frozengoods.com.hk"

CHANNELS = [
    {
        "name": "牛产品",
        "list_url": f"{BASE_URL}/zh-CN/news?cate=126&child=8",
        "cate_param": "cate=126&child=8",
    },
]

MAX_ARTICLES_PER_CHANNEL = 100
_DATE_RE = re.compile(r"(\d{4})[/-](\d{1,2})[/-](\d{1,2})")


class YuhuBaiyingScrapySpider(scrapy.Spider):
    """玉湖百应牛产品动态爬虫"""

    name = "yuhu_baiying"
    source = "玉湖百应"
    category = "市场动态"

    def _get_max_articles_per_channel(self) -> int:
        total = getattr(self, "_per_spider_limit", MAX_ARTICLES_PER_CHANNEL)
        return max(1, total)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._start_date = kwargs.get("start_date", "")
        self._end_date = kwargs.get("end_date", "")
        self._per_spider_limit = MAX_ARTICLES_PER_CHANNEL
        self._seen_urls = set()

    custom_settings = {
        "DOWNLOAD_DELAY": 1.5,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 45,
        "RETRY_TIMES": 2,
    }

    def start_requests(self):
        for ch in CHANNELS:
            page = 1
            while len(self._seen_urls) < self._get_max_articles_per_channel():
                url = f"{ch['list_url']}&p={page}"
                yield scrapy.Request(
                    url,
                    callback=self.parse_list,
                    meta={
                        "channel": ch,
                        "page": page,
                        "dont_verify_ssl": True,
                    },
                    headers={
                        "Referer": BASE_URL + "/",
                        "Accept-Language": "zh-CN,zh;q=0.9",
                    },
                )
                page += 1

    def parse_list(self, response):
        """解析列表页，提取文章 URL"""
        ch = response.meta["channel"]
        page = response.meta["page"]

        if len(self._seen_urls) >= self._get_max_articles_per_channel():
            return

        soup = BeautifulSoup(response.text, "html.parser")
        found = 0

        for card in soup.find_all("div", class_=lambda c: c and "news-card-list" in c):
            if len(self._seen_urls) >= self._get_max_articles_per_channel():
                break

            a = card.find("a", href=True)
            if not a:
                continue
            href = a["href"]
            if "/zh-CN/news/" not in href:
                continue

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full_url in self._seen_urls:
                continue

            self._seen_urls.add(full_url)
            found += 1

            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "channel": ch,
                    "dont_verify_ssl": True,
                },
                headers={"Referer": ch["list_url"]},
            )

        logger.info(f"[{self.name}] 「{ch['name']}」第{page}页: {found} 条链接")

        if found == 0:
            self.crawler.engine.close_spider(self, f"{ch['name']}_list_exhausted")

    def parse_detail(self, response):
        """解析详情页"""
        ch = response.meta["channel"]
        soup = BeautifulSoup(response.text, "html.parser")

        # 标题
        title_tag = soup.find("h3") or soup.find("h2") or soup.find("h4")
        title = title_tag.get_text(strip=True) if title_tag else ""
        if not title:
            logger.warning(f"[{self.name}] 详情页未找到标题: {response.url}")
            return

        # 发布时间
        pub_time = ""
        for span in soup.find_all("span"):
            m = _DATE_RE.search(span.get_text(strip=True))
            if m:
                pub_time = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
                break
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        # 正文
        content_div = soup.find("div", class_=lambda c: c and "news-content" in c)
        summary = ""
        if content_div:
            for remove_tag in content_div.find_all(["h3", "h2", "h4"]):
                remove_tag.decompose()
            raw_text = content_div.get_text(separator="\n", strip=True)

            lines = raw_text.splitlines()
            content_lines = []
            skip_prefix = True
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                if skip_prefix:
                    if line.startswith("#"):
                        continue
                    clean = line.replace("/", "-").replace("年", "-").replace("月", "-").replace("日", "")
                    if _DATE_RE.fullmatch(clean.strip("-")):
                        continue
                    if line.startswith("来源：") or line.startswith("来源:"):
                        continue
                    if line == title:
                        continue
                    skip_prefix = False
                content_lines.append(line)

            full_text = "\n".join(content_lines)
            summary = full_text[:300].strip()
            if len(full_text) > 300:
                summary += "……"

        if not self._is_within_date_range(pub_time):
            return

        yield ArticleItem(
            title=title,
            url=response.url,
            source=ch.get("source", self.source),
            category=self.category,
            summary=summary or f"玉湖百应{ch['name']}资讯，详情请点击原文。",
            publish_time=pub_time,
            product_type=ch["name"],
        )

    def _is_within_date_range(self, pub_date: str) -> bool:
        """日期范围过滤。有范围时未知日期跳过；无范围时全通过。"""
        if not self._start_date and not self._end_date:
            return True
        if not pub_date:
            return False
        if self._start_date and pub_date < self._start_date:
            return False
        if self._end_date and pub_date > self._end_date:
            return False
        return True
