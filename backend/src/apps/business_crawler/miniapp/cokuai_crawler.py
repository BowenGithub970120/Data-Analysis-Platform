"""
酷快小程序价格爬虫 — admin.cokuai.com
爬取酷快商城小程序中的牛肉/猪肉/水产品价格数据
"""

import logging
from typing import Any

from backend.src.apps.business_crawler.anti_crawl import AntiCrawlSession, DelayScheduler, RequestBudget

from .base_crawler import BaseMiniProgramCrawler

logger = logging.getLogger(__name__)

# 酷快单次任务最大页数（按 50 条/页 = 150 条，约 1-2 周数据量）
COKUAI_MAX_PAGES = 3
# 酷快单次任务默认请求预算（max_pages + 1 接口 = 4）— 留余量给登录 + 重试
COKUAI_DEFAULT_BUDGET = 8


class CokuaiCrawler(BaseMiniProgramCrawler):
    """酷快价格爬虫"""

    miniapp_id = "cokuai"
    miniapp_name = "酷快"
    miniapp_emoji = "📱"
    default_headers = {
        "Host": "admin.cokuai.com",
        "Connection": "keep-alive",
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36 "
            "MicroMessenger/7.0.20.1781(0x6700143B) NetType/WIFI MiniProgramEnv/Windows "
            "WindowsWechat/WMPF WindowsWechat(0x63090a13) UnifiedPCWindowsWechat(0xf2541a1d) XWEB/19899"
        ),
        "xweb_xhr": "1",
        "Content-Type": "application/json",
        "X-Tenant-Id": "cokuai",
        "Accept": "*/*",
        "Sec-Fetch-Site": "cross-site",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Dest": "empty",
        "Referer": "https://servicewechat.com/",
        "Accept-Encoding": "gzip, deflate, br",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    # 默认 API 端点（可配置）
    default_api_url: str = ""

    def __init__(self, db_path: str, config: dict[str, Any] | None = None):
        super().__init__(db_path, config)
        self.api_url = self.config.get("api_url", self.default_api_url)
        self.headers = {**self.default_headers}
        # 合并配置中的自定义请求头
        custom_headers = self.config.get("headers", {})
        self.headers.update(custom_headers)
        # 从 auth_config 注入认证信息
        auth_config = self.config.get("auth_config", {})
        if auth_config.get("token"):
            self.headers["X-Tenant-Token"] = auth_config["token"]
        if auth_config.get("tenant_id"):
            self.headers["X-Tenant-Id"] = auth_config["tenant_id"]

        # 反爬: 持久化 Session + 智能延迟
        self._anti_sess = AntiCrawlSession(wechat_app_id="wx0000000000000000", name="cokuai")
        self._anti_sess.set_host("admin.cokuai.com")
        self._anti_sess.set_extra_headers(self.headers)
        self._delay_sched = DelayScheduler()

        # 单独跑时设置默认预算（若调用方已设置则不覆盖）
        if RequestBudget.total() == 0:
            RequestBudget.configure(total_budget=COKUAI_DEFAULT_BUDGET)

    # ---- 增量爬取支持 ----

    def _get_max_published_date(self) -> str | None:
        """获取 DB 中酷快已爬取的最大发布时间，用于增量模式"""
        try:
            conn = self._get_conn()
            row = conn.execute(
                "SELECT MAX(p.date) FROM prices p JOIN products pr ON p.sku_code = pr.sku_code WHERE pr.data_source='酷快'"
            ).fetchone()
            conn.close()
            if row and row[0]:
                return str(row[0])
            return None
        except Exception:
            logger.exception("Unexpected error in cokuai_crawler")

            return None

    def fetch_prices(self, **kwargs):
        """从酷快 API 拉取价格数据"""
        api_url = kwargs.get("api_url", self.api_url)
        if not api_url:
            self._write_log("未配置 API URL，无法启动爬取", "ERROR")
            return

        if RequestBudget.total() > 0:
            self._write_log(f"任务总预算: {RequestBudget.total()} 次请求")

        page = kwargs.get("page", 1)
        page_size = kwargs.get("page_size", 50)
        max_pages = kwargs.get("max_pages", COKUAI_MAX_PAGES)  # 默认 3 页（防风控）
        category = kwargs.get("category")  # 可选：按分类过滤
        incremental = kwargs.get("incremental", True)

        since_date: str | None = None
        if incremental:
            since_date = self._get_max_published_date()
            if since_date:
                self._write_log(f"增量模式: 只爬取 > {since_date} 的数据")
            else:
                self._write_log("增量模式: DB 无历史数据，全量爬取")

        while page <= max_pages and not self.stop_flag:
            # === 任务级预算检查 ===
            if RequestBudget.total() > 0 and RequestBudget.remaining() <= 0:
                self._write_log(
                    f"请求预算已耗尽 ({RequestBudget.used()}/{RequestBudget.total()})，停止翻页",
                    "WARN",
                )
                break
            params = {"page": page, "page_size": page_size}
            if category:
                params["category"] = category

            self._write_log(f"请求: {api_url} page={page} page_size={page_size}")

            # 翻页前延迟（第1页不停，从第2页开始）
            if page > 1:
                self._delay_sched.wait_page(page)

            try:
                resp = self._anti_sess.get(api_url, params=params, timeout=30)
                if resp is None:
                    self._write_log(f"第 {page} 页请求失败（重试耗尽），停止翻页", "ERROR")
                    break
                if resp.status_code != 200:
                    self._write_log(f"第 {page} 页 HTTP {resp.status_code}，停止翻页", "ERROR")
                    break
                data = resp.json()
            except Exception as e:
                self._write_log(f"HTTP 请求失败: {e}", "ERROR")
                break

            # 解析响应（适配酷快 API 返回格式）
            items = self._parse_response(data, resp)
            if not items:
                self._write_log(f"第 {page} 页无数据，停止翻页")
                break

            self._write_log(f"第 {page} 页获取 {len(items)} 条数据")
            has_new_data = False
            for item in items:
                if self.stop_flag:
                    break
                for row in self._normalize_item(item, resp.url if hasattr(resp, "url") else api_url):
                    if since_date and row.get("published_date") and row["published_date"] <= since_date:
                        continue
                    has_new_data = True
                    yield row

            if incremental and since_date and not has_new_data:
                self._write_log(f"第 {page} 页无新数据 (<= {since_date})，停止翻页")
                break

            page += 1

    def _parse_response(self, data: Any, _resp) -> list[dict]:
        """解析 API 响应为价格条目列表。子类可覆盖此方法适配不同 API 格式。"""
        # 兼容常见 API 格式: {code:0, data:{list:[...]}} 或 {data:[...]} 或 [...]
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            if "data" in data:
                inner = data["data"]
                if isinstance(inner, list):
                    return inner
                if isinstance(inner, dict) and "list" in inner:
                    return inner["list"]
                if isinstance(inner, dict) and "items" in inner:
                    return inner["items"]
                if isinstance(inner, dict) and "records" in inner:
                    return inner["records"]
            if "list" in data:
                return data["list"]
            if "items" in data:
                return data["items"]
        return []

    def _normalize_item(self, raw: dict, source_url: str) -> list[dict[str, Any]]:
        """将酷快 API 条目拆分为多行 — 每种价位一行 (均价/最低价/最高价)

        酷快 API 字段: id, country, factoryNumber, category, releaseTime,
                       average, highest, lowest, ratio, yesterday, quantity,
                       status, comment, identifier, fullSpec
        """
        release_time = raw.get("releaseTime", "")  # "06-19"
        published = self._normalize_release_time(release_time)

        product_name = raw.get("fullSpec") or raw.get("identifier") or raw.get("category", "")
        part = raw.get("factoryNumber", "")

        if part and product_name.startswith(part):
            product_name = product_name[len(part) :].strip()

        base = {
            "source_miniapp": self.miniapp_id,
            "product_name": product_name,
            "product_category": raw.get("category", ""),
            "origin": raw.get("country", ""),
            "part": part,
            "price_unit": raw.get("unit", "元/公斤"),
            "quantity": str(raw.get("quantity") or raw.get("qty", "")),
            "quantity_unit": raw.get("quantity_unit") or raw.get("unit", ""),
            "published_date": published,
            "article_url": source_url,
            "article_title": raw.get("identifier") or raw.get("fullSpec", ""),
            "raw_data": raw,
            # 酷快不含阿巴圭特有字段，补空字符串
            "feeding_mode": "",
            "spec": "",
            "warehouse": "",
            "brand": "",
            "remark": raw.get("comment", ""),
        }

        rows: list[dict[str, Any]] = []
        avg = self._safe_float(raw.get("average"))
        lo = self._safe_float(raw.get("lowest"))
        hi = self._safe_float(raw.get("highest"))
        self._safe_float(raw.get("yesterday"))
        raw.get("ratio")  # 涨跌幅

        price_type_base = raw.get("status") == "1" and "现货" or "报价"

        # 均价行
        if avg is not None:
            row = {**base, "price": avg, "price_type": price_type_base}
            rows.append(row)

        # 最低价行
        if lo is not None and lo != avg:
            rows.append({**base, "price": lo, "price_type": "最低价"})

        # 最高价行
        if hi is not None and hi != avg:
            rows.append({**base, "price": hi, "price_type": "最高价"})

        # 无任何价格 → 仍保留一条
        if not rows:
            rows.append({**base, "price": None, "price_type": "未知"})

        return rows

    @staticmethod
    def _normalize_release_time(release_time: str) -> str:
        """酷快 releaseTime 格式 'MM-DD' → 'YYYY-MM-DD'"""
        if not release_time or "-" not in release_time:
            return release_time
        from datetime import datetime

        try:
            month, day = release_time.split("-")
            year = datetime.now().year
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        except ValueError:
            return release_time

    @staticmethod
    def _safe_float(val: Any) -> float | None:
        if val is None:
            return None
        try:
            return float(val)
        except (ValueError, TypeError):
            return None
