"""
牧集 Playwright 生命周期管理器
- ProactorEventLoop 持久化（Windows 兼容）
- Playwright 实例复用
- NODE_OPTIONS 环境变量清理
"""

import asyncio
import contextlib
import logging
import os
import sys
import threading
from collections.abc import Callable

logger = logging.getLogger(__name__)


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


class PlaywrightManager:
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
