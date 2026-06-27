"""
牧集（Mooket）数据爬虫
- 模块1：产品树爬取（SKU / 产地 / 饲养方式 / 产品名称）
- 模块2：价格数据爬取（厂号 / 日期 / 价格类型 / 现货价 / 涨跌值 / 涨跌幅 / 比较基准）
- 模块3：去重与更新（产品按 sku_code 去重；价格按 sku_code+factory_code+date 去重）
- 模块4：错误处理与重试（网络失败重试 3 次）
"""

import asyncio  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import sqlite3  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from collections.abc import Callable  # noqa: E402
from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402

# 允许直接运行：python backend/crawlers/mooket_crawler.py
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import contextlib  # noqa: E402
import threading  # noqa: E402

from backend.crawlers.mooket_login_session import mooket_login_session_manager  # noqa: E402
from backend.crawlers.stealth_utils import (  # noqa: E402
    STEALTH_INIT_SCRIPT,
    build_stealth_context_opts,
    build_stealth_launch_args,
    human_click,
    jitter,
)
from backend.utils.db_path import get_db_path  # noqa: E402

logger = logging.getLogger(__name__)

# 认证文件存储在 database/data/ 目录（与 DB 同目录，便于持久化）
_AUTH_FILE: Path = Path(get_db_path("mooket_auth.json"))

# 牧集 API 基础地址
_MOOKET_API_BASE = "https://gateway.mujidigital.com"


class MooketReloginRequired(Exception):
    """牧集站点要求重新登录"""


def _sanitize_node_options() -> None:
    """
    清除 NODE_OPTIONS 环境变量——Playwright 使用自带的 Node.js，
    不需要任何用户指定的 NODE_OPTIONS（如 --use-system-ca 等）。
    必须在每次启动 async_playwright() 之前调用。
    """
    orig = os.getenv("NODE_OPTIONS", "")
    if orig:
        logger.info(f"Playwright 启动前清除 NODE_OPTIONS（原值: {orig}）")
        os.environ.pop("NODE_OPTIONS", None)


# ── Playwright 生命周期管理器（加固：复用事件循环 + 进程级清理）─────────────


class _PlaywrightManager:
    """管理持久化的 ProactorEventLoop + Playwright 实例，避免每次操作都从零搭建。

    核心问题：
    - uvicorn 在 Windows 上设置 WindowsSelectorEventLoopPolicy
    - daemon 线程中 asyncio.run() 创建 SelectorEventLoop
    - SelectorEventLoop 不支持子进程 → Playwright NotImplementedError
    - 每次操作新建/销毁 Playwright 实例 → 进程残留 + 不稳定

    解决方案：
    - 在 daemon 线程中手动创建 ProactorEventLoop 并持久化
    - Playwright 实例在 loop 上复用，不再每次新建
    - 提供上下文管理器接口，确保 finally 清理
    """

    def __init__(self, log_fn: Callable[[str], None] | None = None):
        self._log_fn = log_fn
        self._loop: asyncio.AbstractEventLoop | None = None
        self._pw = None  # playwright 实例
        self._pw_ctx = None  # playwright 上下文（用于 __aexit__）
        self._thread_id: int | None = None  # 绑定线程，防止跨线程使用

    def _log(self, msg: str):
        logger.info(f"[PlaywrightManager] {msg}")
        if self._log_fn:
            self._log_fn(msg)

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        """确保当前线程有 ProactorEventLoop（Windows）/ 通用事件循环。"""
        if self._thread_id is not None and self._thread_id != threading.current_thread().ident:
            self._log(f"[WARN] 跨线程调用！创建者线程={self._thread_id}，当前线程={threading.current_thread().ident}")
        if self._loop is None or self._loop.is_closed():
            if sys.platform == "win32":
                self._loop = asyncio.ProactorEventLoop()
            else:
                self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._thread_id = threading.current_thread().ident
            self._log(f"创建事件循环: {type(self._loop).__name__}")
        return self._loop

    def run_coroutine(self, coro):
        """在 ProactorEventLoop 上运行协程，返回结果。"""
        loop = self._ensure_loop()
        return loop.run_until_complete(coro)

    async def start_playwright(self):
        """启动 Playwright 实例（带重试 + NODE_OPTIONS 清理）。"""
        _sanitize_node_options()
        for attempt in range(3):
            try:
                from playwright.async_api import async_playwright  # noqa: E402

                self._pw_ctx = async_playwright()
                self._pw = await self._pw_ctx.__aenter__()
                self._log(f"Playwright 启动成功（第{attempt + 1}次尝试）")
                return self._pw
            except Exception as e:
                _retryable = (
                    "Connection closed" in str(e) or "driver" in str(e).lower() or isinstance(e, NotImplementedError)
                )
                if attempt < 2 and _retryable:
                    self._log(f"Playwright 启动失败（第{attempt + 1}次）: {type(e).__name__}: {e}，3秒后重试...")
                    await asyncio.sleep(3)
                    _sanitize_node_options()
                    continue
                self._log(f"Playwright 启动失败（已重试{attempt + 1}次）: {type(e).__name__}: {e}")
                self._pw = None
                self._pw_ctx = None
                raise

    async def stop_playwright(self):
        """停止 Playwright 实例，释放 driver 子进程。"""
        if self._pw_ctx:
            with contextlib.suppress(Exception):
                await self._pw_ctx.__aexit__(None, None, None)
            self._log("Playwright 实例已关闭")
        self._pw = None
        self._pw_ctx = None

    def shutdown(self):
        """完全关闭：Playwright + 事件循环。"""
        if self._loop and not self._loop.is_closed():
            # 先关 Playwright
            if self._pw_ctx:
                with contextlib.suppress(Exception):
                    self._loop.run_until_complete(self._pw_ctx.__aexit__(None, None, None))
                self._pw = None
                self._pw_ctx = None
            # 关循环
            with contextlib.suppress(Exception):
                self._loop.run_until_complete(self._loop.shutdown_asyncgens())
            self._loop.close()
            self._log("事件循环已关闭")
        self._loop = None

    @property
    def playwright(self):
        return self._pw

    @property
    def loop(self):
        return self._loop


