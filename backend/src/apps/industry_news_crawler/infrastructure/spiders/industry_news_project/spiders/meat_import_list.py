"""
海关总署 输华肉类产品名单爬虫 v4

修改说明 v4:
  1. 使用 urllib 替代 requests（解决 Windows 上 400 错误）
  2. 使用 html.unescape 处理 HTML 实体编码
  3. 保持 PostBack 机制获取所有6个大洲数据
  4. 正确处理 rowspan 表格

地区按钮 ID：
  北美洲: ctl00$ContentPlaceHolder1$LinkBMZ（默认显示）
  大洋洲: ctl00$ContentPlaceHolder1$LinkDYZ
  非洲:   ctl00$ContentPlaceHolder1$LinkFZ
  南美洲: ctl00$ContentPlaceHolder1$LinkNMZ
  欧洲:   ctl00$ContentPlaceHolder1$LinkOZ
  亚洲:   ctl00$ContentPlaceHolder1$LinkYZ

数据存储：
  存入 monitor_enterprises 表（source='输华肉类产品名单'）
"""

import html as html_module
import logging
import urllib.parse
import urllib.request
from datetime import datetime

import scrapy
from bs4 import BeautifulSoup

from backend.src.shared.core.ssrf import guard_request

logger = logging.getLogger(__name__)


