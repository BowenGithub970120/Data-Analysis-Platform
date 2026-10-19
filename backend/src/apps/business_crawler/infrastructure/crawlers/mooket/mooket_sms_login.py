"""
牧集爬虫 - 短信验证码登录 session 机制

从 MooketCrawler 中拆出（2026-10-19）：mooket_crawler.py 已逼近 backend_gate
的 800 行巨文件红线，而 SMS 登录是**独立于爬取流程**的一条调用链
（有头浏览器 → 填手机号 → 点获取验证码 → 用户凭码 complete → 保存认证），
与爬取互不共享状态。

对外仍由 MooketCrawler.create_login_session_and_request_sms /
complete_login_session 转发，调用方（crawler 域的 MooketAuthService 经
business_crawler_facade）无感知。

线程/loop 模型（2026-10-19 修复）：
  create 与 complete 是两个独立的 HTTP 请求，协程统一经
  mooket_login_session_manager 的持久 worker loop 执行——此前各自经
  _run_with_proactor_loop，其 finally 的 shutdown() 会关掉本次 loop 并
  丢弃 Playwright driver 引用，complete 时 session 里的页面对象已绑定
  死 loop，且 driver 子进程随每次调用泄漏一个。（该机制此前没有任何
  路由调用，上述问题从未暴露。）
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_auth import (
    MooketReloginRequired,
    capture_auth_after_login,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_login_session import (
    mooket_login_session_manager,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_playwright_manager import (
    PlaywrightManager,
    safe_close,
)
from backend.src.apps.business_crawler.infrastructure.stealth_utils import (
    STEALTH_INIT_SCRIPT,
    build_stealth_context_opts,
    human_click,
    jitter,
)

# 手机号/验证码输入框与按钮选择器（与 mooket_login.py 保持一致）
_PHONE_SELECTOR = 'input[placeholder*="手机号"], input[type="tel"], input[name*="phone"]'
_CODE_SELECTOR = 'input[placeholder*="验证码"], input[name*="code"]'
_SMS_BUTTON_SELECTORS = [
    'button:has-text("获取验证码")',
    'button:has-text("发送验证码")',
    '.arco-btn:has-text("获取验证码")',
    '.arco-btn:has-text("发送验证码")',
    "text=获取验证码",
    "text=发送验证码",
]
_LOGIN_BUTTON_SELECTOR = 'button:has-text("登录"), .arco-btn:has-text("登录")'


def _build_launch_options(use_proxy: bool, proxy_address: str, headless: bool = False) -> dict:
    """SMS 登录浏览器启动参数（默认有头：用户要在页面里填手机号/验证码）。"""
    launch_opts = {
        "headless": headless,
        "args": [
            "--disable-blink-features=AutomationControlled",
            "--disable-dev-shm-usage",
            "--no-sandbox",
        ],
    }
    if use_proxy and proxy_address:
        server = proxy_address.split("@")[-1] if "@" in proxy_address else proxy_address
        launch_opts["proxy"] = {"server": server}
        if "@" in proxy_address and "://" in proxy_address:
            creds = proxy_address.split("://", 1)[1].split("@", 1)[0]
            uname, pwd = creds.split(":", 1)
            launch_opts["proxy"]["username"] = uname
            launch_opts["proxy"]["password"] = pwd
    return launch_opts


class MooketSmsLogin:
    """短信验证码登录会话：create（发码）→ complete（验码保存）。

    协程由 MooketCrawler 交给 session manager 的持久 worker loop 执行，
    本类只负责描述「做什么」，不自己跑 loop。
    """

    def __init__(self, pw_manager: PlaywrightManager, log_fn: Callable[[str], None]):
        self._pw_manager = pw_manager
        self._log = log_fn

    async def create_session(self, phone: str, use_proxy: bool = False, proxy_address: str = "") -> str:
        """有头浏览器打开登录页、填手机号、点「获取验证码」，返回 session_id。"""
        pw = await self._pw_manager.start_playwright()
        browser = await pw.chromium.launch(**_build_launch_options(use_proxy, proxy_address))
        try:
            ctx_opts = build_stealth_context_opts()
            context = await browser.new_context(**ctx_opts)
            await context.add_init_script(STEALTH_INIT_SCRIPT)
            page = await context.new_page()

            with contextlib.suppress(Exception):
                await page.goto("https://web.mooket.com", wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(jitter(1.5, 0.5))

            phone_input = page.locator(_PHONE_SELECTOR).first
            if await phone_input.count() > 0:
                await phone_input.fill(phone)
            else:
                await context.close()
                raise RuntimeError("未找到手机号输入框")

            clicked = False
            for selector in _SMS_BUTTON_SELECTORS:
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

    async def complete_session(self, session_id: str, sms_code: str) -> dict:
        """提交验证码完成登录；成功后 capture_auth_after_login 落盘。"""
        session = mooket_login_session_manager.get_session(session_id)
        if not session:
            raise KeyError(session_id)

        page = session.page
        context = session.context
        browser = session.browser

        try:
            code_input = page.locator(_CODE_SELECTOR).first
            if await code_input.count() == 0:
                raise MooketReloginRequired("MOOKET_RELOGIN_REQUIRED")
            await code_input.fill(sms_code)

            login_btn = page.locator(_LOGIN_BUTTON_SELECTOR).first
            if await login_btn.count() > 0:
                await human_click(page, _LOGIN_BUTTON_SELECTOR)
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
            # 必须 stop「创建 session 时」启动的 Playwright 实例：此前这里错停
            # 新 crawler 实例未启动的 manager（空转），node driver 子进程随
            # 每个会话泄漏一个（2026-10-19 修复）。
            if session.playwright is not None:
                with contextlib.suppress(Exception):
                    await session.playwright.stop()
