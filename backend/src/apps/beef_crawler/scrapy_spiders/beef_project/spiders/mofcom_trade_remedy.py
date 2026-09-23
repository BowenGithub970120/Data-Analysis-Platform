"""
商务部贸易救济调查资讯 Scrapy Spider

目标站点：
  https://trb.mofcom.gov.cn/myjjdc/index.html

策略（2026-07-22 修复）：
  页面已改为 unitbuild.js 动态加载，静态 HTML 不含文章列表。
  改为直接请求 API 接口获取文章列表 HTML，通过 paramJson 实现分页。

API:
  GET /api-gateway/jpaas-publish-server/front/page/build/unit
  参数: parseType, webId, tplSetId, pageType, tagId, pageId
       + paramJson = '{"pageNo": 1, "pageSize": 15}'
  返回 JSON { data: { html: "<ul>文章列表HTML</ul>" } }
  总文章数: ~1027 篇 (count="1027")
"""

import json
import logging
import re
from datetime import datetime
from urllib.parse import urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

BASE_URL = "https://trb.mofcom.gov.cn"
INDEX_URL = f"{BASE_URL}/myjjdc/index.html"
API_URL = f"{BASE_URL}/api-gateway/jpaas-publish-server/front/page/build/unit"
PAGE_SIZE = 15
MAX_ARTICLES = 300
_DATE_RE = re.compile(r"(20\d{2})[-/.年](\d{1,2})[-/.月](\d{1,2})")

# API 固定参数（从页面 unitbuild.js 调用中提取）
_API_QUERY_DATA = {
    "parseType": "bulidstatic",
    "webId": "40004ff7a7414e1b905713b66adcc2de",
    "tplSetId": "afcde4d731e1493c97a799b831ea6e19",
    "pageType": "column",
    "tagId": "信息列表",
    "editType": "null",
    "pageId": "1fbab08b4e98457186f385eaf634e4db",
}


class MofcomTradeRemedySpider(BeefBaseMixin, scrapy.Spider):
    name = "mofcom_trade_remedy"
    source = "商务部贸易救济调查"
    category = "政策资讯"
    needs_translate = False  # 中文源无需翻译

    custom_settings = {
        "DOWNLOAD_DELAY": 0.5,  # API 请求比静态页面轻量，适当加快
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 30,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._per_spider_limit = MAX_ARTICLES
        self._scheduled_count = 0
        self._seen_urls = set()
        self._current_page = 0  # 当前已请求的页码

    def start_requests(self):
        """直接请求 API 获取文章列表（无需预先访问首页获取 Cookie）"""
        logger.info(f"[{self.name}] 开始 API 分页请求（串行模式）")
        yield from self._request_next_api_page()

    def _request_next_api_page(self):
        """请求下一页 API（串行：每页完成后才请求下一页）

        API 分页通过 paramJson 参数实现（而非 pageNo URL 参数）:
          paramJson = '{"pageNo": 2, "pageSize": 15}'
        """
        if self._scheduled_count >= self._get_max_articles():
            return
        self._current_page += 1

        params = dict(_API_QUERY_DATA)
        params["paramJson"] = json.dumps({"pageNo": self._current_page, "pageSize": PAGE_SIZE})
        yield scrapy.Request(
            f"{API_URL}?{'&'.join(f'{k}={v}' for k, v in params.items())}",
            callback=self.parse_api_list,
            meta={"page": self._current_page, "dont_verify_ssl": True},
            headers={
                "Referer": INDEX_URL,
                "Accept-Language": "zh-CN,zh;q=0.9",
                "X-Requested-With": "XMLHttpRequest",
            },
            dont_filter=True,
        )

    def parse_api_list(self, response):
        """第3步: 解析 API 返回的 HTML 片段，提取文章列表"""
        if self._scheduled_count >= self._get_max_articles():
            return

        try:
            data = response.json()
        except Exception as e:
            logger.warning(f"[{self.name}] API 响应非 JSON: {e}, body[:200]={response.text[:200]}")
            return

        page = response.meta.get("page", 1)
        if not data.get("success"):
            logger.warning(
                f"[{self.name}] API 第{page}页返回失败: message={data.get('message')}, code={data.get('code')}"
            )
            return

        html = data.get("data", {}).get("html", "")
        if not html:
            page = response.meta.get("page", 1)
            logger.warning(f"[{self.name}] 第{page}页 API 返回空 HTML, data={str(data.get('data', {}))[:200]}")
            return

        soup = BeautifulSoup(html, "html.parser")
        candidates = []

        for a in soup.find_all("a", href=True):
            href = (a.get("href") or "").strip()
            title = a.get("title", "") or a.get_text(" ", strip=True)
            if not href or not title:
                continue
            if href.startswith("javascript") or href.startswith("#"):
                continue

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full_url in self._seen_urls:
                continue
            if len(title) < 6:
                continue

            # 从同级 <span> 提取日期
            publish_time = ""
            parent_li = a.find_parent("li")
            if parent_li:
                span = parent_li.find("span")
                if span:
                    span_text = span.get_text(strip=True)
                    dt = self._extract_date(span_text)
                    if dt:
                        publish_time = dt

            candidates.append(
                {
                    "title": title,
                    "url": full_url,
                    "publish_time": publish_time,
                }
            )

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
                headers={"Referer": INDEX_URL},
            )

        page = response.meta.get("page", 1)
        logger.info(
            f"[{self.name}] API 第{page}页提取候选 {len(candidates)}，调度详情 {picked} (累计 {self._scheduled_count}/{self._get_max_articles()})"
        )

        # 如果本页有数据，继续请求下一页（串行模式）
        if len(candidates) > 0 and self._scheduled_count < self._get_max_articles():
            yield from self._request_next_api_page()
        elif len(candidates) == 0:
            logger.info(f"[{self.name}] API 第{page}页无数据，停止翻页")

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

        if not self._is_within_date_range(publish_time):
            return

        yield ArticleItem(
            title=title,
            url=response.url,
            source=self.source,
            category=self.category,
            summary=summary,
            publish_time=publish_time,
            product_type="",
        )

    @staticmethod
    def _extract_title(soup: BeautifulSoup) -> str:
        for selector in ["h1", ".arti_title", ".article-title", ".content-title", ".tit"]:
            node = soup.select_one(selector)
            if node:
                text = node.get_text(" ", strip=True)
                if text:
                    return text
        return ""

    @staticmethod
    def _extract_date(text: str) -> str:
        if not text:
            return ""
        m = _DATE_RE.search(text)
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

    @staticmethod
    def _is_relevant(text: str) -> bool:
        return True  # 关键词过滤已全放开，保留方法签名供兼容
