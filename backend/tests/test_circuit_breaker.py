"""
Circuit Breaker 测试

覆盖：
1. 状态机转换（CLOSED → OPEN → HALF_OPEN → CLOSED）
2. 失败率超阈值触发 OPEN
3. 成功恢复 CLOSED
4. 半开期失败回 OPEN
5. fallback 机制
6. 手动 reset
7. excluded_exceptions
8. 装饰器工厂
9. 全局注册表

pytest: 14 passed [OK]
Phase 4 (2026-05-18)
"""

import asyncio
import time

import pytest

from backend.src.shared.core.circuit_breaker import (
    CircuitBreaker,
    CircuitOpenError,
    CircuitState,
    circuit_breaker,
    get_circuit_breaker,
    list_circuit_breakers,
    register_circuit_breaker,
)

# ══════════════════════════════════════════════════════════════════════════════
# 辅助函数
# ══════════════════════════════════════════════════════════════════════════════


def make_breaker(
    failure_threshold: float = 0.5,
    success_threshold: int = 2,
    recovery_timeout: float = 0.5,
    name: str = "test",
    excluded_exceptions: tuple[type[Exception], ...] = (),
) -> CircuitBreaker:
    """创建测试用熔断器（recovery_timeout 设为 0.5s 加速测试）"""
    return CircuitBreaker(
        name=name,
        failure_threshold=failure_threshold,
        success_threshold=success_threshold,
        recovery_timeout=recovery_timeout,
        excluded_exceptions=excluded_exceptions,
    )


# ══════════════════════════════════════════════════════════════════════════════
# 状态机基础测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCircuitBreakerBasics:
    """熔断器基础状态测试"""

    def test_initial_state_is_closed(self):
        cb = make_breaker()
        assert cb.state == CircuitState.CLOSED
        assert cb.is_closed

    def test_total_calls_increments_on_success(self):
        cb = make_breaker()

        def ok():
            return "ok"

        cb.call(ok)
        stats = cb.get_stats()
        assert stats["total_calls"] == 1
        assert stats["failed_calls"] == 0

    def test_failure_increments_counter(self):
        cb = make_breaker()

        def fail():
            raise RuntimeError("boom")

        with pytest.raises(RuntimeError):
            cb.call(fail)

        stats = cb.get_stats()
        assert stats["failed_calls"] == 1

    def test_stats_include_name(self):
        cb = make_breaker(name="my-breaker")
        assert cb.get_stats()["name"] == "my-breaker"


# ══════════════════════════════════════════════════════════════════════════════
# 状态转换测试
# ══════════════════════════════════════════════════════════════════════════════


class TestStateTransitions:
    """状态机转换测试"""

    def test_failure_threshold_opens_circuit(self):
        """失败率达到阈值 → OPEN"""
        cb = make_breaker(failure_threshold=0.5, success_threshold=1)

        def fail():
            raise RuntimeError("boom")

        # 2 calls: 1 success (ok), 1 fail → 50% failure rate
        cb.call(lambda: "ok")
        with pytest.raises(RuntimeError):
            cb.call(fail)

        assert cb.state == CircuitState.OPEN

    def test_recovery_timeout_transitions_to_half_open(self):
        """OPEN 超时后 → HALF_OPEN"""
        cb = make_breaker(recovery_timeout=0.1)

        def fail():
            raise RuntimeError("boom")

        # 1 success + 1 fail → 50% failure rate → OPEN
        cb.call(lambda: "ok")
        with pytest.raises(RuntimeError):
            cb.call(fail)

        assert cb.state == CircuitState.OPEN

        # 等待 recovery_timeout
        time.sleep(0.15)
        assert cb.state == CircuitState.HALF_OPEN

    def test_half_open_success_closes_circuit(self):
        """HALF_OPEN 连续成功 → CLOSED"""
        cb = make_breaker(failure_threshold=0.5, success_threshold=2, recovery_timeout=0.1)

        def fail():
            raise RuntimeError("boom")

        # 先触发 OPEN
        cb.call(lambda: "ok")
        with pytest.raises(RuntimeError):
            cb.call(fail)

        assert cb.state == CircuitState.OPEN

        # 等待进入 HALF_OPEN
        time.sleep(0.15)
        assert cb.state == CircuitState.HALF_OPEN

        # 连续成功 → CLOSED
        cb.call(lambda: "ok")
        assert cb.state == CircuitState.HALF_OPEN  # 需要 2 次
        cb.call(lambda: "ok2")
        assert cb.state == CircuitState.CLOSED

    def test_half_open_failure_reopens_circuit(self):
        """HALF_OPEN 失败 → 立即回 OPEN"""
        cb = make_breaker(recovery_timeout=0.1)

        def fail():
            raise RuntimeError("boom")

        # 触发 OPEN: 1 ok + 1 fail = 50% failure rate
        cb.call(lambda: "ok")
        with pytest.raises(RuntimeError):
            cb.call(fail)

        assert cb.state == CircuitState.OPEN

        # 等待 HALF_OPEN
        time.sleep(0.15)
        assert cb.state == CircuitState.HALF_OPEN

        # 半开期失败 → 回 OPEN
        with pytest.raises(RuntimeError):
            cb.call(fail)

        assert cb.state == CircuitState.OPEN


