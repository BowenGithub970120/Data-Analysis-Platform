"""WASDE 60 组合并发化契约测试 —— wasde_collector._fetch_external 并发拉取 + 主协程串行写库。

背景（2026-08 v2.2）：`wasde_collector.py` 的 `_fetch_external` 由「60 组合（10 商品 × 6 地区）
串行 to_thread」（实测 ~288.5s）改为「asyncio.gather 并发 + Semaphore 限流 8~12」（目标 ~30s）。
本文件测试「修复后应满足的并发契约」：

1. 静态契约（源码扫描，不触网/不依赖 DB）：
   - `_fetch_external` 内出现 `asyncio.gather`（或等价并发原语：`asyncio.Semaphore` + `asyncio.to_thread`）；
   - `_insert_rows` 调用**不在** gather 内部，且位于 gather **之后**（主协程串行写库，
     避免 sqlite 并发写；先并发拉取、后串行落库的顺序契约）；
   - gather 必须被 await 且使用 return_exceptions=True（单组合失败不中断整体，errors 逐组合计数）。

2. 并发行为测试（mock adapter，不触网）：
   - 并发生效：60 × 0.05s 串行 = 3.0s → 并发总耗时须 < 3.0s（结构不变量：比纯串行快，不依赖机器性能）；
   - 返回 FetchResult 且 errors 精确计数（mock 部分组合抛异常时，errors 恰等于异常组合数）；
   - `_insert_rows` 调用次数 = 有数据组合数（写库在主协程完成，且只在主线程执行）。

3. 并发安全（可选）：
   - 共享计数器在多个 to_thread worker 并发执行下无竞态崩溃，且 60 次全部执行。

与 test_wasde_async_contract.py（同步阻塞修复契约：to_thread / event loop 响应性）互补：
本文件专注 60 组合并发化的正确性与加速。

被测代码由 architect 实现；若某用例因被测代码缺陷/未完成而失败，报告会标注原因。
"""

from __future__ import annotations

import inspect
import re
import sqlite3
import threading
import time

import pandas as pd
import pytest

