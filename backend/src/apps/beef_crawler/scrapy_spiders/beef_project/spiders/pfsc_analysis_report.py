"""
PFSC 分析报告 Scrapy Spider

数据源：全国农产品批发市场价格信息系统（https://pfsc.agri.cn/#/analysisReport）
覆盖：日度报告、周度报告、月度报告

接口：
  - 日度：POST /api/FarmDaily/list
  - 周度：POST /api/farmWeekly/pageList
  - 月度：GET  /api/portal-analysis-report/selectListByPage
"""

import json
import logging
import math
import random
import re
from datetime import datetime

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.config import USER_AGENTS
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_WEB = "https://pfsc.agri.cn"
BASE_API = "https://pfsc.agri.cn/api"

MAX_ARTICLES = 300  # 默认总上限（调度器会通过 _per_spider_limit 覆盖）
PAGE_SIZE = 20


def _safe_date(raw: str) -> str:
    """提取 YYYY-MM-DD，失败返回今天"""
    if not raw:
        return datetime.now().strftime("%Y-%m-%d")
    m = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", str(raw))
    if not m:
        return datetime.now().strftime("%Y-%m-%d")
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"


def _clean_text(text: str) -> str:
    if not text:
        return ""
    text = str(text).strip()
    if "<" in text and ">" in text:
        text = BeautifulSoup(text, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


class PfscAnalysisReportSpider(BeefBaseMixin, scrapy.Spider):
    """PFSC 分析报告（日/周/月）"""

    name = "pfsc_analysis_report"
    source = "全国农产品批发市场价格信息系统（PFSC）"
    category = "数据报告"
    needs_translate = False  # 中文源无需翻译

    custom_settings = {
        "DOWNLOAD_DELAY": 1.0,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 25,
    }

    REPORT_TYPES = [
        {
            "key": "daily",
            "title": "日度报告",
            "method": "POST",
            "url": f"{BASE_API}/FarmDaily/list",
        },
        {
            "key": "weekly",
            "title": "周度报告",
            "method": "POST",
            "url": f"{BASE_API}/farmWeekly/pageList",
        },
        {
            "key": "monthly",
            "title": "月度报告",
            "method": "GET",
            "url": f"{BASE_API}/portal-analysis-report/selectListByPage",
        },
    ]

    def _get_per_type_limit(self) -> int:
        total = self._get_max_articles()
        return max(1, math.ceil(total / 3))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._per_spider_limit = MAX_ARTICLES
        self._seen_urls = set()
        self._counts = {cfg["key"]: 0 for cfg in self.REPORT_TYPES}

    def start_requests(self):
        for cfg in self.REPORT_TYPES:
            yield self._build_request(cfg=cfg, page_num=1)

    def _build_request(self, cfg: dict, page_num: int):
        common_headers = {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": f"{BASE_WEB}/#/analysisReport",
            "Origin": BASE_WEB,
        }
        payload = {"pageNum": page_num, "pageSize": PAGE_SIZE}

        if cfg["method"] == "POST":
            return scrapy.Request(
                cfg["url"],
                method="POST",
                body=json.dumps(payload, ensure_ascii=False),
                callback=self.parse_list,
                meta={"cfg": cfg, "page_num": page_num, "dont_verify_ssl": True},
                headers={**common_headers, "Content-Type": "application/json;charset=UTF-8"},
                dont_filter=True,
            )

        # monthly (GET)
        next_url = f"{cfg['url']}?pageNum={page_num}&pageSize={PAGE_SIZE}&pageable=true"
        return scrapy.Request(
            next_url,
            method="GET",
            callback=self.parse_list,
            meta={"cfg": cfg, "page_num": page_num, "dont_verify_ssl": True},
            headers=common_headers,
            dont_filter=True,
        )

    def parse_list(self, response):
        cfg = response.meta["cfg"]
        key = cfg["key"]
        page_num = response.meta.get("page_num", 1)

        # GET 接口分页参数已直接拼在 URL 上

        try:
            data = response.json()
        except Exception as _exc:
            logger.warning(f"[{self.name}] {cfg['title']} 第{page_num}页 JSON 解析失败")
            return

        if data.get("code") != 200:
            logger.warning(f"[{self.name}] {cfg['title']} 第{page_num}页返回异常: code={data.get('code')}")
            return

        content = data.get("content") or {}
        rows = content.get("list") or []
        total_count = int(content.get("totalCount") or content.get("total") or 0)

        per_type_limit = self._get_per_type_limit()
        added = 0

        for row in rows:
            if self._counts[key] >= per_type_limit:
                break

            item = self._row_to_item(cfg, row)
            if not item:
                continue
            if item["url"] in self._seen_urls:
                continue

            self._seen_urls.add(item["url"])
            if not self._is_within_date_range(item["publish_time"]):
                continue
            self._counts[key] += 1
            added += 1
            yield item

        logger.info(
            f"[{self.name}] {cfg['title']} 第{page_num}页新增 {added} 条，累计 {self._counts[key]} / {per_type_limit}"
        )

        if self._counts[key] >= per_type_limit:
            return

        total_pages = math.ceil(total_count / PAGE_SIZE) if total_count else 1
        next_page = page_num + 1
        if next_page <= total_pages and self._counts[key] < per_type_limit:
            if cfg["method"] == "GET":
                next_url = f"{cfg['url']}?pageNum={next_page}&pageSize={PAGE_SIZE}&pageable=true"
                yield scrapy.Request(
                    next_url,
                    method="GET",
                    callback=self.parse_list,
                    meta={"cfg": cfg, "page_num": next_page, "dont_verify_ssl": True},
                    headers={
                        "User-Agent": random.choice(USER_AGENTS),
                        "Accept": "application/json, text/plain, */*",
                        "Accept-Language": "zh-CN,zh;q=0.9",
                        "Referer": f"{BASE_WEB}/#/analysisReport",
                        "Origin": BASE_WEB,
                    },
                    dont_filter=True,
                )
            else:
                payload = {"pageNum": next_page, "pageSize": PAGE_SIZE}
                yield scrapy.Request(
                    cfg["url"],
                    method="POST",
                    body=json.dumps(payload, ensure_ascii=False),
                    callback=self.parse_list,
                    meta={"cfg": cfg, "page_num": next_page, "dont_verify_ssl": True},
                    headers={
                        "User-Agent": random.choice(USER_AGENTS),
                        "Accept": "application/json, text/plain, */*",
                        "Accept-Language": "zh-CN,zh;q=0.9",
                        "Referer": f"{BASE_WEB}/#/analysisReport",
                        "Origin": BASE_WEB,
                        "Content-Type": "application/json;charset=UTF-8",
                    },
                    dont_filter=True,
                )

    def _row_to_item(self, cfg: dict, row: dict):
        key = cfg["key"]

        if key == "daily":
            report_id = row.get("id")
            title = _clean_text(row.get("counclesion") or row.get("remark") or "")
            summary = _clean_text(row.get("countentstr") or row.get("countent") or title)
            publish_time = _safe_date(row.get("daylyDate") or row.get("createDate"))
            if not title or not report_id:
                return None
            url = f"{BASE_WEB}/#/analysisReportDetial?topTabActive=0&id={report_id}"
            category = "日度报告"

        elif key == "weekly":
            report_id = row.get("id")
            year = row.get("year")
            weekly_num = row.get("weeklyNum")
            title = _clean_text(row.get("remark") or row.get("title") or "")
            summary = _clean_text(row.get("contentstr") or row.get("content") or title)
            publish_time = _safe_date(row.get("createDate") or row.get("weeklyDate"))
            if not title:
                return None
            if year and weekly_num:
                url = f"{BASE_WEB}/#/analysisReportDetial?topTabActive=1&year={year}&weeklyNum={weekly_num}"
            elif report_id:
                url = f"{BASE_WEB}/#/analysisReportDetial?topTabActive=1&id={report_id}"
            else:
                return None
            category = "周度报告"

        else:  # monthly
            report_id = row.get("id")
            title = _clean_text(row.get("title") or "")
            summary = _clean_text(row.get("contentstr") or row.get("content") or title)
            publish_time = _safe_date(row.get("publishDate") or row.get("createDate"))
            if not title or not report_id:
                return None
            url = f"{BASE_WEB}/#/analysisReportDetial?topTabActive=2&id={report_id}"
            category = "月度报告"

        return ArticleItem(
            title=title,
            url=url,
            source=(row.get("source") or self.source).strip(),
            category=category,
            summary=summary[:400] if summary else title,
            publish_time=publish_time,
            product_type="",
        )
