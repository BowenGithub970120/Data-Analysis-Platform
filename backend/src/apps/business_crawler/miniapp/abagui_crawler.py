"""
阿巴圭小程序价格爬虫 — api.abagui.com
爬取阿巴圭商城小程序中的肉类价格数据
"""

import json
import logging
import os
from typing import Any

import requests
import urllib3

from backend.src.apps.business_crawler.anti_crawl import AntiCrawlSession, DelayScheduler

from .base_crawler import BaseMiniProgramCrawler

logger = logging.getLogger(__name__)

# 抓包类请求的 TLS 校验开关。
# 反爬场景下目标站偶发使用自签 / 过期证书，硬性开启会断流。
# 升级为可配置开关（默认关闭校验，保留反爬兼容能力）：
#   CRAWLER_VERIFY_SSL=true  → 启用证书校验
#   CRAWLER_VERIFY_SSL=false → 禁用证书校验（默认，向后兼容）
_CRAWLER_VERIFY_SSL = os.environ.get("CRAWLER_VERIFY_SSL", "").lower() in ("1", "true", "yes")


class AbaguiCrawler(BaseMiniProgramCrawler):
    """阿巴圭价格爬虫"""

    miniapp_id = "abagui"
    miniapp_name = "阿巴圭"
    miniapp_emoji = "[PKG]"

    default_headers: dict[str, str] = {
        "host": "api.abagui.com",
        "tokentype": "1",
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 "
            "MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI "
            "MiniProgramEnv/Windows WindowsWechat/WMPF "
            "WindowsWechat(0x63090a13) UnifiedPCWindowsWechat(0xf2541a1d) XWEB/19899"
        ),
        "xweb_xhr": "1",
        "content-type": "application/json",
        "platform": "wxmin",
        "accept": "*/*",
        "sec-fetch-site": "cross-site",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "referer": "https://servicewechat.com/wx484bc7e4fc14d0a7/18/page-frame.html",
        "accept-encoding": "gzip, deflate, br",
        "accept-language": "zh-CN,zh;q=0.9",
        "priority": "u=1, i",
    }

    default_api_url: str = "https://api.abagui.com/apiV1/busGoods/lists"

    # 产品类型分组
    PRODUCT_TYPE_GROUPS = [
        ("1,2,7", "1,2,7"),
        ("12,13,14,15,16,17", "12,13,14,15,16,17"),
    ]

    def __init__(self, db_path: str, config: dict[str, Any] | None = None):
        super().__init__(db_path, config)
        self.api_url = self.config.get("api_url", self.default_api_url)
        self.headers = {**self.default_headers}
        custom_headers = self.config.get("headers", {})
        self.headers.update(custom_headers)

        # 反爬: 持久化 Session + 智能延迟
        self._anti_sess = AntiCrawlSession(wechat_app_id="wx484bc7e4fc14d0a7")
        self._anti_sess.set_host("api.abagui.com")
        self._anti_sess.set_extra_headers(self.headers)
        self._delay_sched = DelayScheduler()

    # ---- 增量爬取支持 ----

    def _get_max_published_date(self) -> str | None:
        """获取 DB 中阿巴圭已爬取的最大发布时间，用于增量模式"""
        try:
            conn = self._get_conn()
            row = conn.execute(
                "SELECT MAX(p.date) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source='阿巴圭'"
            ).fetchone()
            conn.close()
            if row and row[0]:
                return str(row[0])
            return None
        except Exception:
            logger.exception("Unexpected error in abagui_crawler")

            return None

    # ---- 主爬取方法 ----

    def fetch_prices(self, **kwargs):
        """从阿巴圭 API 拉取价格数据

        kwargs:
            max_pages: 每个分组最大翻页数（0=不限）
            incremental: 是否增量模式（默认 True）
        """
        if not _CRAWLER_VERIFY_SSL:
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        else:
            logger.debug("CRAWLER_VERIFY_SSL=true, 启用证书校验")

        max_pages = int(kwargs.get("max_pages", 0) or self.config.get("max_pages", 5))
        incremental = kwargs.get("incremental", True)

        since_date: str | None = None
        if incremental:
            since_date = self._get_max_published_date()
            if since_date:
                self._write_log(f"增量模式: 只爬取 > {since_date} 的数据")
            else:
                self._write_log("增量模式: DB 无历史数据，全量爬取")
        else:
            # 全量模式：不限页数
            max_pages = 0
            self._write_log("全量模式: 爬取全部数据 (max_pages=不限)")

        total_count = 0
        for product_type, product_label in self.PRODUCT_TYPE_GROUPS:
            if self.stop_flag:
                break
            self._write_log(f"开始爬取产品类型: {product_label} (max_pages={max_pages})")
            for item_data in self._crawl_one_group(product_type, product_label, max_pages, since_date):
                if self.stop_flag:
                    break
                total_count += 1
                yield item_data

        self._write_log(f"全部爬取完成，共写入 {total_count} 条数据")

    def _crawl_one_group(
        self,
        product_type: str,
        product_label: str,
        max_pages: int,
        since_date: str | None,
    ):
        """爬取单个产品类型分组"""
        page = 1
        total_fetched = 0

        while not self.stop_flag:
            if max_pages > 0 and page > max_pages:
                self._write_log(f"产品类型 {product_label} 达到最大页数 {max_pages}，停止翻页")
                break

            # 翻页延迟（第1页不停，从第2页开始）
            if page > 1:
                self._delay_sched.wait_page(page)

            items, total = self._fetch_page(page, product_type, product_label)
            if not items:
                self._write_log(f"产品类型 {product_label} 第{page}页无数据，停止翻页")
                break

            stop_early = False
            for item_data in items:
                if self.stop_flag:
                    break

                # 增量模式：遇到 <= since_date 的旧数据时，停止该分组翻页
                published_date = item_data.get("published_date", "")
                if since_date and published_date and published_date <= since_date:
                    stop_early = True
                    break

                total_fetched += 1
                yield item_data

            if stop_early:
                self._write_log(f"产品类型 {product_label} 遇到旧数据 (≤{since_date})，停止该分组翻页")
                break

            self._write_log(f"产品类型 {product_label} 已爬 {total_fetched} 条 (第{page}页, 总计{total}条)")

            if total_fetched >= total:
                self._write_log(f"产品类型 {product_label} 已获取全部 {total} 条，完成")
                break

            page += 1

    # ---- 网络请求 ----

    def _fetch_page(self, page: int, product_type: str, product_label: str) -> tuple[list[dict[str, Any]], int]:
        """请求单页数据，返回 (解析后的条目列表, 总数)"""
        payload = {"product_type": product_type, "page": page, "content": ""}
        data = json.dumps(payload, separators=(",", ":"))

        try:
            resp = self._anti_sess.post(self.api_url, data=data, timeout=30)
            if resp is None:
                self._write_log(f"第{page}页请求失败（重试耗尽）", "ERROR")
                return [], 0
            if resp.status_code != 200:
                self._write_log(f"第{page}页 HTTP {resp.status_code}，停止翻页", "ERROR")
                return [], 0
            result = resp.json()
        except requests.RequestException as e:
            self._write_log(f"第{page}页请求失败: {e}", "ERROR")
            return [], 0
        except json.JSONDecodeError as e:
            self._write_log(f"第{page}页 JSON 解析失败: {e}", "ERROR")
            return [], 0

        lists = result.get("data", {}).get("lists", {})
        items = lists.get("data", [])
        total = lists.get("total", 0)

        parsed = [self._parse_item(item, product_label) for item in items]
        return parsed, total

    # ---- 数据解析 ----

    def _parse_item(self, item: dict, product_label: str) -> dict[str, Any]:
        """将阿巴圭 API 条目标准化为 DB 行"""
        sku = item.get("sku", "")
        feeding, spec = self._classify_sku(sku)
        position = item.get("position", "")
        product_category = self._classify_product(product_label, position)

        price_raw = item.get("price", "")
        price = self._convert_price(price_raw)
        created_at = item.get("created_at", "")
        published_date = str(created_at)[:10] if created_at else ""

        # 数量解析：num 字段 + unit 单位转换（公斤/斤 → 吨）
        quantity_val, quantity_unit = self._parse_quantity(item.get("num"), item.get("unit", ""))

        # 货币类型：price_unit 含"元" → RMB
        price_unit_raw = item.get("price_unit", "")
        currency = self._parse_currency(price_unit_raw)

        return {
            "source_miniapp": self.miniapp_id,
            "product_name": item.get("factory", "") or position or "",
            "product_category": position,  # 部位（position 直接对应前端"部位"列）
            "origin": item.get("country", ""),
            "part": item.get("factory", ""),
            "price": price,
            "price_min": None,
            "price_max": None,
            "price_unit": f"{currency} 元/吨",
            "price_type": item.get("goods_type", ""),
            "quantity": str(quantity_val) if quantity_val else "",
            "quantity_unit": quantity_unit,
            "published_date": published_date,
            "article_url": self.api_url,
            "article_title": f"{product_category} - {position}",
            "raw_data": item,
            # 阿巴圭特有字段
            "feeding_mode": feeding,
            "spec": spec,
            "warehouse": item.get("diy_area", ""),
            "brand": item.get("brand", ""),
            "remark": item.get("craft", ""),
        }

    # ---- 静态工具方法 ----

    @staticmethod
    def _classify_sku(sku: str) -> tuple[str, str]:
        """根据 sku 分类：含草饲/谷饲为饲养方式，否则为规格"""
        if not sku:
            return "", ""
        if "草饲" in sku or "谷饲" in sku:
            return sku, ""
        return "", sku

    @staticmethod
    def _classify_product(product_label: str, position: str) -> str:
        """根据产品类型和部位分类"""
        if product_label == "12,13,14,15,16,17":
            return "水产品"
        if "羊" in position:
            return "羊产品"
        if "猪" in position:
            return "猪产品"
        return "牛产品"

    @staticmethod
    def _convert_price(raw_price) -> float | None:
        """将元/公斤转为元/吨（乘以 1000）"""
        if not raw_price:
            return None
        try:
            return round(float(raw_price) * 1000, 2)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _parse_quantity(num, unit: str) -> tuple[float | None, str]:
        """解析数量：num 字段值 + unit 单位转换

        公斤 → 除以 1000 = 吨；斤 → 除以 2000 = 吨
        """
        if not num:
            return None, ""
        try:
            val = float(num)
        except (ValueError, TypeError):
            return None, ""

        unit_lower = (unit or "").strip()

        if "公斤" in unit_lower or "千克" in unit_lower or "kg" in unit_lower:
            return round(val / 1000, 4), "吨"
        if "斤" in unit_lower:
            return round(val / 2000, 4), "吨"
        if "吨" in unit_lower or "t" in unit_lower:
            return val, "吨"
        # 无法识别的单位，保持原值
        return val, unit

    @staticmethod
    def _parse_currency(price_unit: str) -> str:
        """price_unit 含"元"→ RMB"""
        if not price_unit:
            return "RMB"
        if "元" in str(price_unit) or "¥" in str(price_unit) or "￥" in str(price_unit):
            return "RMB"
        if "$" in str(price_unit) or "USD" in str(price_unit).upper():
            return "USD"
        return str(price_unit).strip() or "RMB"
