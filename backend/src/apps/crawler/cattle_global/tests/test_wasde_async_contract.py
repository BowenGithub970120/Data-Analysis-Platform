"""WASDE 同步阻塞修复契约测试 —— wasde_collector 不得在 event loop 里裸跑同步 fetch_usda_wasde。

背景（2026-08 fetch-all 事故）：`wasde_collector.py` 的 `_fetch_external`（async def）内部直接同步调用
`fetch_usda_wasde()`（usda_wasde.py 的同步函数，含 requests.get + time.sleep 重试），
60 组合（10 商品 × 6 地区）× 3 次重试在 event loop 里全同步阻塞 → fetch-all 中
其他源（argentina/brazil/uruguay 等）无法推进，实测 fetch-all 被拖成 interrupted 33/44。

修复契约（被测代码由 code-reviewer 实现中，本测试以「修复后应满足的契约」为准）：
1. `wasde_collector.py` 必须 `import asyncio`；
2. `_fetch_external` 内所有对 `fetch_usda_wasde` 的调用都必须包在
   `await asyncio.to_thread(fetch_usda_wasde, ...)` 内（不得出现裸调用）；
3. 行为上：fetch_usda_wasde 必须在线程池中执行（不在 event loop 线程），
   且慢请求期间 event loop 仍可响应其他协程（心跳不卡死）。

测试分层（对齐 test_yfinance_guard.py）：
- 静态契约用例：扫描 collector 源码，验证 asyncio 导入 + 所有 fetch_usda_wasde 调用已 to_thread；
- 行为用例（mock adapter，不触网）：返回 FetchResult 不抛异常 / 线程池执行 / 异常被捕获计 errors；
- 关键回归：event loop 响应性验证 —— 慢 fetch 期间心跳协程应继续 tick。

说明：被测代码由 code-reviewer 并发实现；若某用例因被测代码尚未修复而失败，
属预期，报告时会标注「待 code-reviewer 完成后通过」。
"""

from __future__ import annotations

import asyncio
import inspect
import io
import os
import re
import sqlite3
import threading
import time
import tokenize

import pandas as pd
import pytest

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.infrastructure.adapters import usda_wasde
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.wasde_collector import WasdeCollector

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 路径与公共辅助（对齐 test_yfinance_guard.py 的 tokenize 抹除方案）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TESTS_DIR = os.path.dirname(__file__)
COLLECTOR_PATH = os.path.normpath(os.path.join(TESTS_DIR, "..", "infrastructure", "collectors", "wasde_collector.py"))

# 60 组合 = 10 商品 × 6 地区（来自 usda_wasde 模块常量，测试从同一来源读取，避免硬编码漂移）
EXPECTED_COMBOS = len(usda_wasde.SUPPORTED_COMMODITIES) * len(usda_wasde.WASDE_REGIONS)


