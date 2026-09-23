"""
全国畜牧总站 (nahs.org.cn) Scrapy Spider

爬取 2 个新版栏目：
  - 新闻联播: /dt/xwlb/
  - 通知公告: /gk/tz/

列表页直接提取文章链接，无需进详情页。
"""

import contextlib
import gzip
import logging
import random
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.config import USER_AGENTS
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import is_valid_article_url
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_URL = "https://www.nahs.org.cn"
MAX_ARTICLES = 500

# 旧 SECTIONS 中 xxfb/zxxx/ 已 404，替换为以下两个有效栏目
SECTIONS = [
    ("新闻联播", "https://www.nahs.org.cn/dt/xwlb/"),
    ("通知公告", "https://www.nahs.org.cn/gk/tz/"),
]

KEYWORDS = [
    "畜产品",
    "畜",
    "肉",
    "水产",
    "猪",
    "价格",
    "监测",
    "形势",
    "牛",
    "禽",
    "饲料",
    "进出口",
]


class NahsCattleScrapySpider(BeefBaseMixin, scrapy.Spider):
    """全国畜牧总站爬虫（5个统计监测栏目）"""

    name = "nahs_cattle"
    source = "全国畜牧总站"
    category = "数据报告"
    needs_translate = False  # 中文源无需翻译

    # 爬取条数限制（由调度器通过 spider_opened 信号设置）
    _per_spider_limit: int = MAX_ARTICLES

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        # 爬取条数限制初始值（调度器 spider_opened 信号会覆盖）
        self._per_spider_limit = MAX_ARTICLES

    custom_settings = {
        "DOWNLOAD_DELAY": 1.2,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 15,
    }

    def start_requests(self):
        for sec_name, sec_url in SECTIONS:
            page = 1
            while self._count < self._get_max_articles():
                url = sec_url if page == 1 else f"{sec_url}index_{page - 1}.htm"
                yield scrapy.Request(
                    url,
                    callback=self.parse_list,
                    meta={
                        "sec_name": sec_name,
                        "sec_url": sec_url,
                        "page": page,
                        "dont_verify_ssl": True,
                    },
                    headers={
                        "User-Agent": random.choice(USER_AGENTS),
                        "Accept": "text/html,application/xhtml+xml,*/*;q=0.9",
                        "Accept-Language": "zh-CN,zh;q=0.9",
                        "Referer": BASE_URL,
                    },
                )
                page += 1

    def parse_list(self, response):
        """解析栏目列表页"""
        sec_name = response.meta["sec_name"]
        response.meta["sec_url"]

        text = self._decode_response_text(response)

        soup = BeautifulSoup(text, "html.parser")
        found = 0

        for a in soup.find_all("a", href=True):
            if self._count >= self._get_max_articles():
                break
            href = a.get("href", "")
            title = a.get_text(strip=True)

            if not re.search(r"t\d{8}_\d+\.htm", href):
                continue
            if not title or len(title) < 4:
                continue
            if not any(kw in title for kw in KEYWORDS):
                continue

            full_url = urljoin(response.url, href)

            # 二次验证：确保是真正的文章详情页
            if not is_valid_article_url(full_url):
                logger.debug(f"[{self.name}] 跳过非详情页链接: {full_url}")
                continue

            # 发布时间
            publish_time = ""
            parent = a.parent
            if parent:
                dm = re.search(r"(\d{4}-\d{2}-\d{2})", parent.get_text())
                if dm:
                    publish_time = dm.group(1)
            if not publish_time:
                dm2 = re.search(r"t(\d{4})(\d{2})(\d{2})_", href)
                if dm2:
                    publish_time = f"{dm2.group(1)}-{dm2.group(2)}-{dm2.group(3)}"

            if not self._is_within_date_range(publish_time):
                continue

            item = ArticleItem(
                title=title,
                url=full_url,
                source=self.source,
                category=self.category,
                summary=f"【全国畜牧总站·{sec_name}】{title}",
                publish_time=publish_time or datetime.now().strftime("%Y-%m-%d"),
                product_type="",
            )
            found += 1
            self._count += 1
            yield item

        logger.debug(f"[{self.name}] [{sec_name}] 第 {response.meta['page']} 页: {found} 篇")
        if found == 0:
            self.crawler.engine.close_spider(self, f"{sec_name}_no_more_content")

    @staticmethod
    def _decode_response_text(response) -> str:
        body = response.body or b""
        content_encoding = response.headers.get("Content-Encoding", b"")
        if isinstance(content_encoding, bytes):
            content_encoding = content_encoding.decode("utf-8", errors="ignore")
        content_encoding = (content_encoding or "").lower()

        if "gzip" in content_encoding:
            with contextlib.suppress(Exception):
                body = gzip.decompress(body)

        # 从 Content-Type 推断编码（Scrapy 2.x Response 没有 encoding 属性）
        content_type = response.headers.get("Content-Type", b"")
        if isinstance(content_type, bytes):
            content_type = content_type.decode("utf-8", errors="ignore")
        charset_match = re.search(r"charset=([^\s;]+)", content_type, re.IGNORECASE)
        encodings = ["utf-8", "gb18030"]
        if charset_match:
            encodings.insert(0, charset_match.group(1))

        for encoding in encodings:
            try:
                return body.decode(encoding, errors="replace")
            except Exception:
                continue
        return body.decode("utf-8", errors="replace")
