"""
BLS（美国劳工统计局）CPI/PPI 肉类价格报告 Scrapy Spider

直接抓取 CPI 和 PPI 两个固定 URL 的新闻稿，
提取肉类相关段落和表格数据构建摘要。
需要完整的 Sec-Fetch-* 请求头绕过 WAF。
"""

import logging
import re
from datetime import datetime

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem

logger = logging.getLogger(__name__)

BASE_URL = "https://www.bls.gov"

REPORTS = [
    {"url": f"{BASE_URL}/news.release/cpi.nr0.htm", "name": "CPI消费者价格指数", "title_prefix": "美国CPI报告"},
    {"url": f"{BASE_URL}/news.release/ppi.nr0.htm", "name": "PPI生产者价格指数", "title_prefix": "美国PPI报告"},
]

MEAT_KEYWORDS = ["beef", "pork", "poultry", "livestock", "meat", "cattle", "veal", "ham", "bacon"]

_DATE_RE = re.compile(
    r"(January|February|March|April|May|June|July|August|September|October|November|December)"
    r"\s+\d{1,2},\s+\d{4}",
    re.I,
)
_MONTH_MAP = {
    "january": "01",
    "february": "02",
    "march": "03",
    "april": "04",
    "may": "05",
    "june": "06",
    "july": "07",
    "august": "08",
    "september": "09",
    "october": "10",
    "november": "11",
    "december": "12",
}

# BLS 需要完整的 Sec-Fetch-* 头才能正常访问
BLS_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Cache-Control": "max-age=0",
}


class BlsScrapySpider(scrapy.Spider):
    """BLS 美国劳工统计局 CPI/PPI 肉类价格报告爬虫"""

    name = "bls"
    source = "BLS（美国劳工统计局）"
    category = "报告"

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 1,
        "DOWNLOAD_TIMEOUT": 45,
        "RETRY_TIMES": 3,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from backend.src.apps.beef_crawler.proxy_config import get_proxy_for_spider

        self._start_date = kwargs.get("start_date", "")
        self._end_date = kwargs.get("end_date", "")
        proxy = get_proxy_for_spider(self.name)
        self._proxy_url = proxy.get("https") or proxy.get("http") if proxy else None

    def start_requests(self):
        for report in REPORTS:
            meta = {
                "report": report,
                "custom_ua": True,
                "dont_verify_ssl": True,
                "use_curl_cffi": True,
                "impersonate": "chrome124",
            }
            if self._proxy_url:
                meta["proxy"] = self._proxy_url
            yield scrapy.Request(
                report["url"],
                callback=self.parse_report,
                meta=meta,
                headers=BLS_HEADERS,
            )

    def parse_report(self, response):
        """解析 CPI/PPI 新闻稿"""
        report = response.meta["report"]

        # 强制 utf-8
        try:
            text = response.body.decode("utf-8", errors="replace")
        except Exception as _exc:
            logger.exception("Suppressed error in bls")
            text = response.text

        soup = BeautifulSoup(text, "html.parser")

        # 提取页面标题
        page_title = ""
        h1 = soup.find("h1")
        if h1:
            page_title = h1.get_text(strip=True)
        if not page_title:
            title_tag = soup.find("title")
            page_title = title_tag.get_text(strip=True).split(" - ")[0].strip() if title_tag else report["title_prefix"]

        # 发布日期
        pub_time = ""
        for p in soup.find_all("p"):
            text_p = p.get_text(strip=True)
            if "released" in text_p.lower() or _DATE_RE.search(text_p):
                pub_time = self._parse_bls_date(text_p)
                if pub_time:
                    break
        if not pub_time:
            pub_time = datetime.now().strftime("%Y-%m-%d")

        # 食品/肉类表格数据
        food_kws = [
            "food",
            "beef",
            "pork",
            "poultry",
            "meat",
            "livestock",
            "cattle",
            "meats",
            "veal",
            "foods",
            "feedstuffs",
        ]
        food_rows = []
        for table in soup.find_all("table"):
            for row in table.find_all("tr"):
                cols = [td.get_text(strip=True) for td in row.find_all(["td", "th"])]
                if not cols:
                    continue
                if all(not c.replace(".", "").replace("-", "").replace(" ", "").isdigit() for c in cols if c):
                    continue
                row_text = " ".join(cols).lower()
                if any(k in row_text for k in food_kws):
                    food_rows.append(cols)

        # 构建摘要
        SKIP_PATTERNS = [
            "official website",
            "https://",
            "Footnotes",
            "means it's official",
            "encrypted and transmitted",
            "sensitive information",
            "make sure you're",
        ]
        real_paras = []
        for p in soup.find_all("p"):
            t = p.get_text(" ", strip=True)
            if len(t) < 40:
                continue
            if any(skip.lower() in t.lower() for skip in SKIP_PATTERNS):
                continue
            real_paras.append(t)

        summary_parts = []
        if real_paras:
            summary_parts.extend(real_paras[:2])
        if food_rows:
            table_text = "；".join(" ".join(c for c in row[:4] if c) for row in food_rows[:5])
            summary_parts.append(f"[食品价格变动] {table_text}")

        summary = " | ".join(summary_parts)[:400]
        if not summary:
            summary = f"BLS {report['name']} 最新数据，详情请点击原文。"
        if len(summary) > 400:
            summary = summary[:400] + "……"

        title = f"{report['title_prefix']}（{pub_time[:7]}）：{page_title[:60]}"
        unique_url = f"{report['url']}#{pub_time[:7]}"

        # 提取PDF链接
        pdf_urls = []
        for link in soup.find_all("a", href=True):
            href = link["href"]
            link_text = link.get_text(strip=True).lower()
            # 查找包含"pdf"、"download"等关键词的链接
            if href.lower().endswith(".pdf") or "pdf" in href.lower() or "download" in link_text:
                if href.startswith("/"):
                    href = f"{BASE_URL}{href}"
                if href not in pdf_urls:
                    pdf_urls.append(href)

        item = ArticleItem(
            title=title,
            url=unique_url,
            source=self.source,
            category=self.category,
            summary=summary,
            publish_time=pub_time,
            product_type="",
            pdf_urls=pdf_urls,
        )
        # page_title 和 summary 都是英文，需要翻译
        # 注意：title 前缀已是中文（"美国CPI报告..."），TranslatePipeline 的中文占比检测
        # 会因为前缀而跳过整个标题，所以在这里提前翻译 page_title 部分再拼回去
        try:
            from backend.src.apps.beef_crawler.translator import is_configured
            from backend.src.apps.beef_crawler.translator import translate_to_zh_improved as translate_to_zh

            if is_configured() and page_title:
                translated_page_title = translate_to_zh(page_title)
                item["title"] = f"{report['title_prefix']}（{pub_time[:7]}）：{translated_page_title[:80]}"
        except Exception as _exc:
            logger.exception("Suppressed error in bls")
            pass
        # summary 是纯英文，交给 TranslatePipeline 统一处理
        item["_needs_translate"] = True
        if not self._is_within_date_range(pub_time):
            return
        yield item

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

    @staticmethod
    def _parse_bls_date(raw: str) -> str:
        m = _DATE_RE.search(raw)
        if not m:
            return ""
        parts = m.group(0).replace(",", "").split()
        month = _MONTH_MAP.get(parts[0].lower(), "01")
        day = parts[1].zfill(2)
        year = parts[2]
        return f"{year}-{month}-{day}"