class MeatImportListSpider(scrapy.Spider):
    """输华肉类产品名单爬虫 - 通过 ASP.NET PostBack 爬取所有地区"""

    name = "meat_import_list"
    source = "输华肉类产品名单"
    category = "企业监听"

    BASE_URL = "http://43.248.49.223"
    LIST_URL = "http://43.248.49.223/AP_NameListSearchMeat.aspx?type=%E8%82%89%E7%B1%BB"

    custom_settings = {
        "DOWNLOAD_DELAY": 3.0,
        "CONCURRENT_REQUESTS": 1,
        "DOWNLOAD_TIMEOUT": 90,
        "RETRY_TIMES": 3,
        "RETRY_HTTP_CODES": [500, 502, 503, 504, 408],
    }

    _UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    )

    # 各地区对应的 PostBack 目标
    REGIONS = [
        ("北美洲", "ctl00$ContentPlaceHolder1$LinkBMZ"),
        ("大洋洲", "ctl00$ContentPlaceHolder1$LinkDYZ"),
        ("非洲", "ctl00$ContentPlaceHolder1$LinkFZ"),
        ("南美洲", "ctl00$ContentPlaceHolder1$LinkNMZ"),
        ("欧洲", "ctl00$ContentPlaceHolder1$LinkOZ"),
        ("亚洲", "ctl00$ContentPlaceHolder1$LinkYZ"),
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._fetched_count = 0
        self._session = None

    def _create_request(self, url, data=None):
        """创建 urllib 请求"""
        headers = {
            "User-Agent": self._UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Referer": self.LIST_URL,
        }
        if data:
            data = urllib.parse.urlencode(data).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = urllib.request.Request(url, data=data, headers=headers)
        return req

    def _fetch_page(self, url, data=None):
        """获取页面内容"""
        req = self._create_request(url, data)
        try:
            with urllib.request.urlopen(guard_request(req), timeout=60) as response:
                html_content = response.read().decode("utf-8")
                # 处理HTML实体
                html_content = html_module.unescape(html_content)
                return html_content
        except Exception as e:
            logger.error(f"获取页面失败: {e}")
            return ""

    def start_requests(self):
        """返回一个虚拟请求，触发 parse 方法进行实际爬取"""
        yield scrapy.Request(
            url=self.LIST_URL,
            callback=self.parse,
            dont_filter=True,
            meta={"use_urllib": True},  # 标记使用urllib而非scrapy请求
        )

    def parse(self, response):
        """使用urllib获取数据并解析"""
        html = self._fetch_page(self.LIST_URL)

        if not html:
            logger.error("无法获取主页内容")
            return

        # 解析主页
        soup = BeautifulSoup(html, "lxml")

        viewstate = self._get_hidden_value(soup, "__VIEWSTATE") or ""
        viewstate_gen = self._get_hidden_value(soup, "__VIEWSTATEGENERATOR") or ""
        event_validation = self._get_hidden_value(soup, "__EVENTVALIDATION") or ""
        hf_download = self._get_hidden_value(soup, "ctl00$ContentPlaceHolder1$HFDOWNLOAD") or ""
        location_url = self._get_hidden_value(soup, "ctl00$locationUrl") or ""

        logger.info(
            f"[{self.name}] 主页解析完成，"
            f"__VIEWSTATE长度: {len(viewstate)}, "
            f"__EVENTVALIDATION长度: {len(event_validation)}"
        )

        # 先解析第一个地区（北美洲，默认显示）
        for item in self._parse_page(html, "北美洲"):
            self._fetched_count += 1
            yield item

        # 通过 PostBack 请求其余地区
        form_base = {
            "__VIEWSTATE": viewstate,
            "__VIEWSTATEGENERATOR": viewstate_gen,
            "__EVENTVALIDATION": event_validation,
            "__EVENTARGUMENT": "",
            "ctl00$ContentPlaceHolder1$HFDOWNLOAD": hf_download,
            "ctl00$locationUrl": location_url,
        }

        for region_name, event_target in self.REGIONS[1:]:  # 跳过北美洲
            form_data = dict(form_base)
            form_data["__EVENTTARGET"] = event_target

            # 使用 urllib 获取 PostBack 响应
            html = self._fetch_page(self.LIST_URL, form_data)

            if html:
                items_count = 0
                for item in self._parse_page(html, region_name):
                    self._fetched_count += 1
                    items_count += 1
                    yield item
                logger.info(f"[{self.name}] {region_name}: 解析出 {items_count} 条记录")
            else:
                logger.error(f"[{self.name}] {region_name}: 获取页面失败")

    def _parse_page(self, html: str, region_hint: str):
        """解析HTML页面，返回enterprise item列表"""
        if not html:
            logger.warning(f"[{self.name}] {region_hint}: 空页面")
            return

        soup = BeautifulSoup(html, "lxml")
        tables = soup.find_all("table")

        if len(tables) < 2:
            logger.warning(f"[{self.name}] {region_hint}: 未找到数据表格")
            return

        data_table = tables[1]
        rows = data_table.find_all("tr")
        logger.info(f"[{self.name}] {region_hint}: 找到 {len(rows)} 行")

        records = self._parse_rowspan_table(rows)

        for rec in records:
            item = self._build_item(rec)
            if item:
                yield item

    def _parse_rowspan_table(self, rows: list) -> list:
        """
        解析含 rowspan 的 HTML 表格，展开为完整记录列表。

        表格结构：
          列0: 国家和地区（rowspan跨多行）
          列1: 产品分类（rowspan跨多行）
          列2: 产品名称（每行不同）
          列3: 准入状态（可选）
          列4: 备注（可选）
        """
        records = []
        pending = {}  # col -> (remaining_rows, value)

        for row_idx, row in enumerate(rows):
            if row_idx == 0:
                continue  # 跳过表头

            cells = row.find_all(["td", "th"])
            full_row = []
            cell_iter = iter(cells)

            for col in range(5):
                if col in pending and pending[col][0] > 0:
                    full_row.append(pending[col][1])
                    pending[col] = (pending[col][0] - 1, pending[col][1])
                    if pending[col][0] <= 0:
                        del pending[col]
                else:
                    try:
                        cell = next(cell_iter)
                        text = cell.get_text(separator=" ", strip=True)
                        text = text.replace("\xa0", "").strip()
                        full_row.append(text)

                        rowspan = cell.get("rowspan")
                        if rowspan and int(rowspan) > 1:
                            remaining = int(rowspan) - 1
                            pending[col] = (remaining, text)
                    except StopIteration:
                        full_row.append("")

            while len(full_row) < 5:
                full_row.append("")

            product_name = full_row[2]
            if not product_name:
                continue

            records.append(
                {
                    "country": full_row[0],
                    "product_category": full_row[1],
                    "product_name": product_name,
                    "status": full_row[3],
                    "note": full_row[4],
                }
            )

        return records

    def _get_hidden_value(self, soup: "BeautifulSoup", name: str) -> str:
        """从 soup 中提取指定隐藏字段的值"""
        el = soup.find("input", {"name": name})
        if el:
            return el.get("value", "") or ""
        return ""

    def _build_item(self, rec: dict) -> dict | None:
        """构建 Item"""
        country = rec.get("country", "")
        product_name = rec.get("product_name", "")

        if not country or not product_name:
            return None

        return {
            "source": self.source,
            "enterprise_name": country,  # 以国家/地区作为企业名
            "register_no": f"{country}_{rec.get('product_category', '')}_{product_name}",  # 用于去重
            "country": country,
            "region": "",
            "product_category": rec.get("product_category", ""),
            "product_types": product_name,
            "status": rec.get("status", ""),
            "note": rec.get("note", ""),
            "url": self.LIST_URL,
            "publish_time": datetime.now().strftime("%Y-%m-%d"),
        }
