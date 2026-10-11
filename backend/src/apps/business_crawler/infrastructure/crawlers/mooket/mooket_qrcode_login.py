"""
牧集爬虫 - 微信扫码登录 API

从 MooketCrawler 中拆出：mooket_crawler.py 已接近 backend_gate 的
800 行巨文件红线，而扫码登录是**独立于爬取流程**的一条调用链
（APP 扫码 → 轮询 → 保存认证），两者互不共享状态。

对外仍由 MooketCrawler.create_qrcode_session / poll_qrcode_status /
close_qrcode_session 转发，调用方无感知。
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_auth import (
    capture_auth_after_login,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_login_session import (
    mooket_login_session_manager,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_playwright_manager import (
    PlaywrightManager,
    safe_close,
)

# 牧集 API 基础地址
MOOKET_API_BASE = "https://gateway.mujidigital.com"

_UA_SEC_HEADERS = {
    "Sec-Ch-Ua": '"Chromium";v="126", "Google Chrome";v="126", "Not?A_Brand";v="99"',
    "Sec-Ch-Ua-Mobile": "?0",
    "Sec-Ch-Ua-Platform": '"Windows"',
}


async def _api_qrcode_create() -> dict:
    import httpx

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{MOOKET_API_BASE}/uac/api/login/qrcode",
            json={},
            headers={
                "Content-Type": "application/json",
                "Referer": "https://web.mooket.com/",
                "Origin": "https://web.mooket.com",
                **_UA_SEC_HEADERS,
            },
        )
        data = resp.json()
        if data.get("code") == 200:
            return data.get("result", {})
        raise Exception(f"生成二维码失败: {data}")


async def _api_qrcode_status(uuid: str) -> dict:
    import httpx

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(
            f"{MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/scanInfo",
            headers={
                "Referer": "https://web.mooket.com/",
                "Origin": "https://web.mooket.com",
                **_UA_SEC_HEADERS,
            },
        )
        return resp.json()


async def _api_qrcode_confirm(uuid: str) -> dict:
    import httpx

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{MOOKET_API_BASE}/uac/api/login/qrcode/{uuid}/confirm",
            json={},
            headers={
                "Content-Type": "application/json",
                "Referer": "https://web.mooket.com/",
                "Origin": "https://web.mooket.com",
                **_UA_SEC_HEADERS,
            },
        )
        return resp.json()


class MooketQrcodeLogin:
    """扫码登录会话：生成二维码 → 轮询状态 → 保存认证。

    协程由 MooketCrawler 交给它的 ProactorEventLoop 执行，本类只负责
    描述「做什么」，不自己跑 loop（loop 的生命周期归爬虫管）。
    """

    def __init__(self, pw_manager: PlaywrightManager, log_fn: Callable[[str], None]):
        self._pw_manager = pw_manager
        self._log = log_fn

    async def create_session(self) -> dict:
        """生成扫码二维码，打开浏览器展示，返回 session_id / scan_url / uuid。"""
        result = await _api_qrcode_create()
        uuid = result.get("uuid", "")
        scan_url = result.get("link", "")
        pw = await self._pw_manager.start_playwright()
        browser = await pw.chromium.launch(headless=False, args=["--no-sandbox"])
        try:
            page = await browser.new_page()
            await page.goto(scan_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(1)
            session_id = mooket_login_session_manager.create_session(
                browser=browser, context=None, page=page, phone="", playwright=pw
            )
            session = mooket_login_session_manager.get_session(session_id)
            if session:
                session.uuid = uuid
            return {"session_id": session_id, "scan_url": scan_url, "uuid": uuid}
        except Exception:
            # 建 session 失败（网络/中断）时不要留下孤儿浏览器窗口
            await safe_close(browser, "扫码登录浏览器", self._log)
            await self._pw_manager.stop_playwright()
            raise

    async def poll_status(self, session_id: str) -> dict:
        """轮询扫码状态；确认登录后捕获并保存认证数据。"""
        session = mooket_login_session_manager.get_session(session_id)
        if not session:
            return {"status": -1, "message": "session 不存在或已过期", "logged_in": False}

        uuid = getattr(session, "uuid", "")
        if not uuid:
            return {"status": -1, "message": "uuid 不存在", "logged_in": False}

        info = await _api_qrcode_status(uuid)
        status = info.get("result", 0)
        messages = {0: "请用微信扫码", 1: "已扫码，请在微信中确认", 2: "登录成功", 3: "二维码已过期"}
        result = {
            "status": status,
            "message": messages.get(status, f"未知状态: {status}"),
            "logged_in": status == 2,
            "raw": info,
        }
        if status == 2:
            try:
                await _api_qrcode_confirm(uuid)
                page = session.page
                context = session.context
                if page and context:
                    await capture_auth_after_login(page, context, self._log)
                result["message"] = "登录成功，认证数据已保存"
            except Exception as e:
                result["message"] = f"登录成功但保存失败: {e}"
        return result

    @staticmethod
    def close_session(session_id: str) -> None:
        """关闭扫码登录浏览器会话。"""
        mooket_login_session_manager.close_session(session_id)
