"""
Scot Consultoria - 巴西农业咨询公司新闻爬虫

爬取策略：
  1. 翻页抓取列表（/noticias/todas-noticias/?ref=smn&page=N），直至达到文章上限或无更多内容
  2. 列表页直接提取标题、日期、摘要（无需进详情页）
  3. 葡语关键词过滤，只保留与牛、猪和畜牧业相关的内容
  4. TranslatePipeline 负责翻译标题和摘要

网站特点：
  - 巴西最大的农业咨询公司之一
  - 提供实时市场报价和行业动态
  - 内容专业性强，涵盖牛、猪、饲料、汇率等

网络：使用代理 127.0.0.1:7890
"""

import logging
import re
from datetime import datetime, timedelta
from urllib.parse import urlencode, urljoin

import scrapy
from bs4 import BeautifulSoup

from backend.src.apps.beef_crawler.proxy_config import get_proxy_for_spider
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.beef_keywords import (
    is_beef_related_es,
    is_beef_related_pt,
)
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.items import ArticleItem
from backend.src.apps.beef_crawler.scrapy_spiders.beef_project.spiders._base import BeefBaseMixin

logger = logging.getLogger(__name__)

# 日期解析正则表达式
_PT_DATE_RE = re.compile(r"(\d{1,2})\s+(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)", re.IGNORECASE)

_PT_TIME_RE = re.compile(r"(\d+)h\s+(\d+)m", re.IGNORECASE)

# 月份映射
MONTH_MAP = {
    "jan": 1,
    "fev": 2,
    "mar": 3,
    "abr": 4,
    "mai": 5,
    "jun": 6,
    "jul": 7,
    "ago": 8,
    "set": 9,
    "out": 10,
    "nov": 11,
    "dez": 12,
}

BASE_URL = "https://www.scotconsultoria.com.br"
LIST_URL = "https://www.scotconsultoria.com.br/noticias/todas-noticias/"


def _parse_pt_date_time(date_str: str, time_str: str) -> str:
    """解析葡萄牙语日期和时间"""
    try:
        # 解析日期
        date_match = _PT_DATE_RE.search(date_str)
        if not date_match:
            return datetime.now().strftime("%Y-%m-%d")

        day, month_abbr = int(date_match.group(1)), date_match.group(2).lower()
        month = MONTH_MAP.get(month_abbr, datetime.now().month)

        # 假设是当前年份（网站显示的是相对日期）
        year = datetime.now().year

        # 解析时间
        time_match = _PT_TIME_RE.search(time_str)
        if time_match:
            hour, minute = int(time_match.group(1)), int(time_match.group(2))
        else:
            hour, minute = 0, 0

        # 创建完整日期时间对象
        dt = datetime(year, month, day, hour, minute)

        # 如果日期在未来（可能是去年的数据），调整年份
        if dt > datetime.now():
            dt = datetime(year - 1, month, day, hour, minute)

        return dt.strftime("%Y-%m-%d")

    except Exception as e:
        logger.warning(f"日期解析失败: {date_str} {time_str}, 错误: {e}")
        return datetime.now().strftime("%Y-%m-%d")


def _parse_relative_time(text: str) -> str:
    """解析相对时间（如 'há 2 horas'）"""
    text_lower = text.lower()
    now = datetime.now()

    if "hora" in text_lower:
        match = re.search(r"(\d+)\s+hora", text_lower)
        if match:
            hours = int(match.group(1))
            dt = now - timedelta(hours=hours)
            return dt.strftime("%Y-%m-%d")

    elif "dia" in text_lower:
        match = re.search(r"(\d+)\s+dia", text_lower)
        if match:
            days = int(match.group(1))
            dt = now - timedelta(days=days)
            return dt.strftime("%Y-%m-%d")

    elif "semana" in text_lower:
        match = re.search(r"(\d+)\s+semana", text_lower)
        if match:
            weeks = int(match.group(1))
            dt = now - timedelta(weeks=weeks)
            return dt.strftime("%Y-%m-%d")

    return now.strftime("%Y-%m-%d")