def _blank_strings_and_comments(src: str) -> str:
    """把字符串字面量与注释替换为等长空格（保留换行与行列位置）。

    返回的文本仍可正则定位（行号与原源码一致），且不会误报注释/文档中的
    `fetch_usda_wasde` 之类的字样。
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


def _fetch_external_blanked() -> str:
    """返回 _fetch_external 方法体（字符串/注释已抹平）的源码。"""
    method_src = inspect.getsource(WasdeCollector._fetch_external)
    return _blank_strings_and_comments(method_src)


def _to_thread_spans(code: str) -> list[tuple[int, int]]:
    """返回 code 中所有 `asyncio.to_thread(` ... 配对 `)` 的 (start, end) 区间。"""
    spans: list[tuple[int, int]] = []
    for m in re.finditer(r"asyncio\.to_thread\s*\(", code):
        open_idx = m.end() - 1  # '('
        close_idx = _match_paren(code, open_idx)
        if close_idx == -1:  # pragma: no cover - 防御
            continue
        spans.append((m.start(), close_idx))
    return spans


def _collector_src() -> str:
    with open(COLLECTOR_PATH, encoding="utf-8") as f:
        return f.read()


def _make_collector(
    monkeypatch: pytest.MonkeyPatch, tmp_path, db_name: str = "cattle_climate_test.db"
) -> WasdeCollector:
    """构造 WasdeCollector，并把源 DB 指向 tmp 目录（避免触碰真实 cattle_climate.db）。

    `_source_db_path` 是 BaseCollector 的只读 property（查 settings.DB_PATHS）；
    这里用 monkeypatch 在 WasdeCollector 类上替换为指向 tmp 文件的 property。
    """
    db_path = str(tmp_path / db_name)
    monkeypatch.setattr(WasdeCollector, "_source_db_path", property(lambda self, _p=db_path: _p))
    return WasdeCollector()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. 静态契约（源码扫描，不依赖网络 / DB）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestWasdeStaticContract:
    """wasde_collector.py 的静态契约：asyncio 已导入 + 所有 fetch_usda_wasde 调用已 to_thread。

    当前代码（code-reviewer 修复前）这些用例会 FAIL，属预期；修复落地后应转绿。
    """

    def test_collector_imports_asyncio(self) -> None:
        """wasde_collector.py 必须 import asyncio（否则无法使用 asyncio.to_thread）。"""
        src = _collector_src()
        blanked = _blank_strings_and_comments(src)
        assert re.search(r"^\s*import\s+asyncio\b", blanked, re.M) or re.search(
            r"^\s*from\s+asyncio\s+import\b", blanked, re.M
        ), (
            "wasde_collector.py 未 import asyncio —— 无法在 _fetch_external 中使用 "
            "asyncio.to_thread（code-reviewer 修复进行中）"
        )

    def test_fetch_external_uses_to_thread(self) -> None:
        """_fetch_external 必须出现线程池包装器（asyncio.to_thread 或 job_to_thread，
        E01b 起 —— 后者 = shared.core.executors 的 job 专用池，语义等价）。"""
        blanked = _fetch_external_blanked()
        assert re.search(r"(?:asyncio\.to_thread|job_to_thread)\s*\(", blanked), (
            "_fetch_external 中未出现线程池包装器（asyncio.to_thread / job_to_thread）—— "
            "同步 fetch_usda_wasde 仍会在 event loop 里裸跑（code-reviewer 修复进行中）"
        )

    def test_every_fetch_usda_wasde_call_wrapped_in_to_thread(self) -> None:
        """_fetch_external 内每个 fetch_usda_wasde( 调用都必须落在 asyncio.to_thread(...) 区间内。"""
        blanked = _fetch_external_blanked()
        spans = _to_thread_spans(blanked)
        violations: list[str] = []
        for m in re.finditer(r"fetch_usda_wasde\s*\(", blanked):
            pos = m.start()
            if not any(s <= pos <= e for s, e in spans):
                lineno = blanked.count("\n", 0, pos) + 1
                violations.append(f"L{lineno}: fetch_usda_wasde( 未包在 asyncio.to_thread(...) 内")
        assert not violations, "存在脱离线程池的 fetch_usda_wasde 调用（同步阻塞 event loop 风险）:\n  " + "\n  ".join(
            violations
        )

    def test_no_bare_fetch_usda_wasde_call_after_masking(self) -> None:
        """抹掉所有 asyncio.to_thread(...) 区间后，剩余代码不得再出现裸 fetch_usda_wasde( 调用。"""
        blanked = _fetch_external_blanked()
        masked = blanked
        for s, e in sorted(_to_thread_spans(blanked), reverse=True):
            masked = masked[:s] + " " * (e - s + 1) + masked[e + 1 :]
        assert "fetch_usda_wasde(" not in masked, (
            "抹掉 to_thread 包裹后仍发现裸 fetch_usda_wasde( 调用 —— "
            "存在同步调用未移入线程池（code-reviewer 修复进行中）"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. 行为契约（mock adapter，不触网）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestWasdeBehaviorContract:
    """mock fetch_usda_wasde 后验证 collector 行为：返回 FetchResult、线程池执行、异常计数。"""

    async def test_fetch_external_returns_fetch_result_with_empty_df(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        """adapter 返回空 DataFrame：_fetch_external 应返回 FetchResult 且不抛异常。

        契约（SILENT-ZERO-GUARD，base_collector.evaluate_fetch_success）：全新库 =
        首次抓取，0 写入 0 错误 → **判失败**并带 SILENT-ZERO-GUARD 文案 ——
        上游静默掉数据必须响亮，不能静默记成功。
        """
        calls = {"n": 0}

        def fake_fetch(**kwargs) -> pd.DataFrame:
            calls["n"] += 1
            return pd.DataFrame()  # empty

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", fake_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        result = await collector._fetch_external()

        assert isinstance(result, FetchResult), f"应返回 FetchResult，实际 {type(result)!r}"
        assert getattr(result, "source_name", "") == "wasde"
        # 全新 tmp 库 = 首次抓取：0 写入必须被 SILENT-ZERO-GUARD 判失败（不是成功）
        assert getattr(result, "success", True) is False, f"首次抓取 0 行应判失败: {result}"
        assert "SILENT-ZERO-GUARD" in (getattr(result, "error_message", "") or ""), (
            f"失败原因必须是 SILENT-ZERO-GUARD: {result}"
        )
        assert getattr(result, "rows_errors", -1) == 0, f"空数据不应产生 errors: {result}"
        # 10 商品 × 6 地区 = 60 次调用（完整遍历契约）
        assert calls["n"] == EXPECTED_COMBOS, f"应调用 {EXPECTED_COMBOS} 次，实际 {calls['n']} 次"

    async def test_fetch_external_mock_runs_off_event_loop(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """fetch_usda_wasde 必须在线程池执行：调用线程 ≠ 主线程，且 worker 内无 running event loop。

        若修复未落地（裸同步调用），mock 会在 event loop 线程上执行：
        - 线程名 == 主线程名；
        - asyncio.get_running_loop() 可成功（说明仍在 event loop 内）。
        两者任一成立即证明同步调用未移出 event loop（事故回归点）。
        """
        observed = {"thread_name": None, "loop_accessible": None, "calls": 0}

        def fake_fetch(**kwargs) -> pd.DataFrame:
            observed["calls"] += 1
            observed["thread_name"] = threading.current_thread().name
            try:
                asyncio.get_running_loop()
                observed["loop_accessible"] = True
            except RuntimeError:
                observed["loop_accessible"] = False
            return pd.DataFrame()

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", fake_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        result = await collector._fetch_external()

        # 管线完整跑通的证据：FetchResult 返回且失败原因是 SILENT-ZERO-GUARD（0 写入守卫），
        # 而不是异常或提前 return。线程/loop 断言才是本测试的主题。
        assert result is not None, "_fetch_external 应返回 FetchResult"
        assert "SILENT-ZERO-GUARD" in (getattr(result, "error_message", "") or ""), (
            f"全新库 0 写入应被 SILENT-ZERO-GUARD 判失败（管线完整跑通）: {result}"
        )
        assert observed["calls"] == EXPECTED_COMBOS
        assert observed["thread_name"] != threading.main_thread().name, (
            f"fetch_usda_wasde 在事件循环线程执行（{observed['thread_name']}）—— "
            "未使用 asyncio.to_thread（code-reviewer 修复后应通过）"
        )
        assert observed["loop_accessible"] is False, (
            "fetch_usda_wasde 执行期间存在 running event loop —— 同步调用仍在 event loop 内"
            "（code-reviewer 修复后应通过）"
        )

    async def test_fetch_external_adapter_exception_caught_as_errors(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        """adapter 抛异常：collector 必须捕获并计 rows_errors，不得向外抛（不中断 fetch-all）。"""
        import requests

        # 用真实 requests.RequestException 子类模拟网络错误，保持异常语义一致
        requests_exc = requests.RequestException

        calls = {"n": 0}

        def fake_fetch(**kwargs) -> pd.DataFrame:
            calls["n"] += 1
            raise requests_exc("Simulated USDA API failure")

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", fake_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        result = await collector._fetch_external()  # 不应抛出

        assert result is not None
        assert getattr(result, "success", True) is False, f"全部失败应 success=False: {result}"
        assert getattr(result, "rows_errors", 0) == EXPECTED_COMBOS, (
            f"60 组合全部失败应 rows_errors={EXPECTED_COMBOS}，实际 {getattr(result, 'rows_errors', 0)}"
        )
        assert calls["n"] == EXPECTED_COMBOS

    async def test_fetch_external_inserts_rows_from_mock_df(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """adapter 返回非空 DataFrame：数据应经 to_thread + 写入源 DB，rows_inserted 正确累计。"""

        def fake_fetch(commodity: str = "Corn", region: str | None = None, **kwargs) -> pd.DataFrame:
            # 每个 (commodity, region) 组合返回一行唯一记录，避免 UNIQUE 约束折叠 COUNT
            return pd.DataFrame(
                [
                    {
                        "date": "2026-08-12",
                        "commodity": commodity,
                        "region": region or "World",
                        "metric": "Production",
                        "value": 100.0,
                        "unit": "mmt",
                    }
                ]
            )

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", fake_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        result = await collector._fetch_external()

        assert result is not None
        assert getattr(result, "success", False) is True, f"插入路径不应失败: {result}"
        assert getattr(result, "rows_inserted", 0) == EXPECTED_COMBOS, (
            f"每组合插入 1 行，应 {EXPECTED_COMBOS} 行，实际 {getattr(result, 'rows_inserted', 0)}"
        )
        # 数据确实写入源 DB（tmp 文件可独立打开验证）
        db_path = str(tmp_path / "cattle_climate_test.db")
        conn = sqlite3.connect(db_path)
        try:
            count = conn.execute("SELECT COUNT(*) FROM wasde_data").fetchone()[0]
            assert count == EXPECTED_COMBOS, f"wasde_data 应有 {EXPECTED_COMBOS} 行，实际 {count}"
        finally:
            conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. 关键回归：event loop 响应性（心跳不卡死）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestWasdeEventLoopResponsiveness:
    """修复核心验证：慢速 WASDE 请求期间 event loop 必须保持响应。

    事故：同步 fetch_usda_wasde（requests.get + time.sleep 重试）在 event loop 内
    阻塞 → fetch-all 中其他源无法推进（interrupted 33/44）。

    验证方式：mock fetch_usda_wasde 首次调用 sleep 0.2s（模拟慢请求），同时跑一个
    每 0.05s 记一次的「心跳」协程。若修复生效（to_thread），慢请求在线程池执行，
    event loop 空闲 → 心跳在 0.2s 内至少 tick 2 次；若未修复（裸同步调用），
    _fetch_external 永不 yield，心跳 tick 数 ≈ 0 → 断言失败（事故回归点）。
    """

    async def test_event_loop_responsive_during_slow_wasde_fetch(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        calls = {"n": 0}

        def slow_fetch(**kwargs) -> pd.DataFrame:
            calls["n"] += 1
            if calls["n"] == 1:
                time.sleep(0.2)  # 模拟慢请求（requests.get + 重试）
            return pd.DataFrame()

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", slow_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        ticks = 0
        stop = False

        async def heartbeat() -> None:
            nonlocal ticks, stop
            while not stop:
                ticks += 1
                await asyncio.sleep(0.05)

        hb = asyncio.create_task(heartbeat())
        try:
            result = await collector._fetch_external()
        finally:
            stop = True
            await hb

        assert result is not None, "_fetch_external 应返回 FetchResult"
        assert "SILENT-ZERO-GUARD" in (getattr(result, "error_message", "") or ""), (
            f"全新库 0 写入应被 SILENT-ZERO-GUARD 判失败（管线完整跑通）: {result}"
        )
        assert calls["n"] == EXPECTED_COMBOS
        assert ticks >= 2, (
            f"慢速 WASDE 请求期间 event loop 被阻塞：心跳仅 {ticks} 次（期望 >= 2）。"
            "同步 fetch_usda_wasde 仍在 event loop 内裸跑（code-reviewer 修复后应通过）"
        )

    async def test_concurrent_sources_both_progress_during_wasde_fetch(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        """还原 fetch-all 并发场景：WASDE 慢请求期间，另一个源协程应能独立完成。

        事故：wasde 阻塞 event loop → 其他源（模拟为 sleep 0.3s 的协程）被拖慢/中断。
        修复后两者应并行推进，总耗时显著小于串行之和（0.2s + 0.3s）。
        """
        calls = {"n": 0}

        def slow_fetch(**kwargs) -> pd.DataFrame:
            calls["n"] += 1
            if calls["n"] == 1:
                time.sleep(0.2)
            return pd.DataFrame()

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", slow_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        async def other_source() -> float:
            t0 = time.monotonic()
            await asyncio.sleep(0.3)  # 模拟其他源的异步 IO
            return time.monotonic() - t0

        t_start = time.monotonic()
        wasde_task = asyncio.create_task(collector._fetch_external())
        other_task = asyncio.create_task(other_source())
        results = await asyncio.gather(wasde_task, other_task, return_exceptions=True)
        total = time.monotonic() - t_start

        assert not isinstance(results[0], BaseException), f"wasde fetch 抛异常: {results[0]!r}"
        assert not isinstance(results[1], BaseException), f"其他源协程抛异常: {results[1]!r}"
        assert calls["n"] == EXPECTED_COMBOS
        # 并行（0.2s wasde 慢调用 + 0.3s 其他源，重叠后总时长应 ≈ 0.3s）
        # 若未修复，wasde 同步阻塞 0.2s 再串行跑其他源 0.3s → 总耗时 ≥ 0.5s 且期间其他源被卡。
        assert total < 0.45, (
            f"wasde 慢请求拖慢其他源：总耗时 {total:.3f}s（期望并行 < 0.45s）—— "
            "event loop 被同步阻塞（code-reviewer 修复后应通过）"
        )
