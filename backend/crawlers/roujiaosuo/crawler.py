"""
肉交所爬虫核心模块
从原爬虫项目迁移，适配主项目接口
支持回调推送实时日志
"""

import logging
import os
import random
import re
import sqlite3
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from backend.crawlers.anti_crawl import RequestBudget

logger = logging.getLogger(__name__)

# 肉交所单次任务默认请求预算（与牛小号/酷快对齐：单任务 ≤ 150）
# 9 分类 × 50 页默认 = 450 页，单任务 150 次上限约对应 16 页/分类
ROU_JS_DEFAULT_BUDGET = 150


class RoujiaosuoCrawler:
    """肉交所爬虫（适配主项目接口版）"""

    BASE_URL = "https://www.roujiaosuo.com/sell/"

    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    ]

    CATEGORIES = {
        1: "猪产品",
        4: "牛产品",
        5: "羊产品",
        6: "鸡产品",
        7: "鸭产品",
        8: "水产品",
        1805: "其它肉类",
        2707: "加工调理",
        2747: "机械设备",
    }

    UNIT_CONVERSION = {
        "吨": 1.0,
        "公斤": 0.001,
        "kg": 0.001,
        "KG": 0.001,
        "千克": 0.001,
        "斤": 0.0005,
        "克": 0.000001,
        "g": 0.000001,
    }

    def __init__(
        self,
        db_path: str,
        use_proxy: bool = False,
        proxy_address: str = "",
        max_pages: int = 50,
        concurrent: bool = False,
        workers: int = 5,
        timeout: int = 30,
        log_callback: Callable[[str], None] | None = None,
    ):
        self.db_path = db_path
        self.use_proxy = use_proxy
        self.proxy_address = proxy_address
        self.max_pages = max_pages
        self.concurrent = concurrent
        self.workers = max(1, min(workers, 20))
        self.timeout = max(5, min(timeout, 120))
        self.log_callback = log_callback
        self.stop_flag = False
        self.lock = threading.Lock()
        self.request_count = 0
        self.last_url = self.BASE_URL
        self.session = self._create_session()
        os.makedirs(os.path.dirname(db_path), exist_ok=True)

        # 任务级请求预算 — 若调用方（如 scheduler）已设置则不覆盖
        # 单独跑时使用本爬虫默认预算 150
        if RequestBudget.total() == 0:
            RequestBudget.configure(total_budget=ROU_JS_DEFAULT_BUDGET)

    # ─── 日志 ───────────────────────────────────────────────
    def _log(self, msg: str):
        logger.info(msg)
        if self.log_callback:
            self.log_callback(msg)

    # ─── 网络 ───────────────────────────────────────────────
    def _create_session(self) -> requests.Session:
        session = requests.Session()
        retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504], allowed_methods=["GET"])
        adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=20)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def _headers(self) -> dict:
        return {
            "User-Agent": random.choice(self.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": self.last_url,
        }

    def _proxy(self) -> dict | None:
        if self.use_proxy and self.proxy_address:
            return {"http": self.proxy_address, "https": self.proxy_address}
        return None

    def _delay(self):
        self.request_count += 1
        delay = random.uniform(2.0, 5.0)
        if self.request_count % 10 == 0:
            delay += random.uniform(5.0, 10.0)
        time.sleep(max(1.0, delay))

    # ─── 解析 ───────────────────────────────────────────────
    def _parse_price(self, text: str):
        if not text:
            return "-", "-"
        m = re.search(r"([\d,]+\.?\d*)\s*(.+)", text.strip())
        if m:
            return m.group(1).replace(",", ""), m.group(2).strip()
        return text.strip() or "-", "-"

    def _parse_quantity(self, text: str):
        if not text:
            return "-", "-"
        m = re.search(r"([\d,]+\.?\d*)\s*(.+)", text.strip())
        if m:
            return m.group(1).replace(",", ""), m.group(2).strip()
        return text.strip() or "-", "-"

    def _parse_time(self, text: str) -> str:
        today = datetime.now().strftime("%Y-%m-%d")
        if not text:
            return today
        if re.search(r"秒前|分钟前|小时前|刚刚|今天", text):
            return today
        if "昨天" in text:
            return (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        m = re.search(r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})", text)
        if m:
            return m.group(1).replace("/", "-")
        m = re.search(r"(\d{1,2}[-/]\d{1,2})", text)
        if m:
            return f"{datetime.now().year}-{m.group(1).replace('/', '-')}"
        return today

    def _extract_factory(self, name: str):
        if not name:
            return "-", ""
        idx = name.find("厂")
        if idx != -1:
            return name[:idx], name[idx + 1 :].strip() or name
        m = re.match(r"^(\d+)(.+)", name)
        if m:
            return m.group(1), m.group(2).strip()
        return "-", name

    def _price_per_ton(self, price_val: str, price_unit: str) -> float:
        try:
            p = float(str(price_val).replace(",", ""))
            if "吨" in price_unit:
                return round(p, 2)
            elif "公斤" in price_unit or "kg" in price_unit.lower():
                converted = round(p * 1000, 2)
                return round(p, 2) if converted > 500000 else converted
            elif "斤" in price_unit:
                return round(p * 2000, 2)
            return round(p, 2)
        except Exception as _exc:
            logger.exception("Suppressed error in crawler")
            return 0.0

    def _to_tons(self, qty_val: str, qty_unit: str) -> float:
        try:
            v = float(str(qty_val).replace(",", ""))
            for unit, factor in self.UNIT_CONVERSION.items():
                if unit in qty_unit:
                    return round(v * factor, 6)
            return v
        except Exception as _exc:
            logger.exception("Suppressed error in crawler")
            return 0.0

    def _parse_item(self, item, category_name: str = None) -> dict | None:
        li_items = item.find_all("li")
        if len(li_items) < 7:
            return None
        try:
            a = li_items[0].find("a")
            raw_name = a.get_text(strip=True) if a else ""
            href = a.get("href", "") if a else ""
            link = href if href.startswith("http") else f"https://www.roujiaosuo.com{href}"
            factory, clean_name = self._extract_factory(raw_name)
            price_val, price_unit = self._parse_price(li_items[3].get_text(strip=True))
            qty_val, qty_unit = self._parse_quantity(li_items[4].get_text(strip=True))
            return {
                "厂号": factory or "-",
                "产品名称": clean_name or "-",
                "产品分类": category_name or "-",
                "供货类型": li_items[1].get_text(strip=True) or "-",
                "产地": li_items[2].get_text(strip=True) or "-",
                "价格": price_val or "-",
                "价格单位": price_unit or "-",
                "价格_元_吨": self._price_per_ton(price_val, price_unit),
                "数量": qty_val or "-",
                "数量单位": qty_unit or "-",
                "数量_吨": self._to_tons(qty_val, qty_unit),
                "仓库": li_items[5].get_text(strip=True) or "-",
                "更新时间": self._parse_time(li_items[6].get_text(strip=True)),
                "链接": link,
            }
        except Exception as e:
            logger.debug(f"解析产品项失败: {e}")
            return None

    # ─── 爬取 ───────────────────────────────────────────────
    def _scrape_page(self, page: int, catid: int = None) -> list[dict]:
        # 任务级预算检查：若已耗尽直接返回空（防止后续重试继续消耗）
        if RequestBudget.total() > 0 and RequestBudget.remaining() <= 0:
            return []

        if catid:
            url = (
                f"https://www.roujiaosuo.com/sell/search.php?catid={catid}&page={page}"
                if page > 1
                else f"https://www.roujiaosuo.com/sell/search.php?catid={catid}"
            )
            cat_name = self.CATEGORIES.get(catid, "未知分类")
        else:
            url = f"https://www.roujiaosuo.com/sell/index-htm-page-{page}.html" if page > 1 else self.BASE_URL
            cat_name = None

        for attempt in range(3):
            try:
                # 单次请求占 1 个预算额度（403/429/5xx 重试不重复占）
                if not RequestBudget.try_acquire(1):
                    return []
                resp = self.session.get(url, headers=self._headers(), proxies=self._proxy(), timeout=30)
                resp.raise_for_status()
                if len(resp.text) < 500:
                    raise ValueError("响应内容过短，可能被拦截")
                resp.encoding = "utf-8"
                soup = BeautifulSoup(resp.text, "html.parser")
                items = soup.select("ul.meat-list-item")
                products = []
                for item in items:
                    p = self._parse_item(item, cat_name)
                    if p and p["产品名称"] != "-":
                        products.append(p)
                self.last_url = url
                return products
            except Exception as e:
                wait = random.uniform(3, 8) * (attempt + 1)
                self._log(f"第 {page} 页爬取失败({attempt + 1}/3): {e}，等待 {wait:.1f}s")
                time.sleep(wait)
        return []

    def run(self, catid: int = None) -> dict:
        """
        执行爬取任务，返回统计结果
        catid: 指定分类ID，None 表示全部（按所有分类分别爬取，保证产品分类字段正确）
        """
        self.stop_flag = False

        # 任务级预算提示
        if RequestBudget.total() > 0:
            self._log(f"任务总预算: {RequestBudget.total()} 次请求")

        # 当 catid=None 时，按所有分类分别爬取，确保每条数据都有正确的产品分类
        if catid is None:
            self._log(f"肉交所爬虫启动（全部分类模式）| max_pages={self.max_pages} per category")
            all_products: list[dict] = []
            total_saved = 0
            total_deduped = 0
            for cid in self.CATEGORIES:
                if self.stop_flag:
                    break
                # === 任务级预算检查 ===
                if RequestBudget.total() > 0 and RequestBudget.remaining() <= 0:
                    self._log(
                        f"[BUDGET] 请求预算已耗尽 ({RequestBudget.used()}/{RequestBudget.total()})，停止遍历分类"
                    )
                    break
                self._log(
                    f"  → 爬取分类: {self.CATEGORIES[cid]} (catid={cid}) | 预算 {RequestBudget.used()}/{RequestBudget.total()}"
                )
                result = self._run_single_category(cid, self.max_pages)
                total_saved += result.get("saved", 0)
                total_deduped += result.get("deduped", 0)
                all_products.extend(result.get("products", []))
            self._log(
                f"肉交所爬虫完成 | 全部分类合计: 获取 {len(all_products)} 条, "
                f"保存 {total_saved} 条, 去重 {total_deduped} 条 | 预算 {RequestBudget.used()}/{RequestBudget.total()}"
            )
            return {
                "total_products": len(all_products),
                "saved": total_saved,
                "deduped": total_deduped,
                "categories": len(self.CATEGORIES),
                "mode": "all_categories",
            }

        return self._run_single_category(catid, self.max_pages)

    def _run_single_category(self, catid: int, max_pages: int) -> dict:
        """按单个分类执行爬取，返回结果字典。"""
        mode_str = f"{'并发' if self.concurrent else '串行'}(workers={self.workers}, timeout={self.timeout}s)"
        cat_name = self.CATEGORIES.get(catid, "未知分类")
        self._log(f"肉交所爬虫启动 | max_pages={max_pages} catid={catid}({cat_name}) {mode_str}")
        all_products: list[dict] = []
        failures = 0
        BATCH_SIZE = 50

        if self.concurrent and self.workers > 1:
            # ── 并发模式 ──
            # 先分批提交，每批 workers 个页面并发，批次间串行保存
            pending_pages = list(range(1, max_pages + 1))
            batch_products: list[dict] = []

            while pending_pages and not self.stop_flag:
                # === 任务级预算检查（批次前） ===
                if RequestBudget.total() > 0 and RequestBudget.remaining() <= 0:
                    self._log(
                        f"[BUDGET] 请求预算已耗尽 ({RequestBudget.used()}/{RequestBudget.total()})，停止翻页"
                    )
                    break
                # 取一批页面
                chunk = pending_pages[: self.workers]
                pending_pages = pending_pages[self.workers :]

                with ThreadPoolExecutor(max_workers=self.workers) as pool:
                    futures = {pool.submit(self._scrape_page, p, catid): p for p in chunk}
                    chunk_failed = 0
                    for future in as_completed(futures):
                        if self.stop_flag:
                            break
                        page = futures[future]
                        try:
                            products = future.result(timeout=self.timeout)
                        except Exception as e:
                            self._log(f"第 {page} 页并发爬取异常: {e}")
                            products = []

                        if not products:
                            chunk_failed += 1
                        else:
                            batch_products.extend(products)
                            self._log(f"第 {page} 页获取 {len(products)} 条")

                if chunk_failed == len(chunk):
                    failures += 1
                    self._log(f"本批 {len(chunk)} 页全部失败，连续失败批数 {failures}")
                    if failures >= 3:
                        self._log("连续 3 批失败，停止爬取")
                        break
                    time.sleep(random.uniform(10, 20))
                else:
                    failures = 0

                # 批次保存
                if len(batch_products) >= BATCH_SIZE or not pending_pages and batch_products:
                    saved = self._save(batch_products)
                    self._log(f"[保存] 新增 {saved} 条记录")
                    all_products.extend(batch_products)
                    batch_products = []

                time.sleep(random.uniform(1.0, 3.0))
        else:
            # ── 串行模式（原逻辑） ──
            batch: list[dict] = []
            for page in range(1, max_pages + 1):
                if self.stop_flag:
                    self._log("爬虫已收到停止信号")
                    break

                # === 任务级预算检查（每页前） ===
                if RequestBudget.total() > 0 and RequestBudget.remaining() <= 0:
                    self._log(
                        f"[BUDGET] 请求预算已耗尽 ({RequestBudget.used()}/{RequestBudget.total()})，停止翻页"
                    )
                    break

                self._log(f"爬取第 {page}/{max_pages} 页... | 预算 {RequestBudget.used()}/{RequestBudget.total()}")
                products = self._scrape_page(page, catid)

                if not products:
                    failures += 1
                    self._log(f"第 {page} 页无数据，连续失败 {failures} 次")
                    if failures >= 3:
                        self._log("连续 3 次失败，停止爬取")
                        break
                    time.sleep(random.uniform(10, 20))
                    continue
                else:
                    failures = 0

                batch.extend(products)
                self._log(f"第 {page} 页获取 {len(products)} 条，批次累计 {len(batch)} 条")

                if page % BATCH_SIZE == 0 or page == max_pages and batch:
                    saved = self._save(batch)
                    self._log(f"[保存] 新增 {saved} 条记录")
                    all_products.extend(batch)
                    batch = []

                self._delay()

            if batch:
                saved = self._save(batch)
                self._log(f"[保存] 新增 {saved} 条记录")
                all_products.extend(batch)

        dup_removed = self._dedup_db()
        if dup_removed:
            self._log(f"[去重] 清理 {dup_removed} 条重复记录")
        stats = self.get_stats()
        self._log(f"肉交所爬虫完成 | 总记录数: {stats.get('total', 0)}")
        return {"products": all_products, "saved": len(all_products), "deduped": dup_removed}

    # ─── 去重 ────────────────────────────────────────────────
    def _dedup_db(self) -> int:
        """按全部业务列去重，保留 rowid 最小的那条，删除其余重复"""
        if not os.path.exists(self.db_path):
            return 0
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            cur = conn.cursor()
            cur.execute("""
                DELETE FROM products WHERE rowid NOT IN (
                    SELECT MIN(rowid) FROM products
                    GROUP BY 厂号, 产品名称, 产品分类, 供货类型, 产地,
                             价格, 价格单位, 价格_元_吨, 数量, 数量单位,
                             数量_吨, 仓库, 更新时间, 链接
                )
            """)
            removed = cur.rowcount
            conn.commit()
            return removed
        finally:
            conn.close()

    # ─── 数据库 ──────────────────────────────────────────────
    def _save(self, products: list[dict]) -> int:
        if not products:
            return 0
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                厂号 TEXT, 产品名称 TEXT, 产品分类 TEXT, 供货类型 TEXT, 产地 TEXT,
                价格 TEXT, 价格单位 TEXT, 价格_元_吨 REAL,
                数量 TEXT, 数量单位 TEXT, 数量_吨 REAL,
                仓库 TEXT, 更新时间 TEXT, 链接 TEXT, 爬取时间 TEXT,
                UNIQUE(厂号, 产品名称, 产品分类, 供货类型, 产地, 价格, 价格单位, 数量, 数量单位, 仓库, 更新时间)
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_pname ON products(产品名称)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cat ON products(产品分类)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_utime ON products(更新时间)")
        scraped_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inserted = 0
        for p in products:
            try:
                cur.execute(
                    """
                    INSERT OR IGNORE INTO products
                    (厂号,产品名称,产品分类,供货类型,产地,价格,价格单位,价格_元_吨,
                     数量,数量单位,数量_吨,仓库,更新时间,链接,爬取时间)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                    (
                        p.get("厂号", "-"),
                        p.get("产品名称", "-"),
                        p.get("产品分类", "-"),
                        p.get("供货类型", "-"),
                        p.get("产地", "-"),
                        p.get("价格", "-"),
                        p.get("价格单位", "-"),
                        p.get("价格_元_吨", 0),
                        p.get("数量", "-"),
                        p.get("数量单位", "-"),
                        p.get("数量_吨", 0),
                        p.get("仓库", "-"),
                        p.get("更新时间", "-"),
                        p.get("链接", "-"),
                        scraped_time,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
            except sqlite3.IntegrityError:
                pass
        conn.commit()
        conn.close()
        return inserted

    def get_stats(self) -> dict:
        """获取数据库统计信息"""
        if not os.path.exists(self.db_path):
            return {"total": 0, "today": 0, "last_update": None, "categories": {}}
        try:
            conn = sqlite3.connect(self.db_path, timeout=30)
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM products")
            total = cur.fetchone()[0]
            today = datetime.now().strftime("%Y-%m-%d")
            cur.execute("SELECT COUNT(*) FROM products WHERE 爬取时间 LIKE ?", (f"{today}%",))
            today_count = cur.fetchone()[0]
            cur.execute("SELECT MAX(爬取时间) FROM products")
            last_update = cur.fetchone()[0]
            cur.execute("SELECT 产品分类, COUNT(*) FROM products GROUP BY 产品分类 ORDER BY COUNT(*) DESC")
            categories = {row[0]: row[1] for row in cur.fetchall()}
            conn.close()
            return {"total": total, "today": today_count, "last_update": last_update, "categories": categories}
        except Exception as e:
            logger.error(f"获取肉交所统计失败: {e}")
            return {"total": 0, "today": 0, "last_update": None, "categories": {}}

    def stop(self):
        """请求停止爬虫"""
        self.stop_flag = True
        self._log("收到停止请求")