class ScotConsultoriaScrapySpider(BeefBaseMixin, scrapy.Spider):
    """Scot Consultoria 农业咨询新闻爬虫（巴西，需代理）"""

    name = "scot_consultoria"
    source = "Scot Consultoria（巴西）"
    category = "市场分析"

    MAX_ARTICLES = 500  # 默认上限（调度器会通过 _per_spider_limit 覆盖）

    custom_settings = {
        "DOWNLOAD_DELAY": 2.0,
        "CONCURRENT_REQUESTS": 1,
        "DOWNLOAD_TIMEOUT": 30,
        "RETRY_TIMES": 3,
    }

    _UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._count = 0
        # 爬取条数限制（由调度器通过 spider_opened 信号设置）
        self._per_spider_limit = self.MAX_ARTICLES
        # 代理支持
        self._proxy_url = None
        proxy = get_proxy_for_spider(self.name)
        if proxy:
            self._proxy_url = proxy.get("https") or proxy.get("http")

    def start_requests(self):
        """生成翻页请求"""
        page = 1
        while self._count < self._get_max_articles():
            params = {"ref": "smn"}
            if page > 1:
                params["page"] = page

            url = f"{LIST_URL}?{urlencode(params)}"

            meta = {
                "custom_ua": True,
                "dont_verify_ssl": True,
                "page": page,
            }
            if self._proxy_url:
                meta["proxy"] = self._proxy_url

            yield scrapy.Request(
                url,
                callback=self.parse_list,
                meta=meta,
                headers={
                    "User-Agent": self._UA,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                    "Referer": BASE_URL,
                    "Accept-Encoding": "gzip, deflate, br",
                },
            )
            page += 1

    def parse_list(self, response):
        """解析新闻列表页"""
        if self._count >= self._get_max_articles():
            return

        text = self._ensure_text(response)
        soup = BeautifulSoup(text, "html.parser")

        # 尝试多种选择器来定位新闻项（兼容站点改版后的 DOM）
        news_selectors = [
            "li.coluna-riscoV",
            "li.canal_posicao",
            "li.canal_posicaoC",
            "ul.ulm181 > li",
            "ul.display_canal2 > li",
            "article.news-item",
            "div.news-item",
            "div.news-article",
            "article",
            "div[class*='news']",
            "div[class*='article']",
            "li.news-item",
            "li[class*='news']",
        ]

        news_items = []
        for selector in news_selectors:
            items = soup.select(selector)
            if items:
                news_items = items
                logger.info(f"使用选择器: {selector}, 找到 {len(items)} 个新闻项")
                break

        # 如果标准选择器仍未命中，回退到标题链接容器
        if not news_items:
            title_links = soup.select("h2 a[href], h3 a[href], h4 a[href]")
            containers = []
            for a in title_links:
                li = a.find_parent("li")
                containers.append(li or a.parent)
            news_items = [c for c in containers if c]
            if news_items:
                logger.info(f"通过标题链接回退找到 {len(news_items)} 个新闻项")

        found = 0
        for item in news_items:
            if self._count >= self._get_max_articles():
                break

            try:
                # 提取标题
                title_el = item.select_one("h2, h3, h4, .title, .news-title, .article-title")
                if not title_el:
                    # 尝试查找第一个包含文本的标题元素
                    for tag in item.find_all(["h2", "h3", "h4", "strong", "b"]):
                        if tag.get_text(strip=True):
                            title_el = tag
                            break

                if not title_el:
                    continue

                title = title_el.get_text(strip=True)
                if not title:
                    continue

                # 检查是否与牛、猪、畜牧业相关
                title_lower = title.lower()
                is_relevant = (
                    is_beef_related_pt(title_lower)
                    or is_beef_related_es(title_lower)
                    or any(
                        kw in title_lower
                        for kw in [
                            "boi",
                            "gado",
                            "bovino",
                            "suíno",
                            "suino",
                            "porco",
                            "carne",
                            "mercado",
                            "cotação",
                            "cotacao",
                            "preço",
                            "preco",
                            "pecuária",
                            "pecuaria",
                            "agricultura",
                            "agronegócio",
                            "agronegocio",
                        ]
                    )
                )

                if not is_relevant:
                    continue

                # 提取时间信息
                time_el = item.select_one("span.time, div.time, time, .publish-time")
                time_text = time_el.get_text(strip=True) if time_el else ""

                # 提取日期信息
                date_el = item.select_one("span.date, div.date, .publish-date")
                date_text = date_el.get_text(strip=True) if date_el else ""

                # 提取摘要
                summary_el = item.select_one("p, .summary, .excerpt, .article-excerpt")
                if not summary_el:
                    # 尝试查找第一个段落
                    summary_el = item.find("p")

                summary_pt = summary_el.get_text(strip=True)[:200] if summary_el else ""

                # 提取链接
                link_el = item.select_one("a[href]")
                url = ""
                if link_el:
                    href = link_el.get("href", "")
                    if href:
                        url = href if href.startswith("http") else urljoin(BASE_URL, href)

                # 处理发布时间
                pub_time = datetime.now().strftime("%Y-%m-%d")

                if date_text and time_text:
                    # 有具体的日期和时间
                    pub_time = _parse_pt_date_time(date_text, time_text)
                elif time_text:
                    # 只有相对时间
                    pub_time = _parse_relative_time(time_text)

                if not self._is_within_date_range(pub_time):
                    continue

                # 创建新闻项
                item_data = ArticleItem(
                    title=title,
                    url=url if url else f"{LIST_URL}#{self._count}",
                    source=self.source,
                    category=self.category,
                    summary=summary_pt,
                    publish_time=pub_time,
                    product_type="",
                )

                self._count += 1
                found += 1
                yield item_data

            except Exception as e:
                logger.error(f"解析新闻项时出错: {e}")
                continue

        logger.info(f"[{self.name}] 第 {response.meta['page']} 页: {found} 篇通过筛选，累计 {self._count}")

        # 如果没有找到相关内容，提前结束爬取
        if not found and response.meta["page"] > 1:
            self.crawler.engine.close_spider(self, "no more relevant content")

    @staticmethod
    def _ensure_text(response) -> str:
        """确保响应体被解码为文本（处理 gzip 压缩 / 二进制响应）"""
        if hasattr(response, "text"):
            return response.text
        import gzip as _gzip

        body = response.body or b""
        try:
            body = _gzip.decompress(body)
        except Exception:
            pass
        return body.decode("utf-8", errors="replace")

    def closed(self, reason):
        """爬虫关闭时的日志记录"""
        self._save_crawl_state()
        logger.info(f"[{self.name}] 爬虫结束，原因: {reason}, 共获取 {self._count} 篇文章")
