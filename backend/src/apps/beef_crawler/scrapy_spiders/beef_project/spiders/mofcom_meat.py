"""
商务部大宗农产品进口信息发布（肉类）Scrapy Spider

爬取策略：
  1. 调用 API-Gateway 接口获取文章列表 HTML
  2. 过滤标题含"肉"的条目
  3. 进入详情页提取 PDF 下载链接
"""

import json as _json
import logging
import random
import re
from datetime import datetime
from urllib.parse import unquote, urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.config import USER_AGENTS
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

LIST_URL = "https://wms.mofcom.gov.cn/dzncpjkxxfb/index.html"
BASE_URL = "https://wms.mofcom.gov.cn"
API_URL = "https://wms.mofcom.gov.cn/api-gateway/jpaas-publish-server/front/page/build/unit"

API_PARAMS = {
    "parseType": "bulidstatic",
    "webId": "98f896ebfd974b31bdab8cdc229ca05c",
    "tplSetId": "515f1d91ca2642228f5a4e676dde4316",
    "pageType": "column",
    "tagId": "信息列表",
    "editType": "null",
    "pageId": "64c5d9c696d94d53b0b7d47869814eb1",
}

# 关键词过滤已全局放开（beef_keywords.py skip_filter=True），此处保留空列表供兼容
MEAT_KEYWORDS = []
# 增加文章数限制，支持全量爬取
MAX_ARTICLES = 500  # 默认上限（调度器会通过 _per_spider_limit 覆盖）


