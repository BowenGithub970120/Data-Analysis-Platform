"""
Mooket 登录会话管理器

为每个登录会话保存 Playwright browser / context / page 引用，
支持跨函数调用传递（create → poll → complete / close）。

会话生命周期：
  1. create_session()   — 创建会话，返回 session_id
  2. get_session()       — 获取会话对象（查状态 / 填验证码）
  3. pop_session()       — 仅移除记录，不关闭资源（complete_login_session 内部使用）
  4. close_session()     — 关闭所有资源后移除记录（超时 / 主动关闭）

持久 worker loop（2026-10-19）：
  create 与 complete 是两个独立的 HTTP 请求，此前各自经
  _run_with_proactor_loop 执行——其 finally 的 shutdown() 会关掉本次
  loop 并丢弃 Playwright driver 引用，complete 时 session 里的 page
  对象已绑定死 loop，且 driver 子进程泄漏。现改为所有会话协程统一在
  本管理器维护的持久 worker loop 上执行（daemon 线程 run_forever 保活），
  create 返回后 loop 不关，complete 经 run_coroutine_threadsafe 复用。

会话 TTL（2026-10-19）：
  验证码通常 5 分钟有效；用户不 complete 时，旧的 create 逻辑会把有头
  浏览器永久留在现场。现按 created_at 做 TTL 惰性清理（create 时触发），
  超时会话关闭全部 Playwright 资源后移除。

警告：Playwright 对象为异步，close_session 内部用 asyncio.run() 同步封装。
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import sys
import threading
import time
import uuid as _uuid_lib
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.async_api import Browser as AsyncBrowser
    from playwright.async_api import BrowserContext as AsyncBrowserContext
    from playwright.async_api import Page as AsyncPage
    from playwright.async_api import Playwright as AsyncPlaywright

logger = logging.getLogger(__name__)

# 会话 TTL：验证码 5 分钟有效，留一倍余量；超时后在下次 create 时惰性清理
SESSION_TTL_SECONDS = 600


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
    created_at: float = field(default_factory=time.time)  # TTL 惰性清理依据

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
        # 持久 worker 事件循环：create/complete 跨 HTTP 请求复用同一 loop，
        # 避免 session 的 Playwright 对象绑定已关闭的 loop（详见模块 docstring）
        self._worker_loop: asyncio.AbstractEventLoop | None = None

    # ── 持久 worker loop ──────────────────────────────────────────────────

    def worker_loop(self) -> asyncio.AbstractEventLoop:
        """获取（并按需创建）持久 worker 事件循环（daemon 线程 run_forever 保活）。"""
        with self._lock:
            if self._worker_loop is None or self._worker_loop.is_closed():
                ready = threading.Event()
                holder: dict[str, asyncio.AbstractEventLoop] = {}

                def _loop_thread() -> None:
                    loop = (
                        asyncio.ProactorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
                    )
                    asyncio.set_event_loop(loop)
                    holder["loop"] = loop
                    ready.set()
                    loop.run_forever()

                threading.Thread(target=_loop_thread, daemon=True, name="mooket-login-loop").start()
                if not ready.wait(timeout=10):
                    raise RuntimeError("牧集登录 worker 事件循环启动超时")
                self._worker_loop = holder["loop"]
            return self._worker_loop

    def run_on_worker(self, coro, timeout: float = 300):
        """在持久 worker loop 上执行协程，同步等待结果。"""
        loop = self.worker_loop()
        future = asyncio.run_coroutine_threadsafe(coro, loop)
        return future.result(timeout=timeout)

    # ── 会话 CRUD ─────────────────────────────────────────────────────────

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
            self._cleanup_expired_locked()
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
        with self._lock:
            session = self._sessions.pop(session_id, None)
        if session is not None:
            self._close_session_unlocked(session)

    def _cleanup_expired_locked(self) -> None:
        """清理超过 TTL 的会话。调用方须已持有 self._lock。

        经 _close_session_unlocked 执行关闭（不再请求锁）——
        threading.Lock 非 RLock，close_session 的加锁路径在此会死锁。
        """
        now = time.time()
        expired = [
            sid for sid, s in self._sessions.items() if now - s.created_at > SESSION_TTL_SECONDS
        ]
        for sid in expired:
            session = self._sessions.pop(sid, None)
            if session is not None:
                logger.info("牧集登录会话超时清理（TTL=%ds）: %s", SESSION_TTL_SECONDS, sid[:8])
                self._close_session_unlocked(session)

    def _close_session_unlocked(self, session: MooketLoginSession) -> None:
        """关闭会话的全部 Playwright 资源（不触碰 self._sessions / self._lock）。

        注意：本方法可能在 create_session 持有 self._lock 时经
        _cleanup_expired_locked 调入——**绝不能**再走 worker_loop()
        （其 with self._lock 会对非重入锁造成自锁死锁），因此此处只做
        无锁引用读取（Python 属性赋值原子，足够安全）。
        """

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

        # 优先复用持久 worker loop（session 的 Playwright 对象本就绑定在它上面）
        loop = self._worker_loop
        if loop is not None and not loop.is_closed():
            try:
                future = asyncio.run_coroutine_threadsafe(_close(), loop)
                future.result(timeout=30)
                return
            except Exception as e:
                logger.debug("worker loop 上关闭会话失败，退化为同步关闭: %s", e)

        # worker loop 不可用：无运行中 loop 时同步跑完；否则只能移交（尽力而为）
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(_close())
            return
        logger.warning("worker loop 不可用且当前处于运行中事件循环内，会话资源可能延迟释放")


# 模块级单例
mooket_login_session_manager = MooketLoginSessionManager()
