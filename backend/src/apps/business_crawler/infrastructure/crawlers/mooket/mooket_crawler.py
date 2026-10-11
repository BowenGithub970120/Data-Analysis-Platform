import logging

logger = logging.getLogger(__name__)

"""
牧集（Mooket）数据爬虫 - 主协调器
- 模块1：产品树爬取（SKU / 产地 / 饲养方式 / 产品名称）
- 模块2：价格数据爬取（厂号 / 日期 / 价格类型 / 现货价 / 涨跌值 / 涨跌幅 / 比较基准）
- 模块3：去重与更新（产品按 sku_code 去重；价格按 sku_code+factory_code+date 去重）
- 模块4：错误处理与重试（网络失败重试 3 次）
"""

import asyncio
import contextlib
import logging
import sys
from collections.abc import Callable
from pathlib import Path

# 允许直接运行：python backend/crawlers/mooket_crawler.py
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_auth import (  # noqa: E402
    MooketReloginRequired,
    capture_auth_after_login,
    ensure_logged_in,
    get_auth_file_path,
    inject_auth,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_db import (  # noqa: E402
    clean_text,
    dedup_prices,
    dedup_products,
    init_db,
    normalize_mmdd,
    save_prices,
    save_products,
    split_feeding_product,
    to_float,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_login_session import (
    mooket_login_session_manager,  # noqa: E402
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_page_crawler import (
    MooketPageCrawlerMixin,  # noqa: E402
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_playwright_manager import (
    PlaywrightManager,  # noqa: E402
    describe_exception,  # noqa: E402
    is_interruption_error,  # noqa: E402
    safe_close,  # noqa: E402
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_qrcode_login import (
    MooketQrcodeLogin,  # noqa: E402
)
from backend.src.apps.business_crawler.infrastructure.stealth_utils import (  # noqa: E402
    STEALTH_INIT_SCRIPT,
    build_stealth_context_opts,
    build_stealth_launch_args,
    human_click,
    jitter,
    random_locale,
    random_timezone,
    random_ua,
    random_viewport,
)
from backend.src.shared.common.db_path import get_db_path  # noqa: E402

logger = logging.getLogger(__name__)


def _drain_close_future(future) -> None:
    """消费 `asyncio.run_coroutine_threadsafe(...)` 返回的 Future。

    不消费的话，close() 抛出的异常会被静默丢弃（且服务端的行为变得难以排查）。
    """
    try:
        exc = future.exception()
    except Exception:  # noqa: BLE001 — Future 已被取消时 exception() 自身会抛
        return
    if exc is not None:
        logger.debug("浏览器异步关闭返回异常（已忽略）: %s", describe_exception(exc))


class MooketCrawler(MooketPageCrawlerMixin):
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
        # 中断时的阶段性结果快照：爬虫被用户停止后没有完成计数，
        # 用它向调度器返回「已经入库多少」而不是抛异常。
        self._partial_result: dict = {
            "products_inserted": 0,
            "prices_inserted": 0,
            "products_total": 0,
            "prices_total": 0,
        }
        # Playwright 生命周期管理器（加固：复用 ProactorEventLoop + 进程级清理）
        self._pw_manager = PlaywrightManager(log_fn=self._log)
        init_db(self.products_db_path, self.prices_db_path)

    def _log(self, msg: str):
        logger.info(msg)
        if self.log_callback:
            self.log_callback(msg)

    def _is_interrupted(self, exc: BaseException | None = None) -> bool:
        """是否处于中断状态：已收到停止请求，或异常本身来自浏览器/页面被关闭。"""
        return self.stop_flag or is_interruption_error(exc)

    # ── DB 操作（委托给 mooket_db 模块）─────────────────────────────────────

    def _dedup_products(self) -> int:
        return dedup_products(self.products_db_path)

    def _dedup_prices(self) -> int:
        return dedup_prices(self.prices_db_path)

    @staticmethod
    def _clean_text(text: str) -> str:
        return clean_text(text)

    @staticmethod
    def _to_float(text: str) -> float | None:
        return to_float(text)

    @staticmethod
    def _normalize_mmdd(mmdd: str) -> str:
        return normalize_mmdd(mmdd)

    @staticmethod
    def _split_feeding_product(raw_name: str) -> tuple[str, str]:
        return split_feeding_product(raw_name)

    def _save_products(self, items: list[dict]) -> int:
        return save_products(self.products_db_path, items)

    def _save_prices(self, items: list[dict]) -> int:
        return save_prices(self.prices_db_path, items)

    # ── 重试 ─────────────────────────────────────────────────────────────────

    async def _retry(self, coro_factory, tries: int = 3, action_name: str = ""):
        last_error = None
        for i in range(tries):
            try:
                return await coro_factory()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                last_error = e
                # 用户已请求停止（或浏览器已被关掉）：继续重试只会刷出一串
                # "Browser has been closed"，直接放弃并让上层按中断处理。
                if self._is_interrupted(e):
                    self._log(f"{action_name}中断，停止重试: {describe_exception(e)}")
                    raise
                self._log(f"{action_name}失败，第{i + 1}/{tries}次重试: {e}")
                await asyncio.sleep(1.0 * (i + 1))
        if last_error is None:
            raise RuntimeError(f"{action_name}失败：未执行任何尝试（tries={tries}）")
        raise last_error

    # ── 主爬取流程 ───────────────────────────────────────────────────────────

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

        # 每次爬取任务入口处随机化浏览器指纹（UA / Viewport / Timezone / Locale）
        self._task_ua = random_ua()
        self._task_viewport = random_viewport()
        self._task_timezone = random_timezone()
        self._task_locale = random_locale()

        # 通过 PlaywrightManager 启动（含重试 + NODE_OPTIONS 清理 + ProactorEventLoop）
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
            ctx_opts = build_stealth_context_opts(
                ua=self._task_ua,
                viewport=self._task_viewport,
                timezone=self._task_timezone,
                locale=self._task_locale,
            )
            context = await browser.new_context(**ctx_opts)
            await context.add_init_script(STEALTH_INIT_SCRIPT)
            context.set_default_timeout(self.timeout * 1000)
            context.set_default_navigation_timeout(self.timeout * 1000)
            page = await context.new_page()

            try:
                # ── Step 1: 先导航到牧集根域（注入 localStorage 需要同源）
                self._log("打开牧集主页以注入认证数据...")
                base_url = "https://web.mooket.com"
                try:
                    await page.goto(base_url, wait_until="domcontentloaded", timeout=20000)
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    if self._is_interrupted(e):
                        self._log("打开主页时已收到停止信号，跳过导航")
                    else:
                        # 主页可能重定向/超时，属预期情况，记 WARNING 而非打印堆栈
                        logger.warning("打开牧集主页失败（忽略，继续后续流程）: %s", describe_exception(e))

                # ── Step 2: 注入已保存的认证数据
                auth_injected = await inject_auth(page, context, self._log)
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
                await ensure_logged_in(
                    page,
                    context,
                    self._log,
                    phone=self.phone,
                    sms_code=self.sms_code,
                    request_sms=self.request_sms,
                )

                # ── Step 5 & 6: 确定要爬取的分类列表
                if self.product_category:
                    categories_to_crawl = [self.product_category]
                else:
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
                        categories_to_crawl = ["牛"]
                        self._log("未检测到分类 Tab，默认爬取牛肉分类")

                for cat_idx, cat in enumerate(categories_to_crawl):
                    if self.stop_flag:
                        self._log("收到停止信号，提前结束")
                        break

                    cat_key = cat[0] if cat else cat
                    self.product_category = cat_key

                    self._log(f"[{cat_idx + 1}/{len(categories_to_crawl)}] 开始爬取分类: {cat}（匹配键: {cat_key}）")

                    # ── Step 5: 切换分类 Tab
                    await self._ensure_category_tab(page)

                    # ── Step 6: 切换每个产地获取产品
                    self._log(f"分类 [{cat}] 开始切换产地获取产品...")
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
                # 中断时也要把已完成阶段的计数留下来，供 run() 返回阶段性结果
                self._partial_result = {
                    "products_inserted": products_inserted,
                    "prices_inserted": prices_inserted,
                    "products_total": len(products),
                    "prices_total": len(prices),
                }
                self._browser = None
                self._playwright = None
                self._async_loop = None
                # stop() 可能已经从另一个线程关掉了浏览器，这里必须容忍二次关闭
                await safe_close(browser, "浏览器", self._log)
        finally:
            await self._pw_manager.stop_playwright()

        return {
            "products_inserted": products_inserted,
            "prices_inserted": prices_inserted,
            "products_total": len(products),
            "prices_total": len(prices),
        }

    # ── 运行控制 ─────────────────────────────────────────────────────────────

    def _run_with_proactor_loop(self, coro):
        """通过 PlaywrightManager 在 ProactorEventLoop 上运行协程。"""
        try:
            return self._pw_manager.run_coroutine(coro)
        finally:
            self._pw_manager.shutdown()

    def run(self) -> dict:
        self.stop_flag = False
        # 先在专用 loop 上判断是否已经在事件循环中：只让这一句进 try，
        # 避免把 ThreadPoolExecutor/future.result 也裹进来——
        # 那些位置抛出的 RuntimeError（如解释器关闭时 "cannot schedule new
        # futures after shutdown"）会导致同一个协程被第二次 run_until_complete，
        # 报 "coroutine is being awaited already" / "attached to a different loop"。
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return self._run_guarded(self._run_async())

        import concurrent.futures

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self._run_guarded, self._run_async())
            return future.result(timeout=3600)  # 全量采集超时: 1h

    def _run_guarded(self, coro) -> dict:
        """执行爬取协程，并把「中断」降级为正常返回而不是抛异常。

        用户点击停止 / 浏览器在中断后失效，都会让 _run_async 抛出 target-closed
        一类异常（Target closed、Browser has been closed…）。这些都是**预期路径**，
        按异常上抛会让调度器当成故障打印整段 traceback。
        """
        try:
            return self._run_with_proactor_loop(coro)
        except (asyncio.CancelledError, KeyboardInterrupt, SystemExit):
            raise
        except BaseException as exc:  # noqa: BLE001 — 中断路径统一在此判定后降级
            if self.stop_flag:
                # 用户真的点了停止：预期路径，一行 INFO 足够
                self._log(f"已停止牧集爬虫（{describe_exception(exc)}），返回中断前的阶段性结果")
                result = dict(self._partial_result)
                result["stopped"] = True
                return result
            if is_interruption_error(exc):
                # 浏览器/页面**自己**崩了：不是用户操作，必须留下 WARNING 级别痕迹，
                # 且用 crashed 而非 stopped 标记，避免真实故障被显示成「已被停止」。
                logger.warning("牧集爬虫被中断（非用户停止）: %s", describe_exception(exc))
                self._log(f"爬虫被浏览器异常中断（{describe_exception(exc)}），返回中断前的阶段性结果")
                result = dict(self._partial_result)
                result["crashed"] = True
                return result
            raise

    def stop(self):
        """请求停止：置停止标志，并尽最大努力从外部关闭浏览器以打断阻塞中的等待。

        幂等：重复调用不会重复下发关闭指令；浏览器/事件循环处于「未初始化」或
        「已关闭」状态时也不抛错，只是退化为「在下一个检查点退出」。
        """
        if self.stop_flag:
            self._log("停止信号已发送，等待当前步骤退出")
            return
        self.stop_flag = True

        browser = self._browser
        loop = self._async_loop
        # 先摘引用，避免 _run_async 的 finally 与这里竞争同一批对象
        self._browser = None
        self._playwright = None
        self._async_loop = None

        self._log("收到停止请求")
        if browser is None or loop is None:
            self._log("浏览器尚未就绪，将在下一个检查点退出")
            return
        if loop.is_closed():
            self._log("事件循环已关闭，跳过远程关闭浏览器")
            return

        try:
            future = asyncio.run_coroutine_threadsafe(browser.close(), loop)
        except RuntimeError as e:
            self._log(f"关闭浏览器失败（将在循环检查点退出）: {describe_exception(e)}")
            return
        # 取回回调里的异常，避免其在 Future 中无人消费
        future.add_done_callback(_drain_close_future)
        self._log("已发送浏览器关闭指令")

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

    # ── SMS 登录会话 ─────────────────────────────────────────────────────────

    async def _create_login_session_and_request_sms_async(self, phone: str) -> str:
        pw = await self._pw_manager.start_playwright()
        browser = await pw.chromium.launch(**self._build_launch_options())
        try:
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
                raise RuntimeError("未找到获取验证码按钮")

            await asyncio.sleep(jitter(1.0, 0.3))
            session_id = mooket_login_session_manager.create_session(browser, context, page, phone, playwright=pw)
            return session_id
        except Exception:
            # 中断/失败时不要把 browser 留在现场（浏览器一旦泄漏会一直挂着 Chromium 进程）
            await safe_close(browser, "登录浏览器", self._log)
            await self._pw_manager.stop_playwright()
            raise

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

            await capture_auth_after_login(page, context, self._log)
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

    # ── 登录并保存认证 ───────────────────────────────────────────────────────

    def login_and_save_auth(self, phone: str = "", sms_code: str = "") -> dict:
        """仅执行登录并保存认证数据，不爬取任何内容。"""

        def _log(msg: str):
            logger.info(msg)

        async def _do():
            try:
                pw = await self._pw_manager.start_playwright()
            except Exception as e:
                _log(f"Playwright 启动失败: {type(e).__name__}: {e}")
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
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

                    auth_injected = await inject_auth(page, context, _log)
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
                        except asyncio.CancelledError:
                            raise
                        except Exception as e:
                            # 选择器未命中是常规分支（页面结构差异 / 页面已失效），不打堆栈
                            if self._is_interrupted(e):
                                _log(f"登录页面已失效（{describe_exception(e)}），中止登录检测")
                                break
                            _log(f"检测登录选择器 [{sel}] 失败: {describe_exception(e)}")
                            continue

                    if not need_login:
                        if await page.locator(".detail-left .arco-tree").count() == 0:
                            auth_file = get_auth_file_path()
                            if auth_file.exists():
                                auth_file.unlink(missing_ok=True)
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
                    await capture_auth_after_login(page, context, _log)
                    return {"success": True, "message": "登录成功"}

                finally:
                    await safe_close(browser, "浏览器", _log)
                    await self._pw_manager.stop_playwright()
            except MooketReloginRequired:
                await self._pw_manager.stop_playwright()
                raise
            except Exception as e:
                await self._pw_manager.stop_playwright()
                _log(f"登录过程出错: {e}")
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

        try:
            asyncio.get_running_loop()
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                return pool.submit(self._run_with_proactor_loop, _do()).result(timeout=300)  # 单次API超时: 5min
        except RuntimeError:
            return self._run_with_proactor_loop(_do())
        except MooketReloginRequired:
            raise
        except Exception as e:
            logger.exception("login_and_save_auth 异常: %s", e)
            raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")

    # ── 微信扫码登录（实现在 mooket_qrcode_login 模块）──────────────────────

    def _qrcode_login(self) -> MooketQrcodeLogin:
        return MooketQrcodeLogin(pw_manager=self._pw_manager, log_fn=self._log)

    def create_qrcode_session(self) -> dict:
        """生成微信扫码登录二维码，返回 session_id / scan_url / uuid。"""
        return self._run_with_proactor_loop(self._qrcode_login().create_session())

    def poll_qrcode_status(self, session_id: str) -> dict:
        """轮询扫码状态。"""
        return self._run_with_proactor_loop(self._qrcode_login().poll_status(session_id))

    def close_qrcode_session(self, session_id: str):
        """关闭扫码登录浏览器会话"""
        MooketQrcodeLogin.close_session(session_id)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s %(message)s",
    )

    crawler = MooketCrawler()
    result = crawler.run()
    logger.info(result)
