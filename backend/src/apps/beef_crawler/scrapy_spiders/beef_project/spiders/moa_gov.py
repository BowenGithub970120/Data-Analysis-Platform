"""
农业农村部数据中心 Scrapy Spider

爬取策略：
  - POST /nyb/getMessages 接口，分页获取文章列表
  - 客户端关键词过滤（服务端 keyword 过滤无效）
  - 无需进详情页（接口直接返回 title + link + date）
"""

import json
import logging
import random
from datetime import datetime

import scrapy

from backend.src.apps.beef_crawler.config import USER_AGENTS
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_URL = "https://data.moa.gov.cn"
LIST_PAGE = f"{BASE_URL}/nyb/pc/messageList.jsp"
API_MESSAGES = f"{BASE_URL}/nyb/getMessages"

KEYWORDS = ["肉", "农产品批发价格200指数", "畜产品", "畜"]
# 增加页数和文章数限制，支持全量爬取
MAX_ARTICLES = 500  # 默认上限（调度器会通过 _per_spider_limit 覆盖）
PAGE_SIZE = 50


class MoaDataScrapySpider(BeefBaseMixin, scrapy.Spider):
    """农业农村部数据中心爬虫"""

    name = "moa_data"
    source = "农业农村部数据中心"
    category = "数据报告"
    needs_translate = False  # 中文源无需翻译

    custom_settings = {
        "DOWNLOAD_DELAY": 1.0,
        "CONCURRENT_REQUESTS": 1,  # POST 接口串行即可
        "DOWNLOAD_TIMEOUT": 20,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        self._seen_ids = set()
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = MAX_ARTICLES

    def start_requests(self):
        page = 1
        while self._count < self._get_max_articles():
            body = f"currentPage={page}&pageSize={PAGE_SIZE}&type=&keyword=&sortField=&sortType="
            yield scrapy.Request(
                API_MESSAGES,
                method="POST",
                body=body,
                callback=self.parse_page,
                meta={"dont_verify_ssl": True, "page": page},
                headers={
                    "User-Agent": random.choice(USER_AGENTS),
                    "Accept": "application/json, text/javascript, */*; q=0.01",
                    "Accept-Language": "zh-CN,zh;q=0.9",
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    "Referer": LIST_PAGE,
                    "Origin": BASE_URL,
                    "X-Requested-With": "XMLHttpRequest",
                },
                dont_filter=True,  # POST 请求默认不过滤，显式声明
            )
            page += 1

    def parse_page(self, response):
        if self._count >= self._get_max_articles():
            return

        try:
            data = json.loads(response.text)
        except Exception as e:
            logger.warning(f"[{self.name}] JSON 解析失败: {e}")
            return

        result = data.get("result", {})
        rows = result.get("table", []) if isinstance(result, dict) else []

        if not rows:
            logger.info(f"[{self.name}] 第 {response.meta['page']} 页无数据，停止")
            return

        added = 0
        for row in rows:
            if self._count >= self._get_max_articles():
                break

            art_id = str(row.get("id", ""))
            title = row.get("title", "").strip()
            link = row.get("link", "").strip()
            date = row.get("date", "").strip()

            if not title or not link:
                continue
            if art_id in self._seen_ids:
                continue
            if not any(kw in title for kw in KEYWORDS):
                continue

            self._seen_ids.add(art_id)
            self._count += 1
            added += 1

            if not self._is_within_date_range(date):
                continue

            yield ArticleItem(
                title=title,
                url=link,
                source=self.source,
                category=self.category,
                summary=f"【农业农村部数据中心】{title}",
                publish_time=date or datetime.now().strftime("%Y-%m-%d"),
                product_type="",
            )

        logger.info(f"[{self.name}] 第 {response.meta['page']} 页新增 {added} 篇，累计 {self._count}")