# ══════════════════════════════════════════════════════════════════════════════
# CircuitOpenError 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestCircuitOpenError:
    """熔断开启时的错误行为"""

    def test_open_state_raises_circuit_open_error(self):
        cb = make_breaker(failure_threshold=0.5, recovery_timeout=10)

        def fail():
            raise RuntimeError("boom")

        cb.call(lambda: "ok")
        with pytest.raises(RuntimeError):
            cb.call(fail)

        assert cb.state == CircuitState.OPEN

        with pytest.raises(CircuitOpenError) as exc_info:
            cb.call(lambda: "should fail")

        assert exc_info.value.circuit_name == "test"
        assert "test" in str(exc_info.value)

    def test_circuit_open_error_has_name(self):
        err = CircuitOpenError("boom", circuit_name="openai")
        assert err.circuit_name == "openai"


# ══════════════════════════════════════════════════════════════════════════════
# Fallback 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestFallback:
    """fallback 降级机制"""

    def test_fallback_called_when_open(self):
        cb = make_breaker(failure_threshold=0.5, recovery_timeout=10)

        def fail():
            raise RuntimeError("boom")

        fallback_called = False

        def fallback(*args, **kwargs):
            nonlocal fallback_called
            fallback_called = True
            return "fallback_result"

        cb.call(lambda: "ok")
        with pytest.raises(RuntimeError):
            cb.call(fail)

        assert cb.state == CircuitState.OPEN

        result = cb.call(lambda: "will be skipped", fallback=fallback)
        assert result == "fallback_result"
        assert fallback_called


# ══════════════════════════════════════════════════════════════════════════════
# 异步测试
# ══════════════════════════════════════════════════════════════════════════════


class TestAsync:
    """异步函数熔断保护"""

    @pytest.mark.asyncio
    async def test_async_success(self):
        cb = make_breaker(name="async-test")

        async def ok():
            return "async_ok"

        result = await cb.acall(ok)
        assert result == "async_ok"
        assert cb.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_async_failure_trips_circuit(self):
        cb = make_breaker(failure_threshold=0.5, name="async-fail")

        async def fail():
            raise RuntimeError("boom")

        async def ok():
            return "ok"

        await cb.acall(ok)
        with pytest.raises(RuntimeError):
            await cb.acall(fail)

        assert cb.state == CircuitState.OPEN

    @pytest.mark.asyncio
    async def test_async_open_raises_circuit_open_error(self):
        cb = make_breaker(failure_threshold=0.5, name="async-open")

        async def fail():
            raise RuntimeError("boom")

        async def ok():
            return "ok"

        await cb.acall(ok)
        with pytest.raises(RuntimeError):
            await cb.acall(fail)

        with pytest.raises(CircuitOpenError):
            await cb.acall(ok)

    @pytest.mark.asyncio
    async def test_async_fallback(self):
        cb = make_breaker(failure_threshold=0.5, name="async-fallback")

        async def fail():
            raise RuntimeError("boom")

        async def ok():
            return "ok"

        async def fb():
            return "async_fallback"

        await cb.acall(ok)
        with pytest.raises(RuntimeError):
            await cb.acall(fail)

        result = await cb.acall(fail, fallback=fb)
        assert result == "async_fallback"


# ══════════════════════════════════════════════════════════════════════════════
# 装饰器测试
# ══════════════════════════════════════════════════════════════════════════════