class MooketCrawler:
    DETAILS_URL = (
        "https://web.mooket.com/marketTrends/details"
        "?skuCode=B008400502000600"
        "&entrance=1"
        "&goodsName=%E8%8D%89%E9%A5%B2-%E7%89%9B%E5%89%8D%E5%85%AB%E4%BB%B6%E5%A5%97"
        "&source=%E8%A1%8C%E6%83%85%E8%B6%8B%E5%8A%BF%E5%88%97%E8%A1%A8"
    )
    # 网站 Tab 是"牛"/"猪"，DB 和前端统一用"牛产品"/"猪产品"
    CATEGORY_FULL_MAP: dict[str, str] = {"牛": "牛产品", "猪": "猪产品"}

    # UA 由 stealth_utils.random_ua() 每次随机选取，不再使用固定列表
    USER_AGENTS: list = []

    def __init__(
        self,
        log_callback: Callable[[str], None] | None = None,
        use_proxy: bool = False,
        proxy_address: str = "",
        phone: str = "",
        sms_code: str = "",
        request_sms: bool = False,
        product_category: str = "",
        concurrency: int = 1,
        timeout: int = 30,
    ):
        # 合并后的单一数据库：products 和 prices 都在 market_prices.db
        self.products_db_path = get_db_path("market_prices.db")
        self.prices_db_path = get_db_path("market_prices.db")
        self.stop_flag = False
        self.log_callback = log_callback
        self.use_proxy = use_proxy
        self.proxy_address = proxy_address
        self.phone = phone
        self.sms_code = sms_code
        self.request_sms = request_sms
        self.product_category = (product_category or "").strip()
        self.concurrency = max(1, min(concurrency, 10))
        self.timeout = max(5, min(timeout, 120))
        # 存储 browser/playwright/loop 引用，供 stop() 线程安全关闭
        self._browser = None
        self._playwright = None
        self._async_loop = None
        # Playwright 生命周期管理器（加固：复用 ProactorEventLoop + 进程级清理）
        self._pw_manager = _PlaywrightManager(log_fn=self._log)
        self._init_db()

    def _log(self, msg: str):
        logger.info(msg)
        if self.log_callback:
            self.log_callback(msg)

    def _init_db(self):
        products_conn = sqlite3.connect(self.products_db_path, timeout=30)
        products_conn.execute("PRAGMA journal_mode=WAL")
        products_conn.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku_code TEXT NOT NULL UNIQUE,
                data_source TEXT NOT NULL,
                product_category TEXT,
                origin TEXT NOT NULL,
                feeding_mode TEXT,
                product_name TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        # 兼容已存在数据库：补充新字段 product_category, data_source
        cols = [row[1] for row in products_conn.execute("PRAGMA table_info(products)").fetchall()]
        if "product_category" not in cols:
            products_conn.execute("ALTER TABLE products ADD COLUMN product_category TEXT")
        if "data_source" not in cols:
            products_conn.execute("ALTER TABLE products ADD COLUMN data_source TEXT DEFAULT '牧集数据'")

        products_conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_mooket_products_product_category ON products(product_category)"
        )
        products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_origin ON products(origin)")
        products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_feeding_mode ON products(feeding_mode)")
        products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_updated_at ON products(updated_at)")
        products_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_products_data_source ON products(data_source)")
        products_conn.commit()
        products_conn.close()

        prices_conn = sqlite3.connect(self.prices_db_path, timeout=30)
        prices_conn.execute("PRAGMA journal_mode=WAL")
        prices_conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku_code TEXT NOT NULL,
                factory_code TEXT,
                date TEXT NOT NULL,
                supply_type TEXT,
                price_type TEXT,
                price REAL,
                change_value REAL,
                change_ratio REAL,
                compare_date TEXT,
                currency_type TEXT DEFAULT 'CNY',
                grade TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        prices_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_prices_sku_code ON prices(sku_code)")
        prices_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_prices_date ON prices(date)")
        prices_conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_prices_supply_type ON prices(supply_type)")
        prices_conn.commit()
        prices_conn.close()

    def _dedup_products(self) -> int:
        """产品表去重：按 sku_code 分组，保留最早记录"""
        conn = sqlite3.connect(self.products_db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            cur = conn.cursor()
            cur.execute("""
                DELETE FROM products WHERE rowid NOT IN (
                    SELECT MIN(rowid) FROM products
                    GROUP BY sku_code, COALESCE(product_category,''),
                             origin, COALESCE(feeding_mode,''), product_name
                )
            """)
            removed = cur.rowcount
            conn.commit()
            return removed
        finally:
            conn.close()

    def _dedup_prices(self) -> int:
        """价格表去重：按 sku_code + factory_code + date + price_type + price 分组"""
        conn = sqlite3.connect(self.prices_db_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            cur = conn.cursor()
            cur.execute("""
                DELETE FROM prices WHERE rowid NOT IN (
                    SELECT MIN(rowid) FROM prices
                    GROUP BY sku_code, factory_code, date,
                             COALESCE(price_type,''), COALESCE(price,0)
                )
            """)
            removed = cur.rowcount
            conn.commit()
            return removed
        finally:
            conn.close()

    def _price_exists(self, conn: sqlite3.Connection, item: dict, price: float | None) -> bool:
        """基于 prices 表自身字段去重：sku_code + factory_code + date + price_type + price"""
        row = conn.execute(
            """
            SELECT 1 FROM prices
            WHERE COALESCE(sku_code, '') = ?
              AND COALESCE(factory_code, '') = ?
              AND COALESCE(date, '') = ?
              AND COALESCE(price_type, '') = ?
              AND COALESCE(price, 0) = COALESCE(?, 0)
            LIMIT 1
            """,
            (
                item.get("sku_code", ""),
                item.get("factory_code", ""),
                item.get("date", ""),
                item.get("price_type", ""),
                price,
            ),
        ).fetchone()
        return row is not None

    @staticmethod
    def _clean_text(text: str) -> str:
        return re.sub(r"\s+", "", (text or "").strip())

    @staticmethod
    def _to_float(text: str) -> float | None:
        if text is None:
            return None
        cleaned = text.replace("+", "").replace("%", "").strip()
        if cleaned == "":
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None

    @staticmethod
    def _normalize_mmdd(mmdd: str) -> str:
        # 页面日期形如 04/02，统一转 YYYY-MM-DD
        mmdd = (mmdd or "").strip()
        if not mmdd:
            return ""
        year = datetime.now().year
        try:
            dt = datetime.strptime(f"{year}/{mmdd}", "%Y/%m/%d")
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            return mmdd

    @staticmethod
    def _split_feeding_product(raw_name: str) -> tuple[str, str]:
        text = (raw_name or "").strip()
        if "-" in text:
            feeding_mode, product_name = text.split("-", 1)
            return feeding_mode.strip(), product_name.strip()
        return "", text

    @staticmethod
    def _retry_sqlite(op_name: str, db_path: str, fn, max_retries: int = 5):
        """带重试的 SQLite 写操作，应对并发锁冲突（WAL mode）"""
        last_err = None
        for attempt in range(max_retries):
            conn = sqlite3.connect(db_path, timeout=30)
            try:
                conn.execute("PRAGMA busy_timeout=15000")
                conn.execute("PRAGMA synchronous=NORMAL")
                conn.execute("BEGIN IMMEDIATE")
                result = fn(conn)
                conn.commit()
                return result
            except sqlite3.OperationalError as e:
                if "locked" in str(e).lower():
                    last_err = e
                    wait = 0.5 * (2**attempt)
                    logger.warning(
                        "%s 数据库锁定，第 %d/%d 次重试 (等待 %.1fs): %s", op_name, attempt + 1, max_retries, wait, e
                    )
                    with contextlib.suppress(Exception):
                        conn.rollback()
                    conn.close()
                    time.sleep(wait)
                else:
                    raise
            except Exception as _exc:
                logger.exception("Suppressed error in mooket_crawler")
                with contextlib.suppress(Exception):
                    conn.rollback()
                raise
            finally:
                with contextlib.suppress(Exception):
                    conn.close()
        raise sqlite3.OperationalError(f"{op_name} 失败（{max_retries} 次重试后仍被锁定）: {last_err}")

    def _save_products(self, items: list[dict]) -> int:
        if not items:
            return 0

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def _do_save(conn: sqlite3.Connection) -> int:
            cur = conn.cursor()
            inserted = 0
            for item in items:
                cur.execute(
                    """
                    INSERT INTO products
                    (sku_code, data_source, product_category, origin, feeding_mode, product_name, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(sku_code) DO UPDATE SET
                      data_source=excluded.data_source,
                      product_category=excluded.product_category,
                      origin=excluded.origin,
                      feeding_mode=excluded.feeding_mode,
                      product_name=excluded.product_name,
                      updated_at=excluded.updated_at
                    """,
                    (
                        item.get("sku_code", ""),
                        item.get("data_source", "牧集数据"),
                        item.get("product_category", ""),
                        item.get("origin", ""),
                        item.get("feeding_mode", ""),
                        item.get("product_name", ""),
                        now,
                        now,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
            return inserted

        return self._retry_sqlite("save_products(products)", self.products_db_path, _do_save)

    def _save_prices(self, items: list[dict]) -> int:
        if not items:
            return 0

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        crawler_ref = self  # 闭包引用

        def _do_save(conn: sqlite3.Connection) -> int:
            cur = conn.cursor()
            inserted = 0
            for item in items:
                price = item.get("price")
                change_value = item.get("change_value")
                if price is not None:
                    price = float(price) * 1000
                if change_value is not None:
                    change_value = float(change_value) * 1000

                if crawler_ref._price_exists(conn, item, price):
                    continue

                cur.execute(
                    """
                    INSERT INTO prices
                    (sku_code, factory_code, date, supply_type, price_type, price, change_value, change_ratio, compare_date, currency_type, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.get("sku_code", ""),
                        item.get("factory_code", ""),
                        item.get("date", ""),
                        item.get("supply_type", "现货"),
                        item.get("price_type", ""),
                        price,
                        change_value,
                        item.get("change_ratio"),
                        item.get("compare_date", ""),
                        item.get("currency_type", "CNY"),
                        now,
                    ),
                )
                if cur.rowcount > 0:
                    inserted += 1
            return inserted

        return self._retry_sqlite("save_prices(prices)", self.prices_db_path, _do_save)

    async def _retry(self, coro_factory, tries: int = 3, action_name: str = ""):
        last_error = None
        for i in range(tries):
            try:
                return await coro_factory()
            except Exception as e:
                last_error = e
                self._log(f"{action_name}失败，第{i + 1}/{tries}次重试: {e}")
                await asyncio.sleep(1.0 * (i + 1))
        raise last_error

    async def _ensure_category_tab(self, page):
        """
        点击分类 Tab（如"牛肉"/"猪肉"），确保页面只加载目标分类的数据。
        策略1：点击页面 Tab 切换分类（Tab 文字可能是"牛肉"/"猪肉"，而 product_category 是"牛"/"猪"）
        策略2：如果没有 Tab，直接点击树中的分类节点（level=0）
        self.product_category 为空时跳过（爬取全部）。
        """
        if not self.product_category:
            self._log("未指定分类，将爬取全部分类")
            return

        target = self.product_category.strip()  # "牛" 或 "猪"
        self._log(f"准备切换到分类: {target}")

        tab_clicked = False

        # ── 策略1：尝试点击分类 Tab ──────────────────────────────
        # 牧集 Tab 文字通常是 "牛肉" / "猪肉"，而 product_category 传入 "牛" / "猪"
        # 需要模糊匹配：Tab 文字包含 target 即可
        # 但要防止"牛肉"Tab 被"猪"目标匹配到（"牛肉"不包含"猪"，所以没问题）

        # 先用 JS 找出所有 Tab，选择包含 target 的那个
        try:
            tab_nodes = await page.evaluate(
                """(target) => {
                  // 查找所有 Tab 元素（ArcoDesign Tabs）
                  const selectors = [
                    '.arco-tabs-tab',
                    '.arco-tabs-nav-tab-list .arco-tabs-tab',
                    '[role="tab"]',
                  ];
                  const seen = new Set();
                  for (const sel of selectors) {
                    const tabs = Array.from(document.querySelectorAll(sel));
                    for (let i = 0; i < tabs.length; i++) {
                      const text = (tabs[i].textContent || '').trim();
                      if (text.includes(target) && !seen.has(text)) {
                        seen.add(text);
                        return [{ text, index: i, selector: sel }];
                      }
                    }
                  }
                  return [];
                }""",
                target,
            )

            if tab_nodes:
                node = tab_nodes[0]
                sel = node["selector"]
                idx = node["index"]
                tab_text = node["text"]
                try:
                    await page.locator(sel).nth(idx).click()
                    self._log(f"已点击分类 Tab [{tab_text}]（第{idx}个 {sel}）")
                    tab_clicked = True
                except Exception as e:
                    self._log(f"点击 Tab [{tab_text}] 失败: {e}")
        except Exception as e:
            self._log(f"查找分类 Tab 失败: {e}")

        # ── 策略2：点击树中的分类节点（level=0）────────────────────
        if not tab_clicked:
            try:
                self._log("未找到 Tab，尝试点击树分类节点（level=0）")
                # 用 JS 找出所有 level=0 节点，选取文本包含 target 的
                matched_nodes = await page.evaluate(
                    """(target) => {
                      const level0 = Array.from(document.querySelectorAll('.detail-left .arco-tree-node[data-level="0"]'));
                      const result = [];
                      for (let i = 0; i < level0.length; i++) {
                        const text = level0[i].querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                        if (text.includes(target)) {
                          result.push({ text, index: i });
                        }
                      }
                      return result;
                    }""",
                    target,
                )
                for m in matched_nodes:
                    try:
                        await page.locator('.detail-left .arco-tree-node[data-level="0"]').nth(m["index"]).click()
                        self._log(f"已点击树分类节点 [{m['text']}]（第{m['index']}个）")
                        tab_clicked = True
                        break
                    except Exception as _exc:
                        logger.exception("Suppressed error in mooket_crawler")
                        continue
            except Exception as e:
                self._log(f"点击树分类节点失败: {e}")

        if tab_clicked:
            await asyncio.sleep(jitter(2.0, 0.5))
            node_count = await page.locator(".detail-left .arco-tree-node").count()
            self._log(f"分类切换后树节点数量: {node_count}")

            # 诊断：打印所有节点的详细信息
            tree_structure = await page.evaluate(
                """
                () => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node');
                  const result = [];
                  nodes.forEach(n => {
                    const level = n.getAttribute('data-level') || '?';
                    const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                    const hasSwitcher = n.querySelector('.arco-tree-node-switcher') !== null;
                    const isSelected = n.classList.contains('arco-tree-node-selected');
                    result.push({ level, text: text.substring(0, 30), hasSwitcher, isSelected });
                  });
                  return result;
                }
                """
            )
            self._log(f"树结构详情: {tree_structure[:10]}")  # 只打印前10个

            # ⭐ 重要：点击分类节点后，需要展开产地节点来触发 SKU 加载
            # 牧集网站的产地列表是折叠的，需要点击分类节点或展开产地来显示子节点
            # 牛分类和猪分类都是互斥展开的（点开一个会折叠另一个）
            self._log(f"{target}分类：展开产地节点...")
            await self._expand_category_origin_nodes(page, target)
        else:
            self._log(f"未找到分类 '{target}'，将基于 DOM 过滤（可能不准确）")

    async def _crawl_all_origins_products(self, page, current_category: str) -> list[dict]:
        """
        切换所有产地节点，获取每个产地的产品数据。
        适用于牛肉等使用产地切换的产品列表。
        页面结构：点击产地节点会切换显示该产地的产品。

        返回: 产品列表
        """
        all_products: list[dict] = []

        try:
            self._log("开始切换产地获取产品...")

            # 诊断：先打印完整树结构
            tree_structure = await page.evaluate(
                """
                () => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node');
                  const result = [];
                  nodes.forEach(n => {
                    const level = n.getAttribute('data-level') || '?';
                    const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                    result.push({ level, text: text.substring(0, 30) });
                  });
                  return result;
                }
                """
            )
            self._log(f"当前树结构: {tree_structure}")

            # 等待产地节点加载（增加轮询等待，因为展开可能需要时间）
            origins = []
            for wait_round in range(10):  # 最多等待5秒
                await asyncio.sleep(0.5)
                origins = await page.evaluate(
                    """
                    () => {
                      const nodes = document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]');
                      return Array.from(nodes).map(n =>
                        n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || ''
                      );
                    }
                    """
                )
                if origins:
                    self._log(f"产地节点已加载（第{wait_round + 1}次检查）")
                    break

            if not origins:
                # 尝试再次展开产地节点
                self._log("未找到产地节点，尝试再次展开...")
                await self._expand_category_origin_nodes(page, current_category)
                # 再等待一次
                for wait_round in range(10):
                    await asyncio.sleep(0.5)
                    origins = await page.evaluate(
                        """
                        () => {
                          const nodes = document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]');
                          return Array.from(nodes).map(n =>
                            n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || ''
                          );
                        }
                        """
                    )
                    if origins:
                        self._log(f"产地节点已加载（第{wait_round + 1}次检查）")
                        break

            if not origins:
                self._log("未找到产地节点，跳过产品爬取")
                return []

            self._log(f"找到 {len(origins)} 个产地: {origins}")

            async def extract_current_products() -> list[dict]:
                """提取当前显示的产品"""
                nodes = await page.evaluate(
                    """
                    () => {
                      const level2Nodes = document.querySelectorAll('.detail-left .arco-tree-node[data-level="2"]');
                      return Array.from(level2Nodes).map(node => {
                        const text = node.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                        const sku = node.getAttribute('packagecode') || '';
                        return { text, sku };
                      });
                    }
                    """
                )
                return nodes

            async def expand_and_extract(origin_index: int, origin_name: str) -> list[dict]:
                """点击产地节点展开，然后提取产品"""
                try:
                    # 先检查该产地节点是否已经展开（arco-tree-node-expanded）
                    is_expanded = await page.evaluate(
                        """(idx) => {
                          const nodes = document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]');
                          const node = nodes[idx];
                          if (!node) return false;
                          return node.classList.contains('arco-tree-node-expanded') ||
                                 node.classList.contains('arco-tree-node-selected');
                        }""",
                        origin_index,
                    )

                    if is_expanded:
                        # 已展开：直接读取，不点击（点击会折叠）
                        self._log(f"  产地 [{origin_name}] 已展开，直接读取")
                        nodes = await extract_current_products()
                        if nodes:
                            return nodes
                        # 万一当前 SKU 还未渲染，等一下
                        for _ in range(6):
                            await asyncio.sleep(0.5)
                            nodes = await extract_current_products()
                            if nodes:
                                return nodes
                        return nodes

                    # 未展开：点击来展开 SKU 列表
                    await page.locator('.detail-left .arco-tree-node[data-level="1"]').nth(origin_index).click()
                    self._log(f"  已点击产地 [{origin_name}]")

                    # 等待 SKU 节点展开
                    for _ in range(10):  # 最多5秒
                        await asyncio.sleep(0.5)
                        nodes = await extract_current_products()
                        if nodes:
                            return nodes

                    # 如果没找到 level=2，可能结构不同，尝试其他方式
                    return await extract_current_products()
                except Exception as e:
                    self._log(f"  展开产地 [{origin_name}] 失败: {e}")
                    return []

            # ⭐ 重要：产地节点是虚拟列表，直接按初始 index 点击会错位。
            # 先记录产地名称快照，再按名称重新定位节点，确保像“巴西”这种首个产地不会因为 DOM 复用而漏抓。
            origin_names = list(origins)
            for i, origin_name in enumerate(origin_names):
                if self.stop_flag:
                    self._log("收到停止信号，提前结束产品爬取")
                    break

                try:
                    current_origin_index = await page.evaluate(
                        """(targetName) => {
                          const nodes = Array.from(document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]'));
                          return nodes.findIndex(n => {
                            const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                            return text === targetName;
                          });
                        }""",
                        origin_name,
                    )
                except Exception as e:
                    self._log(f"  查找产地 [{origin_name}] 当前索引失败: {e}")
                    current_origin_index = -1

                if current_origin_index < 0:
                    self._log(f"  未找到产地 [{origin_name}]，跳过")
                    continue

                nodes = await expand_and_extract(current_origin_index, origin_name)
                self._log(f"  [{i + 1}/{len(origin_names)}] {origin_name}: {len(nodes)} 个产品")

                for node in nodes:
                    if self.stop_flag:
                        break
                    if node["sku"]:
                        feeding_mode, product_name = self._split_feeding_product(node["text"])
                        all_products.append(
                            {
                                "sku_code": node["sku"],
                                "data_source": "牧集数据",
                                "product_category": self.CATEGORY_FULL_MAP.get(current_category, current_category)
                                or "",
                                "origin": origin_name,
                                "feeding_mode": feeding_mode,
                                "product_name": product_name,
                            }
                        )

            # 去重
            unique = {}
            for item in all_products:
                unique[item["sku_code"]] = item

            self._log(f"产地切换完成：共 {len(unique)} 个产品")

            return list(unique.values())

        except Exception as e:
            self._log(f"获取产地产品失败: {e}")
            return []

    async def _expand_category_origin_nodes(self, page, target_category: str):
        """
        展开指定分类的产地节点。

        牧集网站的结构：
        - 牛和猪是顶级分类节点（level=0），互斥展开（点开一个会折叠另一个）
        - 产地是二级节点（level=1），默认折叠，点击产地节点展开
        - SKU 是三级节点（level=2）

        策略：
        1. 等待树结构稳定
        2. 检查是否已有产地节点
        3. 如果没有，尝试点击分类节点的展开箭头或产地节点
        4. 产地之间互斥，点击一个会自动折叠其他
        """
        try:
            # 等待树结构稳定
            await asyncio.sleep(1.0)

            # 诊断：打印当前完整树结构
            tree_structure = await page.evaluate(
                """
                () => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node');
                  const result = [];
                  nodes.forEach(n => {
                    const level = n.getAttribute('data-level') || '?';
                    const text = n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                    const hasSwitcher = !!n.querySelector('.arco-tree-node-switcher');
                    result.push({ level, text: text.substring(0, 20), hasSwitcher });
                  });
                  return result;
                }
                """
            )
            self._log(f"展开前树结构: {tree_structure}")

            # 先检查是否已经有产地节点（level=1）
            origins = await page.evaluate(
                """
                () => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]');
                  return Array.from(nodes).map(n =>
                    n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || ''
                  );
                }
                """
            )

            if origins:
                self._log(f"已找到 {len(origins)} 个产地节点: {origins}")
                return

            # 没有产地节点，尝试展开
            self._log("未找到产地节点，尝试展开...")

            try:
                # 获取所有 level=1 节点的数量（即使不可见）
                level1_count = await page.evaluate(
                    """
                    () => document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]').length
                    """
                )
                self._log(f"DOM 中有 {level1_count} 个 level=1 节点")

                if level1_count > 0:
                    # 点击第一个产地节点来展开
                    await page.locator('.detail-left .arco-tree-node[data-level="1"]').first.click()
                    self._log("已点击第一个 level=1 节点")
                    await asyncio.sleep(1.0)
                    return

                # 尝试点击 level=0 的展开箭头
                self._log("没有 level=1 节点，尝试点击 level=0 的展开箭头")
                switcher = page.locator('.detail-left .arco-tree-node[data-level="0"] .arco-tree-node-switcher').first
                if await switcher.count() > 0:
                    await switcher.click()
                    self._log("已点击 level=0 的展开箭头")
                    await asyncio.sleep(1.0)

                    # 再次检查 level=1
                    level1_count = await page.evaluate(
                        """() => document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]').length"""
                    )
                    self._log(f"展开后有 {level1_count} 个 level=1 节点")

            except Exception as e:
                self._log(f"展开产地节点失败: {e}")

        except Exception as e:
            self._log(f"展开产地节点失败: {e}")

    async def _extract_tree_products(self, page) -> list[dict]:
        # 读取树节点，按 data-level 顺序恢复"产地 -> SKU叶子节点"关系

        # ⭐ 等待树组件渲染
        try:
            await page.wait_for_selector(".detail-left .arco-tree-node", timeout=10000)
        except Exception as _exc:
            logger.exception("Suppressed error in mooket_crawler")
            self._log("警告: 等待树节点超时")

        nodes = await page.evaluate(
            """
            () => {
              const list = Array.from(document.querySelectorAll('.detail-left .arco-tree .arco-tree-node'));
              return list.map((node) => {
                const level = Number(node.getAttribute('data-level') || '-1');
                const sku = node.getAttribute('packagecode') || '';
                const textEl = node.querySelector('.arco-tree-node-title-text div');
                const text = textEl ? textEl.textContent || '' : '';
                return { level, sku, text: text.replace(/\\s+/g, '').trim() };
              });
            }
            """
        )

        self._log(f"提取到 {len(nodes)} 个节点")

        products: list[dict] = []
        current_category = ""
        current_origin = ""

        for node in nodes:
            level = node.get("level", -1)
            text = self._clean_text(node.get("text", ""))
            sku = (node.get("sku") or "").strip()

            if level == 0:
                current_category = text
            elif level == 1:
                current_origin = text
            elif level == 2 and sku:
                # 按 product_category 过滤（空值表示全部）
                if self.product_category and current_category != self.product_category:
                    continue
                feeding_mode, product_name = self._split_feeding_product(text)
                products.append(
                    {
                        "sku_code": sku,
                        "data_source": "牧集数据",
                        "product_category": self.CATEGORY_FULL_MAP.get(current_category, current_category) or "",
                        "origin": current_origin or "",
                        "feeding_mode": feeding_mode,
                        "product_name": product_name,
                    }
                )

        # 去重（防止虚拟列表重复）
        unique = {}
        for item in products:
            unique[item["sku_code"]] = item

        return list(unique.values())

    async def _extract_current_table_prices(self, page, sku_code: str) -> list[dict]:
        rows = await page.evaluate(
            """
            () => {
              const trs = Array.from(document.querySelectorAll('.market-table tbody tr'));
              return trs.map((tr) => {
                const tds = Array.from(tr.querySelectorAll('td'));
                if (tds.length < 5) return null;

                const getBold = (idx) => {
                  const el = tds[idx]?.querySelector('.bold');
                  return (el?.textContent || '').trim();
                };

                const factoryCode = getBold(0);
                const dateText = getBold(1);
                const priceType = getBold(2);
                const spotPrice = getBold(3);

                const wrap = tds[4].querySelector('.increase-price-wrap');
                const spans = wrap ? Array.from(wrap.querySelectorAll('span')) : [];
                const changeValue = spans.length > 0 ? (spans[0].textContent || '').trim() : '';
                const ratioEl = wrap ? wrap.querySelector('.adRatio') : null;
                const changeRatio = ratioEl ? (ratioEl.textContent || '').trim() : '';

                let compareDate = '';
                for (const s of spans) {
                  const txt = (s.textContent || '').trim();
                  if (txt.startsWith('较')) {
                    compareDate = txt.replace('较', '').trim();
                  }
                }

                return {
                  factory_code: factoryCode,
                  date_text: dateText,
                  price_type: priceType,
                  spot_price_text: spotPrice,
                  change_value_text: changeValue,
                  change_ratio_text: changeRatio,
                  compare_date_text: compareDate,
                };
              }).filter(Boolean);
            }
            """
        )

        prices: list[dict] = []
        for row in rows:
            prices.append(
                {
                    "sku_code": sku_code,
                    "factory_code": row.get("factory_code", "").strip(),
                    "date": self._normalize_mmdd(row.get("date_text", "")),
                    "supply_type": "现货",
                    "price_type": row.get("price_type", "").strip(),
                    "price": self._to_float(row.get("spot_price_text", "")),
                    "change_value": self._to_float(row.get("change_value_text", "")),
                    "change_ratio": self._to_float(row.get("change_ratio_text", "")),
                    "compare_date": self._normalize_mmdd(row.get("compare_date_text", "")),
                    "currency_type": "CNY",
                }
            )

        return prices

    async def _crawl_prices_by_products(self, page, products: list[dict]) -> list[dict]:
        """
        按产地分组爬取价格。

        页面行为：点击产地节点后，树只显示该产地的产品。
        因此必须按产地分组，每次切换产地后再爬取该产地的 SKU。
        """
        all_prices: list[dict] = []

        # ── Step 1: 按产地分组 ────────────────────────────────────────
        by_origin: dict[str, list[dict]] = {}
        for product in products:
            origin = product.get("origin") or ""
            by_origin.setdefault(origin, []).append(product)

        origins = list(by_origin.keys())
        self._log(f"价格爬取：{len(origins)} 个产地，产品分布: {[(k, len(v)) for k, v in by_origin.items()]}")

        # ── Step 2: 获取所有产地节点（按顺序） ─────────────────────────
        origin_nodes = await page.evaluate(
            """
            () => {
              const nodes = document.querySelectorAll('.detail-left .arco-tree-node[data-level="1"]');
              return Array.from(nodes).map(n =>
                n.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || ''
              );
            }
            """
        )

        # ── Step 3: 按 origin_nodes 顺序逐个处理产地 ──────────────────────
        # 产品爬取完成后，所有产地已展开，虚拟列表位于末尾。
        # 价格爬取需从 index=0 逐个点击产地，每次等待其 SKU 列表渲染完成。
        self._log(f"产地顺序: {origin_nodes}")

        # 先滚动虚拟列表到顶部，确保从头开始
        await page.evaluate("""() => {
          const tree = document.querySelector('.detail-left .arco-tree');
          if (tree) tree.scrollTop = 0;
        }""")
        await asyncio.sleep(1.0)

        processed_skus: set = set()  # 防止跨产地重复处理同一 SKU
        total_idx = 0
        for origin_idx, origin_name in enumerate(origin_nodes):
            if self.stop_flag:
                self._log("收到停止信号，提前结束价格抓取")
                break

            origin_products = by_origin.get(origin_name, [])
            if not origin_products:
                continue

            # 切换产地：先滚动到节点，再点击
            self._log(f"切换产地 [{origin_idx}]: {origin_name}...")
            try:
                await page.evaluate(
                    "(idx) => { const n = document.querySelectorAll('.detail-left .arco-tree-node[data-level=\"1\"]')[idx]; if(n) n.scrollIntoView({block:'center'}); }",
                    origin_idx,
                )
                await asyncio.sleep(0.5)
                await page.locator('.detail-left .arco-tree-node[data-level="1"]').nth(origin_idx).click()

                for _ in range(20):
                    await asyncio.sleep(0.5)
                    selected = await page.evaluate(
                        """() => {
                          const el = document.querySelector('.detail-left .arco-tree-node-selected');
                          return el?.querySelector('.arco-tree-node-title-text div')?.textContent?.trim() || '';
                        }"""
                    )
                    if selected == origin_name:
                        break
                await asyncio.sleep(jitter(0.5, 0.2))
            except Exception as e:
                self._log(f"  切换产地 '{origin_name}' 失败: {e}")
                continue

            # 验证可见 SKU
            visible_skus = await page.evaluate(
                """() => {
                  const nodes = document.querySelectorAll('.detail-left .arco-tree-node[data-level="2"]');
                  return Array.from(nodes).map(n => n.getAttribute('packagecode') || '');
                }"""
            )
            self._log(f"  {origin_name} 可见 {len(visible_skus)} 个 SKU")

            # 抓取每个产品的价格（带去重）
            for product in origin_products:
                if self.stop_flag:
                    self._log("收到停止信号，提前结束SKU价格抓取")
                    break
                sku_code = product["sku_code"]
                if sku_code in processed_skus:
                    continue  # 已在其他产地处理过
                if sku_code not in visible_skus:
                    self._log(f"  SKU={sku_code} 不在当前视图 [{origin_name}]，跳过")
                    continue

                total_idx += 1
                processed_skus.add(sku_code)

                async def _click_and_parse(sku):
                    selector = f".detail-left .arco-tree-node[packagecode='{sku}'] .arco-tree-node-title"
                    await human_click(page, selector, timeout=5000)
                    await asyncio.sleep(jitter(0.8, 0.3))
                    return await self._extract_current_table_prices(page, sku)

                try:
                    prices = await self._retry(
                        lambda sku=sku_code: _click_and_parse(sku),
                        tries=3,
                        action_name=f"SKU[{sku_code}]点击解析",
                    )
                    all_prices.extend(prices)
                    self._log(f"[{total_idx}/{len(products)}] SKU={sku_code} 抓取价格 {len(prices)} 条")
                except Exception as e:
                    self._log(f"SKU={sku_code} 抓取失败，已跳过: {e}")

        return all_prices

    # ── 认证持久化 ─────────────────────────────────────────────────────────────

    def _save_auth(self, auth_data: dict):
        """保存登录认证数据（localStorage + cookies）到本地 JSON 文件"""
        try:
            _AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
            _AUTH_FILE.write_text(json.dumps(auth_data, ensure_ascii=False, indent=2), encoding="utf-8")
            self._log(f"认证数据已保存: {_AUTH_FILE}")
        except Exception as e:
            self._log(f"保存认证数据失败: {e}")

    def _load_auth(self) -> dict | None:
        """加载本地认证数据，不存在则返回 None"""
        if not _AUTH_FILE.exists():
            return None
        try:
            return json.loads(_AUTH_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            self._log(f"读取认证数据失败: {e}")
            return None

    async def _inject_auth(self, page, context) -> bool:
        """
        将保存的 localStorage + cookies 注入到当前页面/上下文。
        注入成功返回 True，无认证数据返回 False。
        """
        auth = self._load_auth()
        if not auth:
            return False
        try:
            # 注入 cookies
            cookies = auth.get("cookies") or []
            if cookies:
                await context.add_cookies(cookies)

            # ⭐ 注入 cookies（需要在对应域名的页面上注入）
            # 先导航到主站以便注入 cookies 和 localStorage
            main_domain = "https://web.mooket.com"
            await page.goto(main_domain, wait_until="domcontentloaded", timeout=10000)
            await page.wait_for_timeout(500)

            if cookies:
                try:
                    # 格式化 cookies 以符合 Playwright 格式
                    formatted_cookies = []
                    for c in cookies:
                        formatted_cookies.append(
                            {
                                "name": c.get("name", ""),
                                "value": c.get("value", ""),
                                "domain": c.get("domain", ".mooket.com"),
                                "path": c.get("path", "/"),
                            }
                        )
                    # 添加 cookies 到上下文
                    await page.context.add_cookies(formatted_cookies)
                    self._log(f"已注入 {len(formatted_cookies)} 个 cookies")
                except Exception as e:
                    self._log(f"注入 cookies 失败: {e}")

            # 注入 localStorage
            local_storage = auth.get("localStorage") or {}
            inject_data = dict(local_storage)
            if local_storage:
                # ⭐ 修复：注入到主站域名 web.mooket.com（不是 mjzdh5.mujidigital.com）
                # localStorage 是域名隔离的，注入到错误域名会导致认证失效

                # ⭐ 关键修复（2026-04-05）：
                # Mooket APP 扫码登录将 token 存为 MUJI_access_token
                # 但网站的 axios 拦截器读取 localStorage.getItem("access_token")
                # 因此注入时同时设置两个 key
                if "MUJI_access_token" in inject_data:
                    token_val = inject_data["MUJI_access_token"]
                    inject_data["access_token"] = token_val
                    self._log(f"注入 access_token: {str(token_val)[:30]}...")

                await page.evaluate(
                    """(items) => {
                        for (const [key, value] of Object.entries(items)) {
                            try { localStorage.setItem(key, value); } catch(e) {}
                        }
                    }""",
                    inject_data,
                )
                self._log(f"已在 {main_domain} 注入 localStorage: {list(inject_data.keys())}")

            # 注入 sessionStorage
            session_storage = auth.get("sessionStorage") or {}
            if session_storage:
                await page.evaluate(
                    """(items) => {
                        for (const [key, value] of Object.entries(items)) {
                            try { sessionStorage.setItem(key, value); } catch(e) {}
                        }
                    }""",
                    session_storage,
                )

            self._log(
                f"已注入认证数据: cookies={len(cookies)}, "
                f"localStorage={len(inject_data)}, "
                f"sessionStorage={len(session_storage)}"
            )
            return True
        except Exception as e:
            self._log(f"注入认证数据失败: {e}")
            return False

    async def _capture_auth_after_login(self, page, context) -> dict:
        """登录成功后提取并保存认证数据"""
        try:
            local_storage = await page.evaluate(
                """() => {
                    const data = {};
                    for (let i = 0; i < localStorage.length; i++) {
                        const key = localStorage.key(i);
                        data[key] = localStorage.getItem(key);
                    }
                    return data;
                }"""
            )
            session_storage = await page.evaluate(
                """() => {
                    const data = {};
                    for (let i = 0; i < sessionStorage.length; i++) {
                        const key = sessionStorage.key(i);
                        data[key] = sessionStorage.getItem(key);
                    }
                    return data;
                }"""
            )

            storage_state = await context.storage_state()
            for origin_item in storage_state.get("origins", []):
                origin = origin_item.get("origin", "")
                if origin.startswith("https://web.mooket.com"):
                    for item in origin_item.get("localStorage", []):
                        key = item.get("name")
                        if key is not None:
                            local_storage[key] = item.get("value")

            http_cookies = storage_state.get("cookies", [])
            auth_data = {
                "cookies": http_cookies,
                "localStorage": local_storage,
                "sessionStorage": session_storage,
                "captured_at": datetime.now().isoformat(),
            }
            self._save_auth(auth_data)
            return auth_data
        except Exception as e:
            self._log(f"提取认证数据失败: {e}")
            return {}

    async def _is_login_page(self, page) -> bool:
        # URL 检查优先：认证过期时网站会重定向到登录页
        url = page.url.lower()
        if "/login" in url or "/account" in url or "/signin" in url:
            return True

        login_hints = [
            ".login",
            ".login-form",
            'input[type="tel"]',
            'input[placeholder*="手机号"]',
            'input[placeholder*="验证码"]',
            'button:has-text("登录")',
            'button:has-text("获取验证码")',
        ]
        for sel in login_hints:
            try:
                if await page.locator(sel).count() > 0:
                    return True
            except Exception as _exc:
                logger.exception("Suppressed error in mooket_crawler")
                continue
        return False

    async def _has_market_content(self, page) -> bool:
        # ⭐ 修复：必须检查树节点，因为表格可能比树先渲染
        # 支持两种场景：
        # 1. 牛肉等已展开的分类：有 SKU 节点（level=2）
        # 2. 猪肉等折叠的分类：至少有产地节点（level=1）
        selectors = [
            '.detail-left .arco-tree-node[data-level="2"]',  # SKU 节点
            ".detail-left .arco-tree-node[packagecode]",  # 带 packagecode 的节点
            # 猪肉场景：产地节点存在即可，SKU 会在展开后出现
            '.detail-left .arco-tree-node[data-level="1"]',
        ]
        for sel in selectors:
            try:
                if await page.locator(sel).count() > 0:
                    return True
            except Exception as _exc:
                logger.exception("Suppressed error in mooket_crawler")
                continue
        return False

    async def _confirm_logged_in(self, page) -> bool:
        if await self._is_login_page(page):
            return False
        if await self._has_market_content(page):
            return True

        with contextlib.suppress(Exception):
            await page.wait_for_load_state("networkidle", timeout=3000)
        await asyncio.sleep(jitter(1.5, 0.5))

        if await self._is_login_page(page):
            return False
        return await self._has_market_content(page)

    async def _ensure_logged_in(self, page, context=None):
        """
        检查登录状态。如已登录（能看到产品树）直接返回。
        如需登录，则执行登录流程并保存 auth 数据。
        context 参数用于 _capture_auth_after_login 提取 cookies。
        """
        need_login = await self._is_login_page(page)

        if not need_login:
            if not await self._confirm_logged_in(page):
                self._log("页面未展示登录框，但也未检测到行情内容，判定为需要重新登录")
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
            return

        if self.request_sms:
            if not self.phone:
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
            try:
                phone_input = page.locator(
                    'input[placeholder*="手机号"], input[type="tel"], input[name*="phone"]'
                ).first
                if await phone_input.count() > 0:
                    await phone_input.fill(self.phone)

                clicked = False
                for selector in [
                    'button:has-text("获取验证码")',
                    'button:has-text("发送验证码")',
                    '.arco-btn:has-text("获取验证码")',
                    '.arco-btn:has-text("发送验证码")',
                    "text=获取验证码",
                    "text=发送验证码",
                ]:
                    btn = page.locator(selector).first
                    if await btn.count() > 0:
                        await human_click(page, selector)
                        clicked = True
                        break

                await asyncio.sleep(jitter(0.8, 0.3))
                if clicked:
                    self._log("已触发牧集验证码发送，请在前端输入验证码后提交")
                else:
                    self._log('未找到"获取验证码"按钮，可能页面结构已变化')
            except Exception as e:
                self._log(f"触发验证码发送失败: {e}")
            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

        if not (self.phone and self.sms_code):
            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

        try:
            phone_input = page.locator('input[placeholder*="手机号"], input[type="tel"], input[name*="phone"]').first
            if await phone_input.count() > 0:
                await phone_input.fill(self.phone)

            code_input = page.locator('input[placeholder*="验证码"], input[name*="code"]').first
            if await code_input.count() > 0:
                await code_input.fill(self.sms_code)

            login_btn = page.locator('button:has-text("登录"), .arco-btn:has-text("登录")').first
            if await login_btn.count() > 0:
                await human_click(page, 'button:has-text("登录"), .arco-btn:has-text("登录")')
                await asyncio.sleep(jitter(2.0, 0.5))  # 等待登录跳转
        except Exception as e:
            self._log(f"自动登录尝试失败: {e}")

        if not await self._confirm_logged_in(page):
            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

        # 登录成功，捕获并保存认证数据
        self._log("登录成功，正在保存认证数据...")
        if context:
            await self._capture_auth_after_login(page, context)

    async def _run_async(self) -> dict:
        try:
            import playwright.async_api  # noqa: F401 — 仅检测是否已安装
        except ImportError:
            self._log("playwright 未安装，请先运行: pip install playwright && playwright install chromium")
            return {"products_inserted": 0, "prices_inserted": 0, "products_total": 0, "prices_total": 0}

        products_inserted = 0
        prices_inserted = 0
        products: list[dict] = []
        prices: list[dict] = []
        self._log(f"牧集爬虫启动 | 并发={self.concurrency} 超时={self.timeout}s 分类={self.product_category or '全部'}")

        # 通过 _PlaywrightManager 启动（含重试 + NODE_OPTIONS 清理 + ProactorEventLoop）
        try:
            pw = await self._pw_manager.start_playwright()
        except Exception as e:
            self._log(f"Playwright 启动失败: {type(e).__name__}: {e}")
            return {"products_inserted": 0, "prices_inserted": 0, "products_total": 0, "prices_total": 0}

        browser = None
        try:
            self._playwright = pw
            self._async_loop = asyncio.get_running_loop()
            launch_opts = {
                "headless": True,
                "args": build_stealth_launch_args(),
            }
            if self.use_proxy and self.proxy_address:
                server = self.proxy_address.split("@")[-1] if "@" in self.proxy_address else self.proxy_address
                launch_opts["proxy"] = {"server": server}
                if "@" in self.proxy_address and "://" in self.proxy_address:
                    creds = self.proxy_address.split("://", 1)[1].split("@", 1)[0]
                    if ":" in creds:
                        uname, pwd = creds.split(":", 1)
                        launch_opts["proxy"]["username"] = uname
                        launch_opts["proxy"]["password"] = pwd

            browser = await pw.chromium.launch(**launch_opts)
            self._browser = browser
            ctx_opts = build_stealth_context_opts()
            context = await browser.new_context(**ctx_opts)
            await context.add_init_script(STEALTH_INIT_SCRIPT)
            context.set_default_timeout(self.timeout * 1000)
            context.set_default_navigation_timeout(self.timeout * 1000)
            page = await context.new_page()

            try:
                # ── Step 1: 先导航到牧集根域（注入 localStorage 需要同源）
                self._log("打开牧集主页以注入认证数据...")
                base_url = "https://web.mooket.com"
                try:  # noqa: SIM105
                    await page.goto(base_url, wait_until="domcontentloaded", timeout=20000)
                except Exception as _exc:
                    logger.exception("Suppressed error in mooket_crawler")
                    pass  # 主页可能重定向，忽略超时

                # ── Step 2: 注入已保存的认证数据
                auth_injected = await self._inject_auth(page, context)
                if auth_injected:
                    self._log("认证数据已注入，准备跳转到行情详情页")
                else:
                    self._log("未找到保存的认证数据，将尝试登录流程")

                # ── Step 3: 导航到行情详情页
                self._log("打开牧集详情页")
                await self._retry(
                    lambda: page.goto(self.DETAILS_URL, wait_until="networkidle", timeout=60000),
                    tries=3,
                    action_name="页面加载",
                )
                await asyncio.sleep(jitter(1.5, 0.5))

                # ── Step 4: 验证登录状态，需要时执行登录（并保存 auth）
                await self._ensure_logged_in(page, context=context)

                # ── Step 5 & 6: 确定要爬取的分类列表
                # product_category = "牛" / "猪" / "" (空=全部)
                # 无论传入哪种，都先从 DOM 中读取真实 Tab 名称（可能是"牛肉"/"猪肉"）
                # 然后用包含匹配来切换
                if self.product_category:
                    categories_to_crawl = [self.product_category]  # 指定了分类，只爬这一种
                else:
                    # 未指定分类时，读取页面所有 Tab，逐一爬取
                    available_tabs = await page.evaluate(
                        """() => {
                          const selectors = ['.arco-tabs-tab', '[role="tab"]'];
                          const seen = new Set();
                          const result = [];
                          for (const sel of selectors) {
                            for (const el of document.querySelectorAll(sel)) {
                              const text = (el.textContent || '').trim();
                              if (text && !seen.has(text)) {
                                seen.add(text);
                                result.push(text);
                              }
                            }
                          }
                          return result;
                        }"""
                    )
                    if available_tabs:
                        categories_to_crawl = available_tabs
                        self._log(f"检测到 {len(available_tabs)} 个分类 Tab: {available_tabs}")
                    else:
                        # 找不到 Tab，使用默认的牛肉
                        categories_to_crawl = ["牛"]
                        self._log("未检测到分类 Tab，默认爬取牛肉分类")

                for cat_idx, cat in enumerate(categories_to_crawl):
                    if self.stop_flag:
                        self._log("收到停止信号，提前结束")
                        break

                    # ⭐ 用 cat 的第一个字（"牛"/"猪"）匹配 Tab 文本
                    # 既支持 cat="牛" 也支持 cat="牛肉"
                    cat_key = cat[0] if cat else cat  # "牛肉" -> "牛", "猪肉" -> "猪"
                    self.product_category = cat_key  # 临时设置，供 _ensure_category_tab 使用

                    self._log(f"[{cat_idx + 1}/{len(categories_to_crawl)}] 开始爬取分类: {cat}（匹配键: {cat_key}）")

                    # ── Step 5: 切换分类 Tab
                    await self._ensure_category_tab(page)

                    # ── Step 6: 切换每个产地获取产品
                    self._log(f"分类 [{cat}] 开始切换产地获取产品...")
                    # 等待 Vue 组件完全渲染
                    await asyncio.sleep(jitter(2.0, 0.5))
                    cat_products = await self._retry(
                        lambda c=cat_key: self._crawl_all_origins_products(page, c),
                        tries=3,
                        action_name=f"[{cat}]产地产品获取",
                    )

                    cat_inserted = self._save_products(cat_products)
                    products.extend(cat_products)
                    products_inserted += cat_inserted
                    self._log(f"分类 [{cat}] 产品解析完成：共 {len(cat_products)} 条，新增 {cat_inserted} 条")

                    self._log(f"分类 [{cat}] 开始遍历SKU抓取价格")
                    cat_prices = await self._crawl_prices_by_products(page, cat_products)
                    cat_prices_inserted = self._save_prices(cat_prices)
                    prices.extend(cat_prices)
                    prices_inserted += cat_prices_inserted
                    self._log(f"分类 [{cat}] 价格抓取完成：共 {len(cat_prices)} 条，新增 {cat_prices_inserted} 条")

                self._log(
                    f"全部分类爬取完成：产品 {len(products)} 条（新增 {products_inserted}），价格 {len(prices)} 条（新增 {prices_inserted}）"
                )

                # ── 去重清理 ──
                try:
                    prod_dup = self._dedup_products()
                    price_dup = self._dedup_prices()
                    if prod_dup or price_dup:
                        self._log(f"[去重] 产品 {prod_dup} 条 / 价格 {price_dup} 条重复记录已清理")
                except Exception as e:
                    self._log(f"[去重] 清理异常: {e}")

            finally:
                self._browser = None
                self._playwright = None
                self._async_loop = None
                if browser:
                    await browser.close()
        finally:
            # 确保 Playwright driver 正确关闭（释放子进程）
            await self._pw_manager.stop_playwright()

        return {
            "products_inserted": products_inserted,
            "prices_inserted": prices_inserted,
            "products_total": len(products),
            "prices_total": len(prices),
        }

    def _run_with_proactor_loop(self, coro):
        """通过 _PlaywrightManager 在 ProactorEventLoop 上运行协程。

        替代 asyncio.run()——后者继承 uvicorn 的 WindowsSelectorEventLoopPolicy，
        在 Windows daemon 线程中创建 SelectorEventLoop，不支持子进程 → NotImplementedError。
        """
        try:
            return self._pw_manager.run_coroutine(coro)
        finally:
            # 每次操作完毕确保 Playwright driver 释放
            self._pw_manager.shutdown()

    def run(self) -> dict:
        self.stop_flag = False
        try:
            asyncio.get_running_loop()
            # 已有事件循环（如在 uvicorn 主线程中调用）
            import concurrent.futures  # noqa: E402

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(self._run_with_proactor_loop, self._run_async())
                return future.result(timeout=3600)
        except RuntimeError:
            # 无事件循环（daemon 线程）——手动创建 ProactorEventLoop
            return self._run_with_proactor_loop(self._run_async())

    def stop(self):
        self.stop_flag = True
        self._log("收到停止请求")
        # 尝试通过 async loop 关闭浏览器（线程安全）
        if self._browser and self._async_loop and not self._async_loop.is_closed():
            try:
                import asyncio  # noqa: E402

                asyncio.run_coroutine_threadsafe(self._browser.close(), self._async_loop)
                self._log("已发送浏览器关闭指令")
            except Exception as e:
                self._log(f"关闭浏览器失败（将在循环检查点退出）: {e}")
        self._browser = None
        self._playwright = None
        self._async_loop = None

    def _build_launch_options(self) -> dict:
        launch_opts = {
            "headless": True,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-dev-shm-usage",
                "--no-sandbox",
            ],
        }
        if self.use_proxy and self.proxy_address:
            server = self.proxy_address.split("@")[-1] if "@" in self.proxy_address else self.proxy_address
            launch_opts["proxy"] = {"server": server}
            if "@" in self.proxy_address and "://" in self.proxy_address:
                creds = self.proxy_address.split("://", 1)[1].split("@", 1)[0]
                if ":" in creds:
                    uname, pwd = creds.split(":", 1)
                    launch_opts["proxy"]["username"] = uname
                    launch_opts["proxy"]["password"] = pwd
        return launch_opts

    async def _create_login_session_and_request_sms_async(self, phone: str) -> str:
        # 通过 _PlaywrightManager 启动（含重试 + NODE_OPTIONS 清理 + ProactorEventLoop）
        pw = await self._pw_manager.start_playwright()

        browser = await pw.chromium.launch(**self._build_launch_options())
        ctx_opts = build_stealth_context_opts()
        context = await browser.new_context(**ctx_opts)
        await context.add_init_script(STEALTH_INIT_SCRIPT)
        page = await context.new_page()

        with contextlib.suppress(Exception):
            await page.goto("https://web.mooket.com", wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(jitter(1.5, 0.5))

        phone_input = page.locator('input[placeholder*="手机号"], input[type="tel"], input[name*="phone"]').first
        if await phone_input.count() > 0:
            await phone_input.fill(phone)
        else:
            await context.close()
            await browser.close()
            await self._pw_manager.stop_playwright()
            raise RuntimeError("未找到手机号输入框")

        clicked = False
        for selector in [
            'button:has-text("获取验证码")',
            'button:has-text("发送验证码")',
            '.arco-btn:has-text("获取验证码")',
            '.arco-btn:has-text("发送验证码")',
            "text=获取验证码",
            "text=发送验证码",
        ]:
            btn = page.locator(selector).first
            if await btn.count() > 0:
                await human_click(page, selector)
                clicked = True
                break

        if not clicked:
            await context.close()
            await browser.close()
            await self._pw_manager.stop_playwright()
            raise RuntimeError("未找到获取验证码按钮")

        await asyncio.sleep(jitter(1.0, 0.3))
        session_id = mooket_login_session_manager.create_session(browser, context, page, phone, playwright=pw)
        return session_id

    def create_login_session_and_request_sms(self, phone: str) -> str:
        return self._run_with_proactor_loop(self._create_login_session_and_request_sms_async(phone))

    async def _complete_login_session_async(self, session_id: str, sms_code: str) -> dict:
        session = mooket_login_session_manager.get_session(session_id)
        if not session:
            raise KeyError(session_id)

        page = session.page
        context = session.context
        browser = session.browser

        try:
            code_input = page.locator('input[placeholder*="验证码"], input[name*="code"]').first
            if await code_input.count() == 0:
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
            await code_input.fill(sms_code)

            login_btn = page.locator('button:has-text("登录"), .arco-btn:has-text("登录")').first
            if await login_btn.count() > 0:
                await human_click(page, 'button:has-text("登录"), .arco-btn:has-text("登录")')
            await asyncio.sleep(jitter(2.5, 0.5))

            if await page.locator(".detail-left .arco-tree").count() == 0:
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

            await self._capture_auth_after_login(page, context)
            return {"success": True, "message": "登录成功"}
        finally:
            mooket_login_session_manager.pop_session(session_id)
            with contextlib.suppress(Exception):
                await page.close()
            with contextlib.suppress(Exception):
                await context.close()
            with contextlib.suppress(Exception):
                await browser.close()
            await self._pw_manager.stop_playwright()

    def complete_login_session(self, session_id: str, sms_code: str) -> dict:
        return self._run_with_proactor_loop(self._complete_login_session_async(session_id, sms_code))

    def login_and_save_auth(self, phone: str = "", sms_code: str = "") -> dict:
        """
        仅执行登录并保存认证数据，不爬取任何内容。
        成功：返回 {"success": True, "message": "登录成功"}
        失败：抛出 MooketReloginRequired 或其他异常
        """

        def _log(msg: str):
            logger.info(msg)

        async def _do():
            # 通过 _PlaywrightManager 启动（含重试 + NODE_OPTIONS 清理 + ProactorEventLoop）
            try:
                pw = await self._pw_manager.start_playwright()
            except Exception as e:
                _log(f"Playwright 启动失败: {type(e).__name__}: {e}")
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")  # noqa: B904
            try:
                launch_opts = {
                    "headless": True,
                    "args": build_stealth_launch_args(),
                }
                if self.use_proxy and self.proxy_address:
                    server = self.proxy_address.split("@")[-1] if "@" in self.proxy_address else self.proxy_address
                    launch_opts["proxy"] = {"server": server}
                    if "@" in self.proxy_address and "://" in self.proxy_address:
                        creds = self.proxy_address.split("://", 1)[1].split("@", 1)[0]
                        if ":" in creds:
                            uname, pwd = creds.split(":", 1)
                            launch_opts["proxy"]["username"] = uname
                            launch_opts["proxy"]["password"] = pwd

                browser = await pw.chromium.launch(**launch_opts)
                ctx_opts = build_stealth_context_opts()
                context = await browser.new_context(**ctx_opts)
                await context.add_init_script(STEALTH_INIT_SCRIPT)
                page = await context.new_page()

                try:
                    base_url = "https://web.mooket.com"
                    with contextlib.suppress(Exception):
                        await page.goto(base_url, wait_until="domcontentloaded", timeout=20000)

                    auth_injected = await self._inject_auth(page, context)
                    if auth_injected:
                        _log("已有认证数据已注入")

                    _log("打开牧集详情页以验证登录状态")
                    await self._retry(
                        lambda: page.goto(self.DETAILS_URL, wait_until="networkidle", timeout=60000),
                        tries=3,
                        action_name="页面加载",
                    )
                    await asyncio.sleep(jitter(1.5, 0.5))

                    _log(f"尝试登录，手机号={phone}")
                    login_hints = [
                        ".login",
                        ".login-form",
                        'input[type="tel"]',
                        'input[placeholder*="验证码"]',
                        'button:has-text("登录")',
                        'button:has-text("获取验证码")',
                    ]
                    need_login = False
                    for sel in login_hints:
                        try:
                            if await page.locator(sel).count() > 0:
                                need_login = True
                                break
                        except Exception as _exc:
                            logger.exception("Suppressed error in mooket_crawler")
                            continue

                    if not need_login:
                        if await page.locator(".detail-left .arco-tree").count() == 0:
                            if _AUTH_FILE.exists():
                                _AUTH_FILE.unlink(missing_ok=True)
                            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
                    else:
                        if not phone:
                            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
                        if sms_code:
                            phone_input = page.locator(
                                'input[placeholder*="手机号"], input[type="tel"], input[name*="phone"]'
                            ).first
                            if await phone_input.count() > 0:
                                await phone_input.fill(phone)
                                _log("已填入手机号")
                            code_input = page.locator('input[placeholder*="验证码"], input[name*="code"]').first
                            if await code_input.count() > 0:
                                await code_input.fill(sms_code)
                                _log("已填入验证码")
                            login_btn = page.locator(
                                'button:has-text("登录"), button:has-text("确认"), .arco-btn:has-text("登录")'
                            ).first
                            if await login_btn.count() > 0:
                                await human_click(
                                    page,
                                    'button:has-text("登录"), button:has-text("确认"), .arco-btn:has-text("登录")',
                                )
                                _log("已点击登录按钮，等待服务器响应...")
                                # 分阶段等待，随机间隔检查，最多等待6秒
                                for i in range(6):
                                    await asyncio.sleep(jitter(1.0, 0.3))
                                    tree_count = await page.locator(".detail-left .arco-tree").count()
                                    _log(f"等待登录响应 [{i + 1}/6s] - 检测到树形组件: {tree_count}")
                                    if tree_count > 0:
                                        _log("检测到登录成功，跳出等待")
                                        break
                                else:
                                    _log("等待超时，未检测到登录成功")
                            else:
                                _log("未找到登录按钮")
                                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
                        else:
                            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

                    if await page.locator(".detail-left .arco-tree").count() == 0:
                        raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

                    _log("登录成功，保存认证数据")
                    await self._capture_auth_after_login(page, context)
                    return {"success": True, "message": "登录成功"}

                finally:
                    await browser.close()
                    await self._pw_manager.stop_playwright()
            except MooketReloginRequired:
                await self._pw_manager.stop_playwright()
                raise
            except Exception as e:
                await self._pw_manager.stop_playwright()
                _log(f"登录过程出错: {e}")
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")  # noqa: B904

        try:
            asyncio.get_running_loop()
            import concurrent.futures  # noqa: E402

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(self._run_with_proactor_loop, _do()).result(timeout=300)
        except RuntimeError:
            return self._run_with_proactor_loop(_do())
        except MooketReloginRequired:
            raise
        except Exception as e:
            logger.exception("login_and_save_auth 异常: %s", e)
            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")  # noqa: B904

    # ── 微信扫码登录 API ─────────────────────────────────────────────────────────

    async def _api_qrcode_create(self) -> dict:
        """调用牧集 API 生成微信扫码登录二维码"""
        import httpx  # noqa: E402

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{_MOOKET_API_BASE}/uac/api/login/qrcode",
                json={},
                headers={
                    "Content-Type": "application/json",
                    "Referer": "https://web.mooket.com/",
                    "Origin": "https://web.mooket.com",
                },
            )
            data = resp.json()
            if data.get("code") == 200:
                return data.get("result", {})
            raise Exception(f"生成二维码失败: {data}")

    async def _api_qrcode_status(self, uuid: str) -> dict:
        """查询扫码状态: 0=未扫码, 1=已扫码待确认, 2=已确认, 3=过期"""
        import httpx  # noqa: E402

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{_MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/scanInfo",
                headers={
                    "Referer": "https://web.mooket.com/",
                    "Origin": "https://web.mooket.com",
                },
            )
            return resp.json()

    async def _api_qrcode_confirm(self, uuid: str) -> dict:
        """确认扫码登录"""
        import httpx  # noqa: E402

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{_MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/confirm",
                json={},
                headers={
                    "Content-Type": "application/json",
                    "Referer": "https://web.mooket.com/",
                    "Origin": "https://web.mooket.com",
                },
            )
            return resp.json()

    # ── 前端友好的登录 API ───────────────────────────────────────────────────────

    def create_qrcode_session(self) -> dict:
        """
        生成微信扫码登录二维码，返回扫码 URL。
        前端可以把这个 URL 转换成二维码图片让用户扫码。
        返回: {"session_id": uuid, "scan_url": url}
        """

        async def _do():
            result = await self._api_qrcode_create()
            uuid = result.get("uuid", "")
            scan_url = result.get("link", "")
            # 通过 _PlaywrightManager 启动（含重试 + NODE_OPTIONS 清理 + ProactorEventLoop）
            pw = await self._pw_manager.start_playwright()
            browser = await pw.chromium.launch(headless=False, args=["--no-sandbox"])
            page = await browser.new_page()
            await page.goto(scan_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(1)
            session_id = mooket_login_session_manager.create_session(
                browser=browser, context=None, page=page, phone="", playwright=pw
            )
            # 保存 uuid 和 browser 引用
            session = mooket_login_session_manager.get_session(session_id)
            if session:
                session.uuid = uuid
            return {
                "session_id": session_id,
                "scan_url": scan_url,
                "uuid": uuid,
            }

        return self._run_with_proactor_loop(_do())

    def poll_qrcode_status(self, session_id: str) -> dict:
        """
        轮询扫码状态。
        返回: {"status": 0/1/2/3, "message": str, "logged_in": bool}
        """
        session = mooket_login_session_manager.get_session(session_id)
        if not session:
            return {"status": -1, "message": "session 不存在或已过期", "logged_in": False}

        uuid = getattr(session, "uuid", "")
        if not uuid:
            return {"status": -1, "message": "uuid 不存在", "logged_in": False}

        async def _poll():
            info = await self._api_qrcode_status(uuid)
            status = info.get("result", 0)
            messages = {0: "请用微信扫码", 1: "已扫码，请在微信中确认", 2: "登录成功", 3: "二维码已过期"}
            result = {
                "status": status,
                "message": messages.get(status, f"未知状态: {status}"),
                "logged_in": status == 2,
                "raw": info,
            }

            # 如果状态=2（已确认），确认登录并捕获 auth
            if status == 2:
                try:
                    await self._api_qrcode_confirm(uuid)
                    page = session.page
                    context = session.context
                    if page and context:
                        await self._capture_auth_after_login(page, context)
                    result["message"] = "登录成功，认证数据已保存"
                except Exception as e:
                    result["message"] = f"登录成功但保存失败: {e}"

            return result

        return self._run_with_proactor_loop(_poll())

    def close_qrcode_session(self, session_id: str):
        """关闭扫码登录浏览器会话"""
        mooket_login_session_manager.close_session(session_id)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s %(message)s",
    )

    crawler = MooketCrawler()
    result = crawler.run()
    print(result)
