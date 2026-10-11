"""牧集爬虫「启动时中断」回归测试。

覆盖的是这样一个真实场景：用户在爬虫**刚启动就开始 entry 阶段**（浏览器已起来、
正在 goto/解析 Dom）时点击「停止」。此时 stop() 会从另一个线程把 browser 关掉，
于是 _run_async 里所有后续 page.* 调用都会抛 Target closed / Browser has been closed。

期望：
- run() 正常返回（带 stopped=True），而不是向外抛异常
- 不产生 ERROR 级日志（此前是 logger.exception + 调度器打 8 行 TRACE）
- 浏览器不会因为「重复关闭」而二次抛错
- stop() 可重复调用且幂等

说明：本用例不启动真实浏览器，用最小替身按 Playwright 的语义建模。
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import contextlib
import logging
import sqlite3
import threading
import warnings

import pytest

from backend.src.apps.business_crawler.infrastructure.crawlers.mooket import (
    mooket_auth,
    mooket_crawler,
    mooket_login_session,
    mooket_playwright_manager,
)
from backend.src.apps.business_crawler.infrastructure.crawlers.mooket import (
    mooket_page_crawler as page_crawler_mod,
)

_TARGET_CLOSED = Exception("Target page, context or browser has been closed")
_BROWSER_CLOSED = Exception("Browser has been closed")

_LOGGERS = (
    "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_crawler",
    "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_page_crawler",
    "backend.src.apps.business_crawler.infrastructure.crawlers.mooket.mooket_playwright_manager",
)


class FakeBrowser:
    """模拟 Browser：close() 只能成功一次，第二次按 Playwright 语义报错。"""

    def __init__(self) -> None:
        self.closed = False
        self.close_calls = 0

    async def close(self) -> None:
        self.close_calls += 1
        if self.closed:
            raise _BROWSER_CLOSED
        self.closed = True

    async def new_context(self, **kwargs):  # noqa: ANN003
        return FakeContext(self)

    async def new_page(self):
        context = FakeContext(self)
        return await context.new_page()


class FakeContext:
    def __init__(self, browser: FakeBrowser) -> None:
        self._browser = browser

    async def add_init_script(self, script):
        return None

    def set_default_timeout(self, timeout):
        return None

    def set_default_navigation_timeout(self, timeout):
        return None

    async def add_cookies(self, cookies):
        return None

    async def new_page(self):
        return FakePage(self._browser)

    async def close(self) -> None:
        return None


class FakePage:
    """页面替身：浏览器一旦被关掉，所有操作都按 Playwright 抛 target-closed。"""

    def __init__(self, browser: FakeBrowser) -> None:
        self._browser = browser
        self.url = "https://web.mooket.com"

    def _guard(self):
        if self._browser.closed:
            raise _TARGET_CLOSED

    async def goto(self, url, **kwargs):
        self._guard()
        return None

    async def evaluate(self, script, arg=None):
        self._guard()
        return []

    def locator(self, selector):
        return FakeLocator(self._browser)

    async def wait_for_timeout(self, timeout):
        self._guard()


class FakeLocator:
    def __init__(self, browser: FakeBrowser) -> None:
        self._browser = browser

    async def count(self) -> int:
        if self._browser.closed:
            raise _TARGET_CLOSED
        return 0

    async def click(self, **kwargs):
        if self._browser.closed:
            raise _TARGET_CLOSED


class FakeChromium:
    def __init__(self, browsers: list[FakeBrowser], on_launch=None) -> None:
        self._browsers = browsers
        self._on_launch = on_launch

    async def launch(self, **kwargs):
        browser = FakeBrowser()
        self._browsers.append(browser)
        if self._on_launch is not None:
            self._on_launch(browser)
        return browser


class FakePlaywright:
    def __init__(self, browsers: list[FakeBrowser], on_launch=None) -> None:
        self.chromium = FakeChromium(browsers, on_launch=on_launch)


@pytest.fixture()
def crawler(monkeypatch, tmp_path):
    monkeypatch.setattr(mooket_crawler, "init_db", lambda *a, **k: None)
    monkeypatch.setattr(mooket_crawler, "get_db_path", lambda name: str(tmp_path / name))
    monkeypatch.setattr(mooket_crawler, "save_products", lambda db_path, items: len(items))
    monkeypatch.setattr(mooket_crawler, "save_prices", lambda db_path, items: len(items))
    monkeypatch.setattr(mooket_crawler, "dedup_products", lambda db_path: 0)
    monkeypatch.setattr(mooket_crawler, "dedup_prices", lambda db_path: 0)
    # 不读取真实认证文件，保证用例与环境无关
    monkeypatch.setattr(mooket_auth, "load_auth", lambda: None)

    # 使用真实的 PlaywrightManager（它本身不依赖 playwright 包），
    # 这样 _ensure_loop / shutdown 的清理行为也在覆盖范围内。
    instance = mooket_crawler.MooketCrawler(product_category="牛")
    yield instance
    # 归还线程的事件循环：shutdown() 会把当前线程的 loop 置为 None，
    # 这里确保不会给同一会话里的其它用例留下已关闭的 loop。
    with contextlib.suppress(RuntimeError):
        loop = asyncio.get_event_loop_policy().get_event_loop()
        if loop is not None and loop.is_closed():
            asyncio.set_event_loop(None)


def _install_fake_playwright(
    monkeypatch,
    crawler,
    browsers,
    *,
    stop_after_goto: bool = False,
    stop_after_launch: bool = False,
):
    """让 _run_async 跑在一套替身 Playwright 上，并在指定时点触发 stop()。

    stop_after_goto=True：模拟「启动完成后、条目还没抓完」时点了停止。
    stop_after_launch=True：模拟「浏览器刚起来，还没初始化完」时点了停止。
    """
    state = {"goto_calls": 0}

    def _maybe_stop(browser: FakeBrowser) -> None:
        crawler.stop()

    fake_pw = FakePlaywright(browsers, on_launch=(_maybe_stop if stop_after_launch else None))

    async def _start_playwright():
        return fake_pw

    monkeypatch.setattr(crawler._pw_manager, "start_playwright", _start_playwright)

    original_goto = FakePage.goto
    if not stop_after_goto:
        monkeypatch.setattr(FakePage, "goto", original_goto)
        return state

    async def goto_with_stop(self, url, **kwargs):
        state["goto_calls"] += 1
        result = await original_goto(self, url, **kwargs)
        if state["goto_calls"] == 1:
            # 模拟用户在「启动后、条目尚未抓取」时点了停止
            crawler.stop()
        return result

    monkeypatch.setattr(FakePage, "goto", goto_with_stop)
    return state


def test_stop_during_startup_returns_normally(crawler, monkeypatch, caplog):
    browsers: list[FakeBrowser] = []
    _install_fake_playwright(monkeypatch, crawler, browsers, stop_after_goto=True)

    caplog.set_level(logging.DEBUG, logger="backend")
    result = crawler.run()

    assert result["stopped"] is True
    assert browsers, "应至少启动一次浏览器"
    assert browsers[0].closed is True, "中断后浏览器必须处于已关闭状态"
    # 关闭可以被重复调用（stop() 一次 + finally 一次），但绝不能二次抛错
    assert browsers[0].close_calls >= 1

    error_records = [r for r in caplog.records if r.levelno >= logging.ERROR and r.name in _LOGGERS]
    assert error_records == [], f"中断路径不应产生 ERROR 日志: {[r.getMessage() for r in error_records]}"


def test_stop_is_idempotent(crawler, monkeypatch, caplog):
    browsers: list[FakeBrowser] = []
    _install_fake_playwright(monkeypatch, crawler, browsers)

    caplog.set_level(logging.DEBUG, logger="backend")

    def _stop_in_thread():
        for _ in range(5):
            crawler.stop()

    # 浏览器尚未创建时反复停止：不得抛错，也不得把 loop 弄坏
    thread = threading.Thread(target=_stop_in_thread)
    thread.start()
    thread.join(timeout=5)

    assert crawler.stop_flag is True
    error_records = [r for r in caplog.records if r.levelno >= logging.ERROR and r.name in _LOGGERS]
    assert error_records == []


def test_stop_right_after_launch_returns_stopped(crawler, monkeypatch, caplog):
    """启动阶段浏览器刚起来（还没完成初始化）就点停止：一样要干净退出。"""
    browsers: list[FakeBrowser] = []
    _install_fake_playwright(monkeypatch, crawler, browsers, stop_after_launch=True)

    caplog.set_level(logging.DEBUG, logger="backend")
    result = crawler.run()

    assert result["stopped"] is True
    assert browsers[0].closed is True, "finally 必须把 stop() 之后才建起来的浏览器关掉"

    error_records = [r for r in caplog.records if r.levelno >= logging.ERROR and r.name in _LOGGERS]
    assert error_records == [], f"中断路径不应产生 ERROR 日志: {[r.getMessage() for r in error_records]}"


def test_page_mixin_recognizes_interruption(crawler):
    assert isinstance(crawler, page_crawler_mod.MooketPageCrawlerMixin)
    assert crawler._is_interrupted(_TARGET_CLOSED) is True
    assert crawler._is_interrupted(asyncio.CancelledError()) is True
    assert crawler._is_interrupted(RuntimeError("boom")) is False
    crawler.stop_flag = False
    assert crawler._is_interrupted(RuntimeError("boom")) is False


def test_run_guarded_downgrades_user_stop_to_partial_result(crawler, caplog):
    """**用户点了停止**：返回阶段性结果 + stopped=True，且只记 INFO 不记 WARNING。"""
    crawler.stop_flag = True
    crawler._partial_result = {
        "products_inserted": 3,
        "prices_inserted": 7,
        "products_total": 3,
        "prices_total": 7,
    }

    async def _interrupted():
        raise _TARGET_CLOSED

    async def _real_failure():
        raise ValueError("页面结构真的变了")

    caplog.set_level(logging.DEBUG, logger="backend")
    result = crawler._run_guarded(_interrupted())

    assert result["stopped"] is True
    assert "crashed" not in result, "用户主动停止不应被标成崩溃"
    assert result["products_inserted"] == 3
    assert result["prices_inserted"] == 7
    assert result["products_total"] == 3
    assert [r for r in caplog.records if r.levelno >= logging.WARNING and r.name in _LOGGERS] == []

    # 停止旗标复位后，真实业务异常必须照旧上抛，不能被静默吞掉
    crawler.stop_flag = False
    with pytest.raises(ValueError, match="页面结构真的变了"):
        crawler._run_guarded(_real_failure())


@pytest.mark.parametrize(
    "exc",
    [
        Exception("Target page, context or browser has been closed"),
        Exception("Browser has been closed"),
        Exception("Target closed"),
        Exception("Page crashed!"),
        asyncio.CancelledError(),
    ],
)
def test_is_interruption_error_marks_playwright_shutdown(exc):
    assert mooket_playwright_manager.is_interruption_error(exc) is True


@pytest.mark.parametrize("exc", [Exception("timeout 30000ms exceeded"), ValueError("bad value"), None])
def test_is_interruption_error_leaves_real_errors_alone(exc):
    assert mooket_playwright_manager.is_interruption_error(exc) is False


@pytest.mark.parametrize(
    "exc",
    [
        Exception("Page crashed!"),
        Exception("Target crashed"),
        Exception("Browser process exited unexpectedly"),
        Exception("Browser has been disconnected"),
    ],
)
def test_is_browser_crash_error_marks_self_crash(exc):
    """自行崩溃必须能被识别出来，才不会在 UI 上被当成用户停止。"""
    assert mooket_playwright_manager.is_browser_crash_error(exc) is True
    # 崩溃同样意味着资源失效，清理路径仍要按「已关闭」处理
    assert mooket_playwright_manager.is_interruption_error(exc) is True


@pytest.mark.parametrize(
    "exc",
    [
        Exception("Browser has been closed"),
        Exception("Target page, context or browser has been closed"),
        Exception("timeout 30000ms exceeded"),
        asyncio.CancelledError(),
        None,
    ],
)
def test_is_browser_crash_error_leaves_user_stop_and_real_errors_alone(exc):
    """用户点击停止造成的「已关闭」不是崩溃，不能被误报成 crashed。"""
    assert mooket_playwright_manager.is_browser_crash_error(exc) is False


def test_safe_close_is_idempotent():
    browser = FakeBrowser()

    async def scenario():
        await browser.close()
        # 二次关闭本会抛 Browser has been closed
        return await mooket_playwright_manager.safe_close(browser, "浏览器")

    loop = asyncio.new_event_loop()
    try:
        assert loop.run_until_complete(scenario()) is True
    finally:
        loop.close()


def test_stop_playwright_never_raises():
    async def scenario():
        class BoomCtx:
            async def __aexit__(self, *args):
                raise _BROWSER_CLOSED

        manager = mooket_playwright_manager.PlaywrightManager()
        manager._pw_ctx = BoomCtx()
        await manager.stop_playwright()
        await manager.stop_playwright()

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(scenario())
    finally:
        loop.close()


def test_shutdown_is_safe_when_loop_already_closed():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    manager = mooket_playwright_manager.PlaywrightManager()
    try:
        manager._loop = loop
        manager._thread_id = threading.current_thread().ident
        loop.close()
        manager.shutdown()  # 不得抛 "Event loop is closed"
        manager.shutdown()  # 幂等
    finally:
        asyncio.set_event_loop(None)


def test_close_future_exception_is_drained():
    """stop() 下发的异步 close 若失败，异常必须被消费，而不是留在 Future 里。"""
    future: concurrent.futures.Future = concurrent.futures.Future()
    future.set_exception(_BROWSER_CLOSED)
    mooket_crawler._drain_close_future(future)
    # 不抛异常即通过；再次读取仍能拿到异常，证明是被消费而非吞掉上下文
    assert future.exception() is _BROWSER_CLOSED


# ── 防「过度吞异常」边界（QA 补充）────────────────────────────────────────────
# 把中断降级为 INFO 的最大风险，是把真实 Bug 一起吞掉。下面这组用例锁定：
# 只要停止旗标没置位、且异常文本不命中中断标记，就必须照旧上抛。


@pytest.mark.parametrize(
    "exc",
    [
        ValueError("页面结构真的变了"),
        sqlite3.OperationalError("database is locked"),
        TimeoutError("Timeout 30000ms exceeded"),
        KeyError("missing_column"),
        Exception("navigation timeout 30000ms exceeded"),
    ],
)
def test_run_guarded_reraises_real_failures_when_not_stopped(crawler, exc):
    """中断旗标未置位时，真实异常必须照旧上抛，不能被转成 stopped=True。"""
    crawler.stop_flag = False

    async def _boom():
        raise exc

    with pytest.raises(type(exc)):
        crawler._run_guarded(_boom())


def test_run_guarded_reraises_cancelled_error(crawler):
    """CancelledError 是 BaseException：必须重新抛出，不能被降级成 stopped。"""
    crawler.stop_flag = False

    async def _cancelled():
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        crawler._run_guarded(_cancelled())


def test_browser_crash_without_user_stop_is_reported_as_crashed(crawler, caplog):
    """浏览器**自己**崩溃（用户没点停止）必须与「用户停止」区分：

    - 返回 `crashed=True` 而不是 `stopped=True`
    - 必须留下 WARNING 级别记录（此前是 INFO 一行，真实故障会被淹没）

    原用例 test_browser_crash_without_user_stop_is_reported_as_stopped 锁定的是
    「崩溃被误判成用户停止」的旧行为，本用例按 QA 的可观测性要求改写为新行为。
    """
    crawler.stop_flag = False

    async def _crash():
        raise Exception("Page crashed!")

    caplog.set_level(logging.DEBUG, logger="backend")
    result = crawler._run_guarded(_crash())

    assert result["crashed"] is True, "自行崩溃必须标记 crashed"
    assert result.get("stopped") is None, "用户并未请求停止，不能标成 stopped"
    assert crawler.stop_flag is False, "本场景用户并未请求停止"

    crash_warnings = [
        r
        for r in caplog.records
        if r.levelno == logging.WARNING and r.name in _LOGGERS and "非用户停止" in r.getMessage()
    ]
    assert crash_warnings, f"自行崩溃必须记 WARNING: {[r.getMessage() for r in caplog.records]}"


def test_retry_gives_up_immediately_on_interruption(crawler):
    """中断异常不再重试 3 次；真实异常的重试次数不能被削减。"""
    crawler.stop_flag = False

    async def _run_case(exc) -> int:
        calls = {"n": 0}

        def factory():
            async def _f():
                calls["n"] += 1
                raise exc

            return _f()

        with contextlib.suppress(BaseException):
            await crawler._retry(factory, tries=3, action_name="页面加载")
        return calls["n"]

    async def scenario():
        interrupted = await _run_case(Exception("Target closed"))
        real = await _run_case(ValueError("真实 Bug"))
        return interrupted, real

    loop = asyncio.new_event_loop()
    try:
        interrupted_calls, real_calls = loop.run_until_complete(scenario())
    finally:
        loop.close()

    assert interrupted_calls == 1, "中断异常应立即放弃重试"
    assert real_calls == 3, "真实异常仍应重试满 3 次"


def test_safe_close_warns_on_real_failure(caplog):
    """真实关闭失败（非「已关闭」）必须留下 WARNING，不能静默。"""

    class FailClose:
        async def close(self):
            raise RuntimeError("关闭时真实出错：磁盘 IO 失败")

    async def scenario():
        return await mooket_playwright_manager.safe_close(FailClose(), "浏览器")

    caplog.set_level(logging.DEBUG, logger="backend")
    loop = asyncio.new_event_loop()
    try:
        assert loop.run_until_complete(scenario()) is False
    finally:
        loop.close()

    warnings = [r for r in caplog.records if r.levelno == logging.WARNING and "关闭 浏览器 时出错" in r.getMessage()]
    assert warnings, f"真实关闭失败必须记 WARNING: {[r.getMessage() for r in caplog.records]}"


def test_login_session_close_keeps_and_releases_task_reference():
    """登录会话清理：任务要有强引用（否则 "Task was destroyed but it is pending!"），
    且完成后必须从 _pending_closes 摘除（否则强引用本身变成泄漏）。"""

    class Res:
        def __init__(self) -> None:
            self.closed = False

        async def close(self) -> None:
            self.closed = True

        async def stop(self) -> None:
            self.closed = True

    manager = mooket_login_session.MooketLoginSessionManager()
    browser, page = Res(), Res()
    session_id = manager.create_session(browser=browser, context=None, page=page, phone="", playwright=None)

    async def scenario():
        manager.close_session(session_id)  # 运行在 loop 内 -> 走 create_task 分支
        assert len(manager._pending_closes) == 1, "清理期间必须持有强引用"
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        return set(manager._pending_closes)

    loop = asyncio.new_event_loop()
    try:
        pending = loop.run_until_complete(scenario())
    finally:
        loop.close()

    assert browser.closed is True, "browser 必须被关闭"
    assert page.closed is True, "page 必须被关闭"
    assert pending == set(), f"清理任务完成后必须摘除强引用，实际残留: {pending}"


def test_login_session_close_emits_no_unawaited_coroutine_warning():
    """回归守卫：close_session 在已有运行中 loop 时，不得产生「协程从未被 await」告警。

    此前 mooket_login_session.py 先执行 `asyncio.run(_close())` 再靠 RuntimeError 兜底，
    而 asyncio.run() 检测到运行中 loop 时会立刻抛错，传入的协程对象已创建却从未被 await，
    GC 时打印 `RuntimeWarning: coroutine ... was never awaited`。
    现改为先 `asyncio.get_running_loop()` 判断。已修复，去掉 xfail 以便回归时**显式失败**。
    """

    class Res:
        async def close(self) -> None:
            return None

    manager = mooket_login_session.MooketLoginSessionManager()
    session_id = manager.create_session(browser=Res(), context=None, page=Res(), phone="", playwright=None)

    async def scenario():
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            manager.close_session(session_id)
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            return [c for c in caught if issubclass(c.category, RuntimeWarning) and "never awaited" in str(c.message)]

    loop = asyncio.new_event_loop()
    try:
        unawaited = loop.run_until_complete(scenario())
    finally:
        loop.close()

    assert unawaited == [], f"不应产生未 await 协程告警: {[str(c.message) for c in unawaited]}"


def test_login_session_close_sync_branch_without_running_loop():
    """无运行中 loop 的同步分支（工程师调换过这一支的控制流）：必须同步清理干净。"""

    class Res:
        def __init__(self) -> None:
            self.closed = False

        async def close(self) -> None:
            self.closed = True

        async def stop(self) -> None:
            self.closed = True

    manager = mooket_login_session.MooketLoginSessionManager()
    browser, page, context, pw_obj = Res(), Res(), Res(), Res()
    session_id = manager.create_session(browser=browser, context=context, page=page, phone="", playwright=pw_obj)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        manager.close_session(session_id)  # 无运行中 loop -> 走 asyncio.run 同步分支
        unawaited = [c for c in caught if issubclass(c.category, RuntimeWarning) and "never awaited" in str(c.message)]

    assert browser.closed is True, "browser 必须被关闭"
    assert page.closed is True, "page 必须被关闭"
    assert context.closed is True, "context 必须被关闭"
    assert pw_obj.closed is True, "playwright 必须被 stop"
    assert manager.get_session(session_id) is None, "会话记录必须被移除"
    assert unawaited == [], f"不应产生未 await 协程告警: {[str(c.message) for c in unawaited]}"


def test_stop_is_noop_when_loop_already_closed(crawler):
    """loop 已关闭时中断：不得抛 "Event loop is closed"，也不得留下浏览器引用。"""
    loop = asyncio.new_event_loop()
    crawler._browser = FakeBrowser()
    crawler._async_loop = loop
    loop.close()

    crawler.stop()  # 不得抛错
    crawler.stop()  # 幂等

    assert crawler.stop_flag is True
    assert crawler._browser is None
    assert crawler._async_loop is None
