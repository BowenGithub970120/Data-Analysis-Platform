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


# ── 中断判定工具 ─────────────────────────────────────────────────────────────
# 牧集爬虫运行时，用户可在任意时刻点击「停止」，或因为服务关闭/超时清理而被中断，
# 浏览器也可能**自己**崩溃。三种情况都会让已持有的 browser/context/page 全部失效，
# 接下来每一次 page.* 调用都会抛 "Target closed" / "Browser has been closed" /
# "Page crashed" 一类异常——都属于**预期路径**，不能再按「意外错误」打印堆栈，
# 否则用户停止一次就会刷出一屏报错。
#
# 但对外必须区分「用户停止」与「自行崩溃」：后者要留下 WARNING 级别痕迹，
# 否则真实故障在 UI 上会显示成「已被停止」，没人跟进。
_CLOSED_MARKERS: tuple[str, ...] = (
    "browser has been closed",
    "browser connection has been closed",
    "target page, context or browser has been closed",
    "target closed",
    "connection closed",
    "cannot schedule new futures after shutdown",
    "event loop is closed",
)

# 崩溃类：浏览器/页面**自己**崩了（用户并未点停止）。
# 与「关闭」分开是为了可观测性——崩溃若被当成用户停止，UI 会显示「已被停止」，
# 运营会误以为是自己点错了，真实故障反而没人跟进。
_CRASH_MARKERS: tuple[str, ...] = (
    "page crashed",
    "target crashed",
    "browser has been disconnected",
    "browser process exited",
)


def describe_exception(exc: BaseException | None) -> str:
    """把异常整理成 `类型: 消息` 形式，便于写日志而不是打堆栈。"""
    if exc is None:
        return ""
    message = str(exc).strip()
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


def is_interruption_error(exc: BaseException | None) -> bool:
    """判断异常是否来自「浏览器/页面/事件循环已被关闭」的中断场景。

    命中即表示资源已在外部失效——清理时应视为成功（幂等），业务侧应
    中止当前循环而不是继续重试。
    """
    if exc is None:
        return False
    if isinstance(exc, asyncio.CancelledError):
        # Python 3.8+ 起 CancelledError 继承 BaseException，
        # 不会被 `except Exception` 捕获，这里单独识别。
        return True
    text = str(exc).lower()
    return any(marker in text for marker in _CLOSED_MARKERS) or any(marker in text for marker in _CRASH_MARKERS)


def is_browser_crash_error(exc: BaseException | None) -> bool:
    """判断异常是否为「浏览器/页面自行崩溃」——即**不是**用户点的停止。

    崩溃同样会让资源失效（所以 `is_interruption_error()` 也返回 True，清理仍按成功处理），
    但对外必须区分：崩溃要留下 WARNING 级别痕迹，不能伪装成一次成功的停止。
    """
    if exc is None:
        return False
    if isinstance(exc, asyncio.CancelledError):
        return False
    text = str(exc).lower()
    return any(marker in text for marker in _CRASH_MARKERS)


async def safe_close(resource, label: str, log_fn: Callable[[str], None] | None = None) -> bool:
    """幂等关闭 Playwright 资源（browser / context / page）。

    资源已在外部被关闭（用户停止、超时清理、driver 进程退出）时返回 True——
    重复 close 会抛 `Browser has been closed`，这类异常若继续上抛会盖掉真正的
    业务异常，并让 `finally` 变成新的报错来源。
    """
    if resource is None:
        return False
    try:
        await resource.close()
        return True
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 — 清理路径需统一兜底，避免二次异常
        if is_interruption_error(exc):
            return True
        # 真实关闭失败不能只落 INFO：调用方的 log_fn 通常是 INFO 级别（如爬虫的 _log），
        # 单靠它会在日志里淹没掉。这里无论是否传 log_fn 都补一条模块级 WARNING。
        message = f"关闭 {label} 时出错（已忽略）: {describe_exception(exc)}"
        logger.warning(message)
        if log_fn:
            log_fn(message)
        return False


async def _drain_loop_once() -> None:
    """让事件循环跑一轮回调，冲刷尚未完成的清理协程，减少 'Task was destroyed' 告警。"""
    await asyncio.sleep(0)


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
        """停止 Playwright 实例，释放 driver 子进程。

        幂等且不可抛错：本方法基本只在 `finally` 里调用，一旦抛异常会盖掉
        真正的业务异常（或直接成为新的报错来源）。
        """
        pw_ctx = self._pw_ctx
        self._pw = None
        self._pw_ctx = None
        if pw_ctx is None:
            return
        with contextlib.suppress(Exception):
            await pw_ctx.__aexit__(None, None, None)
        self._log("Playwright 实例已关闭")

    def shutdown(self):
        """完全关闭：Playwright + 事件循环（幂等，永不上抛）。"""
        loop = self._loop
        self._loop = None
        if loop is None:
            self._pw = None
            self._pw_ctx = None
            return

        # 先关 Playwright（driver 子进程），再收尾事件循环
        if loop.is_closed():
            self._log("事件循环已关闭，跳过 Playwright 清理")
        elif loop.is_running():
            # 由别的线程驱动着：此时不能 run_until_complete，交给 finally 里的 stop_playwright
            self._log("事件循环正在运行中，跳过本线程清理")
        else:
            if self._pw_ctx is not None:
                with contextlib.suppress(Exception):
                    loop.run_until_complete(self._pw_ctx.__aexit__(None, None, None))
            self._pw = None
            self._pw_ctx = None
            with contextlib.suppress(Exception):
                loop.run_until_complete(_drain_loop_once())
            with contextlib.suppress(Exception):
                loop.run_until_complete(loop.shutdown_asyncgens())
            with contextlib.suppress(Exception):
                loop.close()
            self._log("事件循环已关闭")

        # 解绑线程绑定的事件循环：避免给当前线程留下一个已关闭的 loop，
        # 后续 asyncio.get_event_loop() 拿到它时会报 "Event loop is closed"。
        if threading.current_thread().ident == self._thread_id:
            with contextlib.suppress(Exception):
                asyncio.set_event_loop(None)
        self._thread_id = None

    @property
    def playwright(self):
        return self._pw

    @property
    def loop(self):
        return self._loop
