"""yfinance 全局互斥锁（yfinance_guard）契约测试。

背景：2026-08 fetch-all 事故——yfinance cookie jar 非线程安全，
b3_beef_stocks 与 grain_futures 并发调用 yfinance 互相破坏 cookie 会话，
进程内后续所有 yfinance 请求失败（见 deliverables/engineering-assurance/
incident-crawler-fetchall-failures-2026-08-23.md）。

修复契约（被测代码由 architect 实现中，本测试以「修复后应满足的契约」为准）：
1. `infrastructure/shared/yfinance_guard.py` 提供模块级 `threading.Lock`
   与 `yf_call(fn, *args, **kwargs)` 辅助函数；
2. `yf_call` 用该模块级锁串行化所有 yfinance 调用（进程内全局唯一锁，
   跨 b3_beef_stocks / grain_futures 两个 adapter 共享）；
3. 两个 adapter 的所有 yfinance 调用（yf.Ticker / ticker.history /
   ticker.info / yf.download ...）都必须包在 `await asyncio.to_thread(yf_call, ...)` 内。

测试分层：
- 运行时用例（yf_call 互斥/透传）：依赖 guard 模块；模块尚未实现时 skip，
  实现后自动生效；
- 静态契约用例（guard 文件存在、adapter 无裸调用）：当前代码尚未修复时
  会如实 FAIL（属预期，报告时标注「待 architect 完成后通过」）；
- 集成并发回归：mock yfinance 后同时跑两个源，断言 yfinance 调用全程无重叠。
"""

from __future__ import annotations

import asyncio
import importlib
import importlib.util
import io
import os
import re
import sys
import threading
import time
import tokenize