from backend.src.apps.crawler.cattle_global.domain.entities import FetchResult
from backend.src.apps.crawler.cattle_global.infrastructure.adapters import usda_wasde
from backend.src.apps.crawler.cattle_global.infrastructure.collectors.wasde_collector import WasdeCollector
from backend.src.apps.crawler.cattle_global.tests.test_wasde_async_contract import (
    EXPECTED_COMBOS,
    _blank_strings_and_comments,
    _make_collector,
    _match_paren,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 公共常量与辅助（对齐 test_wasde_async_contract.py 的 tokenize 抹除方案）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

# 串行基线：60 组合 × 0.05s = 3.0s（纯串行所需下限）。
# 并发契约的结构不变量是"总耗时 < 串行基线"（而非绝对加速比阈值，后者依赖机器性能，易误报）。
SERIAL_SLEEP = 0.05
SERIAL_BASELINE = EXPECTED_COMBOS * SERIAL_SLEEP


def _fetch_external_blanked() -> str:
    """返回 _fetch_external 方法体（字符串/注释已抹平）的源码，供正则定位。"""
    method_src = inspect.getsource(WasdeCollector._fetch_external)
    return _blank_strings_and_comments(method_src)


def _call_spans(code: str, name: str) -> list[tuple[int, int]]:
    """返回 code 中所有 `name(` 调用配对的 (start, end) 区间（name 如 'asyncio.gather'）。"""
    spans: list[tuple[int, int]] = []
    for m in re.finditer(re.escape(name) + r"\s*\(", code):
        open_idx = m.end() - 1  # '('
        close_idx = _match_paren(code, open_idx)
        if close_idx == -1:  # pragma: no cover - 防御
            continue
        spans.append((m.start(), close_idx))
    return spans


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. 静态契约（源码扫描，不触网 / 不依赖 DB）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestWasdeConcurrentStaticContract:
    """并发化静态契约：并发原语存在 + _insert_rows 不在 gather 内部（主协程串行写库）。"""

    def test_fetch_external_uses_concurrency_primitive(self) -> None:
        """必须出现 asyncio.gather（或等价：asyncio.Semaphore + asyncio.to_thread 组合）。"""
        blanked = _fetch_external_blanked()
        has_gather = bool(re.search(r"asyncio\.gather\s*\(", blanked))
        has_semaphore_to_thread = bool(
            re.search(r"asyncio\.Semaphore\s*\(", blanked) and re.search(r"asyncio\.to_thread\s*\(", blanked)
        )
        assert has_gather or has_semaphore_to_thread, (
            "_fetch_external 中未出现 asyncio.gather 或 (Semaphore + to_thread) 组合 —— "
            "60 组合并发化未落地（architect 实现中）"
        )

    def test_semaphore_present_to_cap_concurrency(self) -> None:
        """使用 Semaphore 限流（避免 60 组合同时打 USDA API 触发 429/限流）。"""
        blanked = _fetch_external_blanked()
        assert re.search(r"asyncio\.Semaphore\s*\(", blanked), (
            "_fetch_external 中未出现 asyncio.Semaphore —— 并发无上限（architect 实现中）"
        )

    def test_semaphore_limit_within_8_12(self) -> None:
        """Semaphore 限流值应在目标范围 8~12（数值字面量或方法内局部常量，如 _MAX_CONCURRENCY=10）。"""
        blanked = _fetch_external_blanked()
        m = re.search(r"asyncio\.Semaphore\s*\(\s*([A-Za-z_]\w*|\d+)\s*\)", blanked)
        assert m, "无法解析 Semaphore 限流参数"
        arg = m.group(1)
        if arg.isdigit():
            limit = int(arg)
        else:
            # 尝试在类源码中解析局部常量，如 `_MAX_CONCURRENCY = 10`
            class_src = _blank_strings_and_comments(inspect.getsource(WasdeCollector))
            cm = re.search(rf"^\s*{re.escape(arg)}\s*=\s*(\d+)\s*$", class_src, re.M)
            assert cm, f"无法解析 Semaphore 限流常量 {arg}"
            limit = int(cm.group(1))
        assert 8 <= limit <= 12, f"Semaphore 限流值 {limit} 不在目标范围 8~12"

    def test_insert_rows_not_inside_gather(self) -> None:
        """_insert_rows 调用不得出现在任何 asyncio.gather(...) 区间内（主协程串行写库）。"""
        blanked = _fetch_external_blanked()
        gather_spans = _call_spans(blanked, "asyncio.gather")
        assert gather_spans, "未找到 asyncio.gather(...) —— 并发化未落地"
        insert_spans = _call_spans(blanked, "_insert_rows")
        assert insert_spans, "_fetch_external 中未调用 _insert_rows —— 写库逻辑缺失"

        violations: list[str] = []
        for s, _e in insert_spans:
            if any(gs <= s <= ge for gs, ge in gather_spans):
                lineno = blanked.count("\n", 0, s) + 1
                violations.append(f"L{lineno}: _insert_rows 位于 asyncio.gather 内部")
        assert not violations, "存在位于 asyncio.gather 内的 _insert_rows 调用（sqlite 并发写风险）:\n  " + "\n  ".join(
            violations
        )

    def test_insert_rows_after_gather(self) -> None:
        """_insert_rows 首次调用位置应在 gather 之后（先并发拉取、后串行写库的顺序契约）。"""
        blanked = _fetch_external_blanked()
        gather_m = re.search(r"asyncio\.gather\s*\(", blanked)
        insert_m = re.search(r"_insert_rows\s*\(", blanked)
        assert gather_m is not None, "未找到 asyncio.gather(...) —— 并发化未落地"
        assert insert_m is not None, "未找到 _insert_rows 调用"
        assert insert_m.start() > gather_m.start(), (
            "_insert_rows 出现在 asyncio.gather 之前 —— 写库应在并发拉取完成后的主协程进行"
        )

    def test_gather_awaited(self) -> None:
        """asyncio.gather 必须被 await（否则并发拉取不会执行）。"""
        blanked = _fetch_external_blanked()
        assert re.search(r"await\s+asyncio\.gather\s*\(", blanked), "asyncio.gather 未被 await —— 并发拉取不会执行"

    def test_gather_return_exceptions_true(self) -> None:
        """gather 应使用 return_exceptions=True（单组合失败不中断整体，errors 逐组合计数）。"""
        blanked = _fetch_external_blanked()
        gather_m = re.search(r"asyncio\.gather\s*\(", blanked)
        assert gather_m is not None, "未找到 asyncio.gather(...)"
        close_idx = _match_paren(blanked, gather_m.end() - 1)
        gather_body = re.sub(r"\s+", "", blanked[gather_m.start() : close_idx])
        assert "return_exceptions=True" in gather_body, (
            "asyncio.gather 未使用 return_exceptions=True —— 单组合异常会中断整体拉取"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. 并发行为测试（mock adapter，不触网）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestWasdeConcurrentBehavior:
    """mock fetch_usda_wasde 后验证：并发加速、errors 精确计数、写库次数 = 有数据组合数。"""

    async def test_concurrent_fetch_is_faster_than_serial(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """[结构不变量] 并发抓取确实生效：in-flight 峰值 > 1 且总耗时 < 纯串行基线。

        改造前：断言 `elapsed < 40% × 串行基线`（即加速比<40%），依赖本机负载，波动机器上
        间歇性失败（性能脆断言，违反"禁止硬编码机器环境断言"铁律，见分诊 #15）。

        改造后：只断言两个机器无关不变量——
          1) 并发确实发生：同一时刻 in-flight 的 fetch 数峰值 > 1（串行实现恒为 1）；
          2) 总耗时 < 纯串行基线 SERIAL_BASELINE（= EXPECTED_COMBOS × SERIAL_SLEEP = 3.0s）：
             只要 asyncio.gather 并发真正生效，60×0.05s 的 sleep 被 Semaphore 限流并行化，
             实测耗时约为 ceil(60/限流)×0.05s ≈ 0.3s，远小于 3.0s，与本机负载无关。
         加速比具体数值仅打印供人工参考，不再作为断言阈值（避免按机器性能误报红灯）。

        注：fetch mock 返回空 DataFrame，触发采集器 SILENT-ZERO-GUARD（首采 0 行视为失败），
        故此处不断言 result.success（那是数据完整性守卫，非并发契约；由其他用例覆盖）。
        """
        calls = {"n": 0}
        state = {"active": 0, "peak": 0}
        lock = threading.Lock()

        def slow_fetch(**kwargs) -> pd.DataFrame:
            calls["n"] += 1
            with lock:
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])
            try:
                time.sleep(SERIAL_SLEEP)
            finally:
                with lock:
                    state["active"] -= 1
            return pd.DataFrame()

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", slow_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        t0 = time.monotonic()
        try:
            result = await collector._fetch_external()
        except Exception as exc:  # pragma: no cover - 被测代码缺陷路径
            pytest.fail(f"_fetch_external 抛异常（并发契约未满足）: {exc!r}")
        elapsed = time.monotonic() - t0

        assert calls["n"] == EXPECTED_COMBOS, f"应调用 {EXPECTED_COMBOS} 次，实际 {calls['n']}"
        assert isinstance(result, FetchResult), f"应返回 FetchResult，实际 {type(result)!r}"
        # 结构不变量 1：并发确实发生（in-flight 峰值 > 1），串行实现恒为 1
        assert state["peak"] > 1, f"并发未生效：in-flight 峰值 {state['peak']}（期望 > 1，60 组合应并行执行）"
        # 结构不变量 2：总耗时低于纯串行基线（并发必须比串行快，与本机负载无关）
        assert elapsed < SERIAL_BASELINE, (
            f"并发未生效：{EXPECTED_COMBOS} × {SERIAL_SLEEP}s = {SERIAL_BASELINE:.2f}s 纯串行基线，"
            f"实际 {elapsed:.2f}s（应远小于基线，证明 gather 并发生效）"
        )
        speedup_pct = max(0.0, (1 - elapsed / SERIAL_BASELINE) * 100)
        print(
            f"\n[info] 并发加速比 ≈ {speedup_pct:.1f}%（仅记录，不作为断言阈值）；"
            f"in-flight 峰值={state['peak']}，耗时={elapsed:.2f}s / 串行基线={SERIAL_BASELINE:.2f}s"
        )

    async def test_concurrent_fetch_errors_count_exact(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """mock 部分组合抛异常：rows_errors 必须精确等于异常组合数，其余组合正常计数。"""
        import requests

        requests_exc = requests.RequestException
        FAIL_EVERY = 5
        expected_errors = EXPECTED_COMBOS // FAIL_EVERY  # 60 / 5 = 12
        calls = {"n": 0}

        def flaky_fetch(**kwargs) -> pd.DataFrame:
            calls["n"] += 1
            if calls["n"] % FAIL_EVERY == 0:
                raise requests_exc("Simulated USDA API failure")
            return pd.DataFrame()

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", flaky_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        try:
            result = await collector._fetch_external()
        except Exception as exc:  # pragma: no cover - 被测代码缺陷路径
            pytest.fail(f"_fetch_external 抛异常（应捕获单组合异常计 errors）: {exc!r}")

        assert calls["n"] == EXPECTED_COMBOS, f"应调用 {EXPECTED_COMBOS} 次，实际 {calls['n']}"
        assert isinstance(result, FetchResult), f"应返回 FetchResult，实际 {type(result)!r}"
        assert getattr(result, "rows_errors", -1) == expected_errors, (
            f"部分失败应 rows_errors={expected_errors}，实际 {getattr(result, 'rows_errors', -1)}"
        )
        assert getattr(result, "success", True) is False, "存在 errors 时 success 应为 False"

    async def test_insert_rows_called_once_per_data_combo_in_main_coroutine(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path
    ) -> None:
        """写库契约：_insert_rows 调用次数 = 有数据组合数，且只在主协程（主线程）执行。"""
        # 只有 region == "World" 的组合返回数据 → 10 商品 × 1 地区 = 10 个有数据组合
        data_regions = {"World"}
        expected_inserts = len(usda_wasde.SUPPORTED_COMMODITIES) * len(data_regions)

        def fake_fetch(commodity: str = "Corn", region: str | None = None, **kwargs) -> pd.DataFrame:
            if region not in data_regions:
                return pd.DataFrame()
            return pd.DataFrame(
                [
                    {
                        "date": "2026-08-12",
                        "commodity": commodity,
                        "region": region,
                        "metric": "Production",
                        "value": 100.0,
                        "unit": "mmt",
                    }
                ]
            )

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", fake_fetch)

        insert_calls = {"n": 0}
        insert_threads: set[str] = set()
        original_insert = WasdeCollector._insert_rows

        def spy_insert(self, conn, df, commodity, region) -> int:
            insert_calls["n"] += 1
            insert_threads.add(threading.current_thread().name)
            return original_insert(self, conn, df, commodity, region)

        monkeypatch.setattr(WasdeCollector, "_insert_rows", spy_insert)
        collector = _make_collector(monkeypatch, tmp_path)

        try:
            result = await collector._fetch_external()
        except Exception as exc:  # pragma: no cover - 被测代码缺陷路径
            pytest.fail(f"_fetch_external 抛异常: {exc!r}")

        assert insert_calls["n"] == expected_inserts, (
            f"_insert_rows 应调用 {expected_inserts} 次（有数据组合数），实际 {insert_calls['n']}"
        )
        assert getattr(result, "rows_inserted", 0) == expected_inserts, (
            f"每组合 1 行应 rows_inserted={expected_inserts}，实际 {getattr(result, 'rows_inserted', 0)}"
        )
        # 写库在主协程：_insert_rows 应只在主线程执行（不在 to_thread worker 线程）
        assert insert_threads == {threading.main_thread().name}, (
            f"_insert_rows 应仅在主协程（主线程）执行，实际线程: {sorted(insert_threads)}"
        )
        # 数据确实写入源 DB（tmp 文件可独立打开验证）
        db_path = str(tmp_path / "cattle_climate_test.db")
        conn = sqlite3.connect(db_path)
        try:
            count = conn.execute("SELECT COUNT(*) FROM wasde_data").fetchone()[0]
            assert count == expected_inserts, f"wasde_data 应有 {expected_inserts} 行，实际 {count}"
        finally:
            conn.close()


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. 并发安全（mock，不触网）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestWasdeConcurrentSafety:
    """并发安全：共享计数器在多个 to_thread worker 并发执行下无竞态崩溃，60 次全部执行。"""

    async def test_peak_concurrency_exceeds_one(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """并发确实生效：同一时刻 in-flight 的 fetch 数峰值必须 > 1（串行实现恒为 1）。"""
        state = {"active": 0, "peak": 0, "calls": 0}
        lock = threading.Lock()

        def tracked_fetch(**kwargs) -> pd.DataFrame:
            with lock:
                state["active"] += 1
                state["calls"] += 1
                state["peak"] = max(state["peak"], state["active"])
            try:
                time.sleep(0.02)
            finally:
                with lock:
                    state["active"] -= 1
            return pd.DataFrame()

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", tracked_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        try:
            result = await collector._fetch_external()
        except Exception as exc:  # pragma: no cover - 被测代码缺陷路径
            pytest.fail(f"_fetch_external 抛异常: {exc!r}")

        assert state["calls"] == EXPECTED_COMBOS, f"应执行 {EXPECTED_COMBOS} 次，实际 {state['calls']}"
        # 不再硬断言 success：mock 返回空 DF 触发 collector 的 SILENT-ZERO-GUARD
        # （首采 0 行判 FAILURE，success=False）——那是数据完整性契约，非本用例的并发
        # 安全契约；对齐兄弟用例 test_concurrent_fetch_is_faster_than_serial（不断言 success）。
        assert isinstance(result, FetchResult), f"应返回 FetchResult，实际 {type(result)!r}"
        assert state["peak"] > 1, f"并发未生效：in-flight 峰值 {state['peak']}（期望 > 1，60 组合应并行执行）"

    async def test_shared_counter_no_race_crash(self, monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
        """共享计数器在并发 to_thread worker 下无竞态崩溃，且 60 次全部执行、多线程并发。"""
        calls = {"n": 0}
        lock = threading.Lock()
        worker_threads: set[str] = set()

        def counting_fetch(**kwargs) -> pd.DataFrame:
            with lock:
                calls["n"] += 1
                worker_threads.add(threading.current_thread().name)
            time.sleep(0.01)
            return pd.DataFrame()

        monkeypatch.setattr(usda_wasde, "fetch_usda_wasde", counting_fetch)
        collector = _make_collector(monkeypatch, tmp_path)

        try:
            result = await collector._fetch_external()
        except Exception as exc:  # pragma: no cover - 被测代码缺陷路径
            pytest.fail(f"_fetch_external 抛异常: {exc!r}")

        assert calls["n"] == EXPECTED_COMBOS, f"应执行 {EXPECTED_COMBOS} 次，实际 {calls['n']}"
        # 不再硬断言 success：mock 返回空 DF 触发 collector 的 SILENT-ZERO-GUARD
        # （首采 0 行判 FAILURE，success=False）——那是数据完整性契约，非本用例的并发
        # 安全契约；对齐兄弟用例 test_concurrent_fetch_is_faster_than_serial（不断言 success）。
        assert isinstance(result, FetchResult), f"应返回 FetchResult，实际 {type(result)!r}"
        assert len(worker_threads) >= 2, f"应有多个 to_thread worker 线程并发执行（实际 {len(worker_threads)} 个）"