class MofcomMeatScrapySpider(BeefBaseMixin, scrapy.Spider):
    """商务部大宗农产品进口信息发布（肉类）爬虫"""

    name = "mofcom_meat"
    source = "商务部大宗农产品进口（肉类）"
    category = "报告"
    needs_translate = False  # 中文源无需翻译

    custom_settings = {
        "DOWNLOAD_DELAY": 1.5,
        "CONCURRENT_REQUESTS": 2,
        "DOWNLOAD_TIMEOUT": 30,
        "RETRY_TIMES": 2,
        "RETRY_HTTP_CODES": [500, 502, 503, 504, 408],
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._new_article_count = 0
        self._last_article_date = ""  # 记录本次爬取的最新文章日期
        # 全量爬取模式：禁用增量模式，确保获取所有文章
        self._incremental_mode = False
        self._last_crawl_date = ""
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = MAX_ARTICLES

    def start_requests(self):
        # 构建首请求 URL（带查询参数）
        from urllib.parse import urlencode

        first_url = f"{API_URL}?{urlencode(API_PARAMS)}"
        yield scrapy.Request(
            first_url,
            method="GET",
            callback=self.parse_list,
            meta={"dont_verify_ssl": True},
            headers={
                "User-Agent": random.choice(USER_AGENTS),
                "Accept": "application/json, text/html, */*;q=0.9",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Referer": LIST_URL,
                "X-Requested-With": "XMLHttpRequest",
                "Connection": "keep-alive",
            },
        )

    def parse_list(self, response):
        """解析 API 返回，提取含"肉"的文章列表"""
        try:
            # 商务部 API 返回 GBK 编码，必须手动解码
            raw_bytes = response.body
            try:
                text = raw_bytes.decode("gbk", errors="replace")
            except Exception as _exc:
                logger.exception("Suppressed error in mofcom_meat")
                text = response.text
            data = _json.loads(text)
        except Exception as e:
            logger.error(f"[{self.name}] API 响应解析失败: {e}")
            return

        if not data.get("success"):
            logger.error(f"[{self.name}] API 返回失败: {data.get('message', '')}")
            return

        html_content = data.get("data", {}).get("html", "")
        if not html_content:
            return

        soup = BeautifulSoup(html_content, "html.parser")
        seen_urls = set()
        count = 0

        for a in soup.find_all("a", href=True):
            if count >= self._get_max_articles():
                break

            title = a.get("title", "") or a.get_text(strip=True)
            href = a.get("href", "")

            if not href or href.startswith("#") or href.startswith("javascript"):
                continue

            full_url = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)

            # 从 span 提取日期
            pub_time = ""
            parent = a.parent
            if parent:
                span = parent.find("span")
                if span:
                    dm = re.search(r"(\d{4}-\d{2}-\d{2})", span.get_text())
                    if dm:
                        pub_time = dm.group(1)

            count += 1
            yield scrapy.Request(
                full_url,
                callback=self.parse_detail,
                meta={
                    "dont_verify_ssl": True,
                    "title": title,
                    "pub_time": pub_time,
                    "detail_url": full_url,
                },
                headers={
                    "User-Agent": random.choice(USER_AGENTS),
                    "Referer": LIST_URL,
                },
            )

        logger.info(f"[{self.name}] 列表页解析完成，共 {count} 篇通过筛选")

        # ── 翻页：从 pagination queryData 提取总页数 ──────────────
        page_info_match = re.search(
            r"queryData\s*=\s*(\{[^}]+\})",
            html_content,
            re.DOTALL,
        )
        current_page = response.meta.get("page", 1)
        if page_info_match and current_page == 1:
            try:
                page_data = _json.loads(page_info_match.group(1))
                total_count = int(page_data.get("totalCount", 0) or page_data.get("total", 0))
                page_size = int(page_data.get("pageSize", 15))
                total_pages = (total_count + page_size - 1) // page_size if total_count else 1
                logger.info(f"[{self.name}] 共 {total_count} 条，{total_pages} 页")
                for pg in range(2, total_pages + 1):
                    if count >= self._get_max_articles():
                        break
                    pg_url = (
                        f"{API_URL}?parseType=bulidstatic"
                        f"&webId=98f896ebfd974b31bdab8cdc229ca05c"
                        f"&tplSetId=515f1d91ca2642228f5a4e676dde4316"
                        f"&pageType=column&tagId=%E4%BF%A1%E6%81%AF%E5%88%97%E8%A1%A8"
                        f"&editType=null&pageId=64c5d9c696d94d53b0b7d47869814eb1"
                        f"&pageIndex={pg}&pageSize={page_size}"
                    )
                    yield scrapy.Request(
                        pg_url,
                        method="GET",
                        callback=self.parse_list,
                        meta={"dont_verify_ssl": True, "page": pg},
                        headers={
                            "User-Agent": random.choice(USER_AGENTS),
                            "Accept": "application/json, text/html, */*;q=0.9",
                            "Accept-Language": "zh-CN,zh;q=0.9",
                            "Referer": LIST_URL,
                            "X-Requested-With": "XMLHttpRequest",
                            "Connection": "keep-alive",
                        },
                        dont_filter=True,
                    )
            except Exception as e:
                logger.warning(f"[{self.name}] 解析分页信息失败: {e}")

    def parse_detail(self, response):
        """从详情页提取所有文件链接（PDF / Word / Excel 等）"""
        title = response.meta.get("title", "")
        pub_time = response.meta.get("pub_time", "")
        detail_url = response.meta.get("detail_url", response.url)

        soup = BeautifulSoup(response.text, "html.parser")

        # 收集所有文件下载链接
        file_urls = []
        seen_hrefs = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            # BeautifulSoup 会自动将 &amp; 还原为 &，但保险起见做一次替换
            href = href.replace("&amp;", "&")
            full = href if href.startswith("http") else urljoin(BASE_URL, href)
            if full in seen_hrefs:
                continue
            # 匹配商务部 API 下载链接（fileUrl 或 fileName 参数，可能含 &amp; 编码）
            href_lower = href.lower()
            is_mofcom_dl = (
                ("jpaas-web-server" in href_lower or "cms_files" in href_lower or "filemanager" in href_lower)
                and "download" in href_lower
                and ("fileurl=" in href_lower or "filename=" in href_lower)
            )
            if is_mofcom_dl or re.search(r"\.(?:pdf|docx?|xlsx?|pptx?|csv|zip|rar)(\?|$)", href, re.IGNORECASE):
                file_urls.append(full)
                seen_hrefs.add(full)

        # 构建摘要：列出所有文件名
        file_names = []
        for fu in file_urls:
            fn_match = re.search(r"fileName=([^&]+)", fu)
            if fn_match:
                file_names.append(unquote(fn_match.group(1)))
            else:
                # 从路径末尾取文件名
                path_part = fu.split("?")[0].rstrip("/")
                file_names.append(unquote(path_part.split("/")[-1]))

        if file_names:
            summary = "附件：" + "；".join(file_names)
        else:
            summary = "商务部发布的大宗农产品进口信息（肉类）。"

        # 补充发布日期
        if not pub_time:
            for el in soup.find_all(string=re.compile(r"发布(时间|日期)")):
                text = el.parent.get_text() if el.parent else ""
                dm = re.search(r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2})", text)
                if dm:
                    pub_time = self._norm_date(dm.group(1))
                    break
            if not pub_time:
                dm = re.search(r"(\d{4}-\d{2}-\d{2})", response.text[:3000])
                if dm:
                    pub_time = dm.group(1)

        final_pub_time = pub_time or datetime.now().strftime("%Y-%m-%d")
        if final_pub_time > self._last_article_date:
            self._last_article_date = final_pub_time

        if not self._is_within_date_range(final_pub_time):
            return

        self._new_article_count += 1
        yield ArticleItem(
            title=title,
            url=file_urls[0] if file_urls else detail_url,  # 首个文件链接作为主 url
            source=self.source,
            category=self.category,
            summary=summary,
            publish_time=final_pub_time,
            product_type="",
            file_urls=_json.dumps(file_urls, ensure_ascii=False) if file_urls else None,
            file_info=None,
        )

    def closed(self, reason):
        """爬虫关闭时保存增量爬取状态"""
        self._save_crawl_state()

    @staticmethod
    def _norm_date(raw: str) -> str:
        raw = raw.strip().replace("年", "-").replace("月", "-").replace("日", "").replace("/", "-")
        dm = re.match(r"(\d{4}-\d{1,2}-\d{1,2})", raw)
        if dm:
            parts = dm.group(1).split("-")
            return f"{parts[0]}-{int(parts[1]):02d}-{int(parts[2]):02d}"
        return ""