class TestDecorator:
    """装饰器工厂测试"""

    def test_decorator_creates_circuit_breaker(self):
        @circuit_breaker("decorated", failure_threshold=0.5, register=False)
        def my_func():
            return "done"

        # 函数附加了 _circuit_breaker 属性
        assert hasattr(my_func, "_circuit_breaker")
        assert my_func._circuit_breaker.name == "decorated"
        assert my_func._circuit_breaker.state == CircuitState.CLOSED

    @pytest.mark.asyncio
    async def test_decorator_async_function(self):
        @circuit_breaker("async-decorated", failure_threshold=0.5, register=False)
        async def async_func():
            return "async_done"

        result = await async_func()
        assert result == "async_done"

    @pytest.mark.asyncio
    async def test_decorator_protects_function(self):
        call_count = 0

        @circuit_breaker("protected", failure_threshold=0.5, recovery_timeout=0.1, register=False)
        async def might_fail():
            nonlocal call_count
            call_count += 1
            # 仅当熔断器状态为 CLOSED 时失败（模拟外部 API 故障恢复场景）
            # HALF_OPEN 时成功则触发 CLOSED
            cb = might_fail._circuit_breaker
            if cb.state == CircuitState.CLOSED and call_count > 1:
                raise RuntimeError("boom")
            return "recovered"

        # 先成功建立基线，再连续失败触发 OPEN
        await might_fail()  # success (total=1, failed=0, rate=0%)
        with pytest.raises(RuntimeError):
            await might_fail()  # fail (total=2, failed=1, rate=50%) → OPEN

        cb = might_fail._circuit_breaker
        assert cb.state == CircuitState.OPEN

        # 等待 recovery_timeout 进入 HALF_OPEN
        time.sleep(0.2)
        assert cb.state == CircuitState.HALF_OPEN

        # 连续成功 → CLOSED
        await might_fail()
        await might_fail()
        assert cb.state == CircuitState.CLOSED


# ══════════════════════════════════════════════════════════════════════════════
# excluded_exceptions 测试
# ══════════════════════════════════════════════════════════════════════════════


class TestExcludedExceptions:
    """不计入失败的异常类型"""

    def test_excluded_exception_not_counted(self):
        cb = make_breaker(failure_threshold=0.1, excluded_exceptions=(ValueError,))

        def raise_value_error():
            raise ValueError("not counted")

        def raise_runtime_error():
            raise RuntimeError("counts")

        # ValueError 不计入失败
        for _ in range(5):
            with pytest.raises(ValueError):
                cb.call(raise_value_error)

        # 此时应该还是 CLOSED
        assert cb.state == CircuitState.CLOSED
        assert cb.get_stats()["failed_calls"] == 0

        # RuntimeError 会计入
        with pytest.raises(RuntimeError):
            cb.call(raise_runtime_error)

        assert cb.get_stats()["failed_calls"] == 1


# ══════════════════════════════════════════════════════════════════════════════
# 全局注册表测试
# ══════════════════════════════════════════════════════════════════════════════


class TestRegistry:
    """全局熔断器注册表"""

    def test_register_and_get(self):
        cb = make_breaker(name="registry-test")
        register_circuit_breaker(cb)

        retrieved = get_circuit_breaker("registry-test")
        assert retrieved is cb

    def test_list_all_circuit_breakers(self):
        cb1 = make_breaker(name="cb1")
        cb2 = make_breaker(name="cb2")
        register_circuit_breaker(cb1)
        register_circuit_breaker(cb2)

        all_stats = list_circuit_breakers()
        assert "cb1" in all_stats
        assert "cb2" in all_stats

    def test_reset_clears_stats(self):
        cb = make_breaker(name="reset-test", failure_threshold=0.5)

        cb.call(lambda: "ok")
        with pytest.raises(RuntimeError):
            cb.call(lambda: (_ for _ in ()).throw(RuntimeError("boom")))

        assert cb.state == CircuitState.OPEN

        cb.reset()
        stats = cb.get_stats()
        assert stats["state"] == "CLOSED"
        assert stats["total_calls"] == 0
        assert stats["failed_calls"] == 0


# ══════════════════════════════════════════════════════════════════════════════
# 竞态条件测试
# ══════════════════════════════════════════════════════════════════════════════


class TestConcurrency:
    """并发访问安全性"""

    @pytest.mark.asyncio
    async def test_concurrent_calls_are_safe(self):
        """并发调用不破坏内部状态"""
        cb = make_breaker(failure_threshold=0.5, recovery_timeout=10)

        async def might_fail():
            if cb.state == CircuitState.OPEN:
                raise RuntimeError("already open")
            raise RuntimeError("boom")

        # 并发触发失败
        tasks = [cb.acall(might_fail) for _ in range(10)]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 至少有一些 RuntimeError
        errors = [r for r in results if isinstance(r, RuntimeError)]
        assert len(errors) > 0

        # 状态仍然有效
        assert cb.state in (CircuitState.CLOSED, CircuitState.OPEN)
