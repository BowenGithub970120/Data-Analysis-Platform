"""
Mooket 登录会话管理器

为每个登录会话保存 Playwright browser / context / page 引用，
支持跨函数调用传递（create → poll → complete / close）。

会话生命周期：
  1. create_session()   — 创建会话，返回 session_id
  2. get_session()       — 获取会话对象（查状态 / 填验证码）
  3. pop_session()       — 仅移除记录，不关闭资源（complete_login_session 内部使用）
  4. close_session()     — 关闭所有资源后移除记录（超时 / 主动关闭）

警告：Playwright 对象为异步，close_session 内部用 asyncio.run() 同步封装。
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import threading
import uuid as _uuid_lib
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.async_api import Browser as AsyncBrowser
    from playwright.async_api import BrowserContext as AsyncBrowserContext
    from playwright.async_api import Page as AsyncPage
    from playwright.async_api import Playwright as AsyncPlaywright

logger = logging.getLogger(__name__)


def _drain_task_exception(task: asyncio.Task) -> None:
    """消费清理任务的异常。

    不消费的话 asyncio 会在任务被 GC 时打印 "Task exception was never retrieved"，
    成为牧集扫码登录中断后最常见的噪音来源。
    """
    if task.cancelled():
        return
    try:
        exc = task.exception()
    except Exception:  # noqa: BLE001 — 任务被取消时 exception() 自身会抛
        return
    if exc is not None:
        logger.debug("牧集登录会话资源清理异常（已忽略）: %s", exc)


@dataclass
class MooketLoginSession:
    """单条登录会话"""

    session_id: str
    browser: AsyncBrowser | None
    context: AsyncBrowserContext | None  # 扫码登录时为 None
    page: AsyncPage | None
    phone: str
    playwright: AsyncPlaywright | None
    uuid: str | None = None  # 扫码登录时由调用方动态设置

    def __post_init__(self) -> None:
        if self.uuid is None:
            self.uuid = None


class MooketLoginSessionManager:
    """线程安全的会话管理器（单例）"""

    def __init__(self) -> None:
        self._sessions: dict[str, MooketLoginSession] = {}
        self._lock = threading.Lock()
        # 保存正在运行的清理任务引用：只有 fire-and-forget 被 GC 后才会报
        # "Task was destroyed but it is pending!"
        self._pending_closes: set[asyncio.Task] = set()

    def create_session(
        self,
        browser: AsyncBrowser,
        context: AsyncBrowserContext | None,
        page: AsyncPage,
        phone: str,
        playwright: AsyncPlaywright | None = None,
    ) -> str:
        """创建新会话，返回 session_id。"""
        session_id = str(_uuid_lib.uuid4())
        session = MooketLoginSession(
            session_id=session_id,
            browser=browser,
            context=context,
            page=page,
            phone=phone,
            playwright=playwright,
        )
        with self._lock:
            self._sessions[session_id] = session
        return session_id

    def get_session(self, session_id: str) -> MooketLoginSession | None:
        """根据 session_id 查询会话。"""
        with self._lock:
            return self._sessions.get(session_id)

    def pop_session(self, session_id: str) -> MooketLoginSession | None:
        """
        移除会话记录（不关闭资源）。
        用于 complete_login_session：在 finally 中先移除记录，
        再单独关闭 page/context/browser（由调用方处理）。
        """
        with self._lock:
            return self._sessions.pop(session_id, None)

    def close_session(self, session_id: str) -> None:
        """
        关闭所有 Playwright 资源（page / context / browser / playwright），
        然后移除会话记录。
        """
        session = self.pop_session(session_id)
        if session is None:
            return

        async def _close() -> None:
            if session.page:
                with contextlib.suppress(Exception):
                    await session.page.close()
            if session.context:
                with contextlib.suppress(Exception):
                    await session.context.close()
            if session.browser:
                with contextlib.suppress(Exception):
                    await session.browser.close()
            if session.playwright:
                with contextlib.suppress(Exception):
                    await session.playwright.stop()

        # 先判断是否已经在事件循环中：不能先 `asyncio.run(_close())` 再靠 RuntimeError 兜底——
        # asyncio.run() 在检测到运行中 loop 时会立刻抛错，而传入的协程对象已经创建却从未被
        # await，GC 时会打印 "RuntimeWarning: coroutine ... was never awaited"。
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # 没有运行中的 loop：同步跑完（asyncio.run 会自建 loop 并回收）
            asyncio.run(_close())
            return

        if loop.is_closed():
            logger.warning("事件循环已关闭，牧集登录会话资源无法异步清理")
            return
        task = loop.create_task(_close())
        # 强引用 + 取回异常，避免任务在清理完成前被 GC 或漏掉异常
        self._pending_closes.add(task)
        task.add_done_callback(self._pending_closes.discard)
        task.add_done_callback(_drain_task_exception)


# 模块级单例
mooket_login_session_manager = MooketLoginSessionManager()