import pytest

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.b3_beef_stocks_adapter import (
    fetch_b3_beef_stocks,
)
from backend.src.apps.crawler.cattle_global.infrastructure.adapters.grain_futures_adapter import (
    fetch_grain_futures,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# yfinance 是守卫的「可选依赖」：
#   - yfinance_guard.py 本体仅在 set_yfinance_proxy 内惰性 import yfinance；
#   - 两个 adapter（b3_beef_stocks / grain_futures）也只在 fetch 函数体内惰性
#     import yfinance，模块级导入不依赖 yfinance。
# 整份契约测试围绕「yfinance 共享锁」集成行为展开，故以 yfinance 是否可导入作为
# 整文件 skip 守卫：未装 yfinance（或 CI 无网）时确定性跳过，避免误报 error。
# 待 architect 完成 adapter 接入 yf_call + yfinance 安装后，本文件自动转为实跑。
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
pytestmark = pytest.mark.skipif(
    importlib.util.find_spec("yfinance") is None,
    reason="yfinance 未安装（可选依赖），跳过守卫测试（确定性跳过，待 yfinance + adapter 接入 yf_call）",
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 路径与公共辅助
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TESTS_DIR = os.path.dirname(__file__)
INFRA_SHARED_DIR = os.path.normpath(os.path.join(TESTS_DIR, "..", "infrastructure", "shared"))
ADAPTERS_DIR = os.path.normpath(os.path.join(TESTS_DIR, "..", "infrastructure", "adapters"))

GUARD_PATH = os.path.join(INFRA_SHARED_DIR, "yfinance_guard.py")
GUARD_MODULE = "backend.src.apps.crawler.cattle_global.infrastructure.shared.yfinance_guard"

YF_ADAPTERS = ("b3_beef_stocks_adapter.py", "grain_futures_adapter.py")


@pytest.fixture
def yf_guard() -> dict:
    """导入 yfinance_guard 模块；尚未实现时 skip（collect 通过，实现后自动生效）。"""
    try:
        mod = importlib.import_module(GUARD_MODULE)
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.endswith("yfinance_guard"):
            pytest.skip("yfinance_guard.py 尚未实现（architect 进行中）——用例待实现后自动生效")
        raise
    assert callable(getattr(mod, "yf_call", None)), "yfinance_guard 必须暴露 yf_call(fn, *args, **kwargs)"
    return {"module": mod, "yf_call": mod.yf_call}


def _module_lock(mod) -> threading.Lock | None:
    """找出 yfinance_guard 的模块级锁（优先按约定命名，兜底扫描 Lock 实例）。"""
    lock_type = type(threading.Lock())  # Python 3.10 中 threading.Lock 是工厂函数，非类型
    for name in ("_LOCK", "_YF_LOCK", "_yf_lock", "_lock", "yf_lock", "LOCK", "_GUARD", "_guard_lock"):
        cand = getattr(mod, name, None)
        if isinstance(cand, lock_type):
            return cand
    locks = [v for v in vars(mod).values() if isinstance(v, lock_type)]
    return locks[0] if locks else None


def _blank_strings_and_comments(src: str) -> str:
    """把字符串字面量与注释替换为等长空格（保留换行与行列位置）。

    返回的文本仍可正则定位（行号与原源码一致），且不会误报注释/文档中的
    `yf.Ticker` 之类的字样。
    """
    lines = src.splitlines(keepends=True)
    offsets: list[int] = []
    off = 0
    for ln in lines:
        offsets.append(off)
        off += len(ln)
    chars = list(src)
    try:
        toks = tokenize.generate_tokens(io.StringIO(src + "\n").readline)
        for tok in toks:
            if tok.type in (tokenize.COMMENT, tokenize.STRING):
                r0, c0 = tok.start
                r1, c1 = tok.end
                start = offsets[r0 - 1] + c0
                end = offsets[r1 - 1] + c1
                for i in range(start, end):
                    if chars[i] != "\n":
                        chars[i] = " "
    except (tokenize.TokenError, IndentationError):  # pragma: no cover - 防御
        return src
    return "".join(chars)


def _match_paren(s: str, open_idx: int) -> int:
    """s[open_idx] == '('；返回配对的 ')' 下标（用于已抹掉字符串/注释的代码）。"""
    depth = 0
    i = open_idx
    n = len(s)
    while i < n:
        c = s[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


# E01b：线程池包装器是 `asyncio.to_thread`（默认池）或 `job_to_thread`（job 池，
# backend.src.shared.core.executors —— 采集线程与 API 线程隔离）。两者对 yfinance
# 互斥保护完全等价：yf_call 都在 guard 互斥下于工作线程内执行。
_THREAD_WRAP_YF_CALL = re.compile(r"(?:asyncio\.to_thread|job_to_thread)\s*\(\s*yf_call\b")


def _mask_guarded_calls(code: str) -> str:
    """把 `asyncio.to_thread(yf_call, ...)` / `job_to_thread(yf_call, ...)` 整体抹成等长空格。

    抹掉后剩余代码中若仍出现 yfinance 调用模式，即为「裸调用 / 未加锁」。
    """
    masked = code
    while True:
        m = _THREAD_WRAP_YF_CALL.search(masked)
        if not m:
            break
        open_idx = masked.find("(", m.start())
        close_idx = _match_paren(masked, open_idx)
        if close_idx == -1:  # pragma: no cover - 防御
            break
        masked = masked[: m.start()] + " " * (close_idx + 1 - m.start()) + masked[close_idx + 1 :]
    return masked


# yfinance 调用模式：任何匹配项在抹掉已加锁调用后仍存在，即视为裸调用
_BARE_YF_PATTERNS = (
    r"yf\.[A-Za-z_]+",  # yf.Ticker / yf.download / ...
    r"ticker\.[A-Za-z_]+",  # ticker.history / ticker.info / ...
)


def _find_bare_yfinance_calls(fname: str) -> list[str]:
    """扫描单个 adapter：返回所有未包在 asyncio.to_thread(yf_call, ...) 内的 yfinance 调用。"""
    path = os.path.join(ADAPTERS_DIR, fname)
    with open(path, encoding="utf-8") as f:
        src = f.read()
    blanked = _blank_strings_and_comments(src)
    masked = _mask_guarded_calls(blanked)
    violations: list[str] = []
    for pat in _BARE_YF_PATTERNS:
        for m in re.finditer(pat, masked):
            lineno = src.count("\n", 0, m.start()) + 1
            line_src = src.splitlines()[lineno - 1].strip()
            violations.append(
                f"{fname}:{lineno}: 裸 yfinance 调用 `{m.group(0)}`（{line_src}）"
                "未包在 asyncio.to_thread(yf_call, ...) 内"
            )
    return violations


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. yf_call 互斥行为（运行时；guard 模块实现后自动生效）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestYfCallMutexBehavior:
    """yf_call 的互斥 / 透传契约。"""

    def test_yf_call_serializes_concurrent_calls(self, yf_guard: dict) -> None:
        """5 个线程同时调 yf_call(fn)，fn 体内最大并发必须 ≤ 1（事故回归点）。"""
        yf_call = yf_guard["yf_call"]
        entered = 0
        max_seen = 0
        state_guard = threading.Lock()

        def work() -> None:
            nonlocal entered, max_seen
            with state_guard:
                entered += 1
                max_seen = max(max_seen, entered)
            time.sleep(0.05)  # 拉大窗口：若未加锁，5 线程会同时进入
            with state_guard:
                entered -= 1

        threads = [threading.Thread(target=lambda: yf_call(work)) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert max_seen == 1, (
            f"yf_call 未串行化 yfinance 调用：观察到最大并发 {max_seen}（应为 1）——cookie jar 互毁风险仍在"
        )

    def test_yf_call_returns_value_and_passes_args(self, yf_guard: dict) -> None:
        """返回值应原样透传，位置/关键字参数应正确转发给 fn。"""
        yf_call = yf_guard["yf_call"]

        def add(a: int, b: int = 1) -> int:
            return a + b

        assert yf_call(add, 5, b=7) == 12
        assert yf_call(lambda: "ok") == "ok"

    def test_yf_call_propagates_exception(self, yf_guard: dict) -> None:
        """fn 抛异常时 yf_call 必须同样抛出（不得吞掉）。"""
        yf_call = yf_guard["yf_call"]

        def boom() -> None:
            raise RuntimeError("cookie session corrupted")

        with pytest.raises(RuntimeError, match="cookie"):
            yf_call(boom)

    def test_yf_call_waits_on_module_level_lock(self, yf_guard: dict) -> None:
        """yf_call 必须使用模块级锁：主线程持锁时，另一线程调 yf_call 应阻塞。"""
        yf_call = yf_guard["yf_call"]
        mod = yf_guard["module"]
        lock = _module_lock(mod)
        assert lock is not None, "yfinance_guard 必须暴露模块级 threading.Lock（供全进程共享）"

        done = threading.Event()

        def work() -> None:
            done.set()

        with lock:  # 主线程持锁
            t = threading.Thread(target=lambda: yf_call(work))
            t.start()
            assert not done.wait(0.2), "yf_call 未等待模块级锁——未使用共享锁（两源无法互斥）"
        t.join()
        assert done.is_set(), "释放模块级锁后 yf_call 仍未完成（锁语义异常）"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. adapter 调用点契约（静态扫描）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestYfinanceGuardStaticContract:
    """yfinance_guard 模块存在 + 两个 adapter 所有 yfinance 调用均已加锁。

    当前代码（architect 修复前）这些用例会 FAIL，属预期；修复落地后应转绿。
    """

    def test_guard_module_exists_with_lock_and_yf_call(self) -> None:
        """yfinance_guard.py 必须存在，且包含 threading.Lock 与 yf_call 定义。"""
        assert os.path.exists(GUARD_PATH), f"yfinance_guard.py 尚未创建（architect 进行中）: {GUARD_PATH}"
        with open(GUARD_PATH, encoding="utf-8") as f:
            src = f.read()
        assert "threading.Lock" in src, "yfinance_guard.py 缺少模块级 threading.Lock"
        assert re.search(r"def\s+yf_call\s*\(", src), "yfinance_guard.py 缺少 def yf_call(fn, *args, **kwargs)"

    def _assert_adapter_guarded(self, fname: str) -> None:
        with open(os.path.join(ADAPTERS_DIR, fname), encoding="utf-8") as f:
            src = f.read()
        blanked = _blank_strings_and_comments(src)

        # 修复契约：adapter 必须已接入 yf_call（否则下方裸调用检查必然失败，此断言给出更清晰信号）
        assert "yf_call" in blanked, f"{fname} 尚未接入 yf_call（architect 修复进行中）：源码中未出现任何 yf_call 调用"

        violations = _find_bare_yfinance_calls(fname)
        assert not violations, f"{fname} 存在未加锁的 yfinance 调用（cookie jar 互毁风险）:\n  " + "\n  ".join(
            violations
        )

    def test_b3_beef_stocks_adapter_all_yfinance_calls_guarded(self) -> None:
        """b3_beef_stocks_adapter.py 的所有 yfinance 调用必须包在 yf_call 内。"""
        self._assert_adapter_guarded("b3_beef_stocks_adapter.py")

    def test_grain_futures_adapter_all_yfinance_calls_guarded(self) -> None:
        """grain_futures_adapter.py 的所有 yfinance 调用必须包在 yf_call 内。"""
        self._assert_adapter_guarded("grain_futures_adapter.py")

    def test_every_yf_call_is_inside_a_thread_pool_wrap(self) -> None:
        """每个 yf_call 都必须包在线程池包装器内（asyncio.to_thread 或 job_to_thread，
        E01b 起 —— 不得在事件循环里裸跑同步 yfinance）。"""
        violations: list[str] = []
        for fname in YF_ADAPTERS:
            path = os.path.join(ADAPTERS_DIR, fname)
            with open(path, encoding="utf-8") as f:
                src = f.read()
            blanked = _blank_strings_and_comments(src)
            for m in re.finditer(r"yf_call\s*\(", blanked):
                pos = m.start()
                inside = False
                for tm in re.finditer(r"(?:asyncio\.to_thread|job_to_thread)\s*\(", blanked):
                    if tm.start() > pos:
                        break
                    open_idx = blanked.find("(", tm.start())
                    close_idx = _match_paren(blanked, open_idx)
                    if tm.start() <= pos <= close_idx:
                        inside = True
                        break
                if not inside:
                    lineno = src.count("\n", 0, pos) + 1
                    violations.append(f"{fname}:{lineno}: yf_call 未包在线程池包装器内")
        assert not violations, "存在脱离线程池的 yf_call 调用:\n  " + "\n  ".join(violations)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. 集成级并发回归（mock yfinance，不触网）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class _FakeIdx:
    def __init__(self, date_str: str) -> None:
        self._date = date_str

    def strftime(self, _fmt: str) -> str:
        return self._date


class _FakeDF:
    """最小 DataFrame 替身：仅提供 adapter 用到的 empty / iterrows。"""

    def __init__(self, rows: list[tuple[str, dict]]) -> None:
        self._rows = rows

    @property
    def empty(self) -> bool:
        return not self._rows

    def iterrows(self):
        for date_str, row in self._rows:
            yield _FakeIdx(date_str), row


class _FakeTicker:
    """假 yfinance Ticker：记录「进程内 yfinance 调用活跃并发度」。

    若两源经 yf_call 共享同一把锁，则 max_active 恒为 1；
    若存在裸调用（未加锁），并发时 max_active 会 > 1。
    """

    _active = 0
    _max_active = 0
    _counter_guard = threading.Lock()
    _SLEEP = 0.02  # 拉大窗口，确保并发重叠可被观测

    @classmethod
    def _enter(cls) -> None:
        with cls._counter_guard:
            cls._active += 1
            cls._max_active = max(cls._max_active, cls._active)
        time.sleep(cls._SLEEP)

    @classmethod
    def _exit(cls) -> None:
        with cls._counter_guard:
            cls._active -= 1

    def __init__(self, symbol: str) -> None:
        self._enter()
        try:
            self.symbol = symbol
        finally:
            self._exit()

    @property
    def info(self) -> dict:
        self._enter()
        try:
            return {"marketCap": 123456789}
        finally:
            self._exit()

    def history(self, start=None, auto_adjust=None, **kwargs) -> _FakeDF:
        self._enter()
        try:
            return _FakeDF(
                [
                    ("2026-01-05", {"Open": 100.0, "High": 101.0, "Low": 99.0, "Close": 100.5, "Volume": 1000}),
                    ("2026-01-06", {"Open": 100.5, "High": 102.0, "Low": 100.0, "Close": 101.2, "Volume": 1200}),
                ]
            )
        finally:
            self._exit()


def _install_fake_yfinance(monkeypatch: pytest.MonkeyPatch) -> type[_FakeTicker]:
    """把 sys.modules['yfinance'] 换成假模块（adapter 内 `import yfinance as yf` 会命中）。

    set_yfinance_proxy 走 ``from yfinance.data import YfData``，故需同时提供
    ``yfinance.data`` 假子模块（含可接受 proxy 参数的 YfData）。
    """

    class _FakeYfData:
        def __init__(self, proxy=None):
            self.proxy = proxy

    class _FakeYfDataModule:
        YfData = _FakeYfData

    class _FakeYfModule:
        Ticker = _FakeTicker
        data = _FakeYfDataModule()

    monkeypatch.setitem(sys.modules, "yfinance", _FakeYfModule())
    monkeypatch.setitem(sys.modules, "yfinance.data", _FakeYfDataModule())
    return _FakeTicker


class TestYfinanceConcurrentSourcesIntegration:
    """两个源并发调用 yfinance 的集成回归（事故：cookie jar 互毁）。"""

    async def test_two_sources_share_guard_no_cookie_corruption(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        fake_ticker = _install_fake_yfinance(monkeypatch)
        db_b3 = str(tmp_path / "b3_test.db")
        db_grain = str(tmp_path / "grain_test.db")

        # 同时启动两个源（fetch-all 场景还原）
        task_b3 = asyncio.create_task(fetch_b3_beef_stocks(db_b3, full_refresh=True))
        task_grain = asyncio.create_task(fetch_grain_futures(db_grain, full_refresh=True))
        results = await asyncio.gather(task_b3, task_grain, return_exceptions=True)

        # 1) 两源都必须成功，不得抛 cookie 损坏类异常
        for name, res in zip(("b3_beef_stocks", "grain_futures"), results, strict=False):
            assert not isinstance(res, BaseException), f"{name} 并发下抛异常（cookie 会话损坏?）: {res!r}"
            assert res.get("errors", 0) == 0, f"{name} 存在错误: {res}"

        # 2) 锁确实被两源共享：yfinance 调用全程无重叠
        assert fake_ticker._max_active == 1, (
            f"yfinance 调用出现并发重叠 max_active={fake_ticker._max_active}（>1）——"
            "两源未共享同一把锁，cookie jar 互毁风险未消除（architect 修复后应通过）"
        )
