"""
测试 backend.src.shared.core.middleware.rate_limit — 令牌桶限流器
"""

from __future__ import annotations

import time
from unittest.mock import MagicMock

import pytest

from backend.src.shared.core.middleware.rate_limit import (
    RateLimitMiddleware,
    RedisRateLimiter,
    TokenBucket,
    TokenBucketRateLimiter,
    check_rate_limit,
    create_rate_limiter,
    get_global_limiter,
    get_login_key,
    get_login_limiter,
    get_remote_address,
    get_token_key,
    get_user_id,
    login_rate_limit_dependency,
    rate_limit_dependency,
)

# ── TokenBucket 基础测试 ────────────────────────────────────────


class TestTokenBucket:
    def test_create_bucket(self):
        b = TokenBucket(tokens=10.0, last_update=100.0, rate=5.0, burst=20)
        assert b.tokens == 10.0
        assert b.last_update == 100.0
        assert b.rate == 5.0
        assert b.burst == 20


# ── TokenBucketRateLimiter 核心测试 ─────────────────────────────


class TestTokenBucketRateLimiter:
    @pytest.fixture
    def limiter(self):
        lim = TokenBucketRateLimiter(rate=10.0, burst=20, ttl=60, cleanup_interval=999)
        yield lim
        lim.stop()

    def test_init_defaults(self):
        lim = TokenBucketRateLimiter()
        assert lim.rate == 100
        assert lim.burst == 200
        assert lim.ttl == 300
        assert lim.max_entries == 10000
        lim.stop()

    def test_init_custom(self):
        lim = TokenBucketRateLimiter(rate=50, burst=100, ttl=120, max_entries=500)
        assert lim.rate == 50
        assert lim.burst == 100
        assert lim.ttl == 120
        lim.stop()

    # ── allow() ────────────────────────────────────

    def test_allow_first_request(self, limiter):
        """首次请求应该允许通过，并消耗令牌"""
        assert limiter.allow("key1") is True

    def test_allow_exhaust_burst(self, limiter):
        """耗尽突发容量后拒绝"""
        for _ in range(20):
            assert limiter.allow("key2") is True
        assert limiter.allow("key2") is False

    def test_allow_token_regen_over_time(self, limiter):
        """令牌随时间恢复"""
        # 耗尽
        for _ in range(20):
            limiter.allow("key3")
        assert limiter.allow("key3") is False

        # 等待足够时间让令牌恢复
        time.sleep(0.15)  # 10/s rate → 1.5 tokens in 0.15s
        assert limiter.allow("key3") is True

    def test_allow_different_keys_independent(self, limiter):
        """不同 key 独立限流"""
        for _ in range(20):
            limiter.allow("keyA")
        assert limiter.allow("keyA") is False
        assert limiter.allow("keyB") is True

    def test_allow_tokens_exceed_burst_capped(self, limiter):
        """令牌数不应超过 burst 桶容量"""
        limiter.allow("keyC")  # consume 1
        time.sleep(3.0)  # 30 tokens generated, but capped at burst=20
        remaining, _ = limiter.get_remaining("keyC")
        assert remaining <= limiter.burst

    def test_allow_multiple_tokens(self, limiter):
        """消耗多个令牌"""
        assert limiter.allow("keyM", tokens=5) is True
        remaining, _ = limiter.get_remaining("keyM")
        assert remaining == 15

    # ── get_remaining() ────────────────────────────

    def test_get_remaining_new_key(self, limiter):
        remaining, wait = limiter.get_remaining("new_key")
        assert remaining == 20
        assert wait == 0.0

    def test_get_remaining_after_consumption(self, limiter):
        limiter.allow("keyR")
        remaining, _ = limiter.get_remaining("keyR")
        assert remaining == 19

    def test_get_remaining_wait_time(self, limiter):
        """耗尽后 wait_time > 0"""
        for _ in range(20):
            limiter.allow("keyW")
        remaining, wait = limiter.get_remaining("keyW")
        assert remaining == 0
        assert wait > 0

    # ── cleanup() ──────────────────────────────────

    def test_cleanup_stale_entries(self, limiter):
        """过期记录应被清理"""
        limiter.allow("stale_key")
        # 修改 last_update 模拟过期
        with limiter._lock:
            limiter._buckets["stale_key"].last_update = 0  # epoch
            limiter._buckets["stale_key"].tokens = -1
        limiter.cleanup()
        assert "stale_key" not in limiter._buckets

    def test_cleanup_keeps_active(self, limiter):
        """活跃记录不被清理"""
        limiter.allow("active_key")
        limiter.cleanup()
        assert "active_key" in limiter._buckets

    # ── max_entries ────────────────────────────────

    def test_max_entries_eviction(self):
        """超过最大记录数时移除最旧的"""
        lim = TokenBucketRateLimiter(rate=100, burst=5, ttl=999, max_entries=3)
        lim.allow("A")
        lim.allow("B")
        lim.allow("C")
        # 现在 3 个记录已满
        assert len(lim._buckets) == 3
        lim.allow("D")  # 应驱逐最旧的 A
        assert len(lim._buckets) == 3
        assert "A" not in lim._buckets
        lim.stop()

    # ── reset() ────────────────────────────────────

    def test_reset_key(self, limiter):
        limiter.allow("reset_key")
        assert "reset_key" in limiter._buckets
        limiter.reset("reset_key")
        assert "reset_key" not in limiter._buckets

    def test_reset_nonexistent_key(self, limiter):
        limiter.reset("no_such_key")  # 不抛异常

    # ── stop() ────────────────────────────────────

    def test_stop_cleanup_thread(self):
        lim = TokenBucketRateLimiter(rate=10, burst=20, cleanup_interval=1)
        assert lim._cleanup_thread.is_alive()
        lim.stop()
        # 线程应该已停止
        lim._cleanup_thread.join(timeout=3)
        assert not lim._cleanup_thread.is_alive()


# ── 键函数测试 ──────────────────────────────────────


class TestKeyFunctions:
    def test_get_remote_address_x_forwarded_for(self):
        request = MagicMock()
        request.headers = {"X-Forwarded-For": "10.0.0.1, 192.168.1.1"}
        assert get_remote_address(request) == "10.0.0.1"

    def test_get_remote_address_x_real_ip(self):
        request = MagicMock()
        request.headers = {"X-Real-IP": "10.0.0.2"}
        assert get_remote_address(request) == "10.0.0.2"

    def test_get_remote_address_x_real_ip_priority_over_forwarded(self):
        """X-Forwarded-For 优先于 X-Real-IP"""
        request = MagicMock()
        request.headers = {"X-Forwarded-For": "10.0.0.1", "X-Real-IP": "10.0.0.2"}
        assert get_remote_address(request) == "10.0.0.1"

    def test_get_remote_address_client_host(self):
        request = MagicMock()
        request.headers = {}
        request.client.host = "127.0.0.1"
        assert get_remote_address(request) == "127.0.0.1"

    def test_get_remote_address_unknown(self):
        request = MagicMock()
        request.headers = {}
        request.client = None
        assert get_remote_address(request) == "unknown"

    def test_get_user_id_from_state(self):
        request = MagicMock()
        request.state.user_id = "user-123"
        assert get_user_id(request) == "user-123"

    def test_get_user_id_fallback_to_ip(self):
        request = MagicMock()
        request.headers = {"X-Real-IP": "10.0.0.5"}
        # 无 user_id 属性
        del request.state.user_id
        assert get_user_id(request) == "10.0.0.5"

    def test_get_token_key_bearer(self):
        request = MagicMock()
        request.headers = {"Authorization": "Bearer abcdef1234567890xyz"}
        assert get_token_key(request) == "token:abcdef1234567890"

    def test_get_token_key_anon(self):
        request = MagicMock()
        request.headers = {"Authorization": "Basic xxx"}
        request.client.host = "10.0.0.3"
        assert get_token_key(request) == "anon:10.0.0.3"

    def test_get_login_key(self):
        request = MagicMock()
        request.headers = {"X-Forwarded-For": "1.2.3.4", "User-Agent": "Chrome/100"}
        key = get_login_key(request)
        assert key.startswith("login:1.2.3.4:")
        # 确保包含 UA 哈希
        assert len(key.split(":")) == 3


# ── RateLimitMiddleware 测试 ────────────────────────


class TestRateLimitMiddleware:
    @pytest.fixture
    def limiter(self):
        return TokenBucketRateLimiter(rate=10, burst=2, ttl=60, cleanup_interval=999)

    @pytest.fixture
    def middleware(self, limiter):
        return RateLimitMiddleware(app=None, limiter=limiter)

    @staticmethod
    def _build_scope(ip: str) -> dict:
        return {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"x-real-ip", ip.encode())],
            "client": (ip, 12345),
            "query_string": b"",
        }

    @staticmethod
    async def _collect_response(send):
        """收集 ASGI 响应，输出 (status_code, headers_dict)"""

        async def wrapper(message):
            wrapper.status_code = message.get("status", 500)
            wrapper.headers = {h[0].decode().lower(): h[1].decode() for h in message.get("headers", [])}

        wrapper.status_code = 500
        wrapper.headers = {}
        return wrapper

    @pytest.mark.asyncio
    async def test_middleware_allows(self, middleware, limiter):
        scope = self._build_scope("10.0.0.1")
        receive_called = {"n": 0}

        async def receive():
            receive_called["n"] += 1
            return {"type": "http.request", "body": b"", "more_body": False}

        async def downstream_app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        captured = {}

        async def send(message):
            if message["type"] == "http.response.start":
                captured["status"] = message["status"]
                captured["headers"] = {h[0].decode().lower(): h[1].decode() for h in message.get("headers", [])}

        middleware.app = downstream_app
        await middleware(scope, receive, send)
        assert captured["status"] == 200
        assert "x-ratelimit-limit" in captured["headers"]
        limiter.stop()

    @pytest.mark.asyncio
    async def test_middleware_blocks_after_burst(self, middleware, limiter):
        scope = self._build_scope("10.0.0.2")
        receive_called = {"n": 0}

        async def receive():
            receive_called["n"] += 1
            return {"type": "http.request", "body": b"", "more_body": False}

        async def downstream_app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        captured_responses = []

        async def send(message):
            if message["type"] == "http.response.start":
                captured_responses.append(
                    {
                        "status": message["status"],
                        "headers": {h[0].decode().lower(): h[1].decode() for h in message.get("headers", [])},
                    }
                )

        middleware.app = downstream_app
        # burst=2 → 前两次通过，第三次 429
        for _ in range(2):
            await middleware(scope, receive, send)
        await middleware(scope, receive, send)
        assert captured_responses[-1]["status"] == 429
        assert "retry-after" in captured_responses[-1]["headers"]
        limiter.stop()

    @pytest.mark.asyncio
    async def test_middleware_custom_key_func(self):
        def custom_key(request):
            return "fixed-key"

        lim = TokenBucketRateLimiter(rate=10, burst=1, cleanup_interval=999)
        mw = RateLimitMiddleware(app=None, limiter=lim, key_func=custom_key)

        scope = self._build_scope("10.0.0.3")

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def downstream_app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": b""})

        captured_responses = []

        async def send(message):
            if message["type"] == "http.response.start":
                captured_responses.append(message["status"])

        mw.app = downstream_app
        await mw(scope, receive, send)
        await mw(scope, receive, send)
        # burst=1, fixed-key 模式下第一次 200，第二次 429
        assert captured_responses[0] == 200
        assert captured_responses[1] == 429
        lim.stop()


# ── 依赖注入测试 ────────────────────────────────────


class TestRateLimitDependency:
    @pytest.mark.asyncio
    async def test_dependency_allows(self):
        dep = rate_limit_dependency(rate=100, burst=10)
        request = MagicMock()
        request.headers = {"X-Real-IP": "10.0.0.1"}
        result = await dep(request)
        assert result is request

    @pytest.mark.asyncio
    async def test_dependency_blocks(self):
        dep = rate_limit_dependency(rate=100, burst=2)
        request = MagicMock()
        request.headers = {"X-Real-IP": "10.0.0.2"}

        for _ in range(2):
            await dep(request)
        response = await dep(request)
        assert response.status_code == 429

    @pytest.mark.asyncio
    async def test_dependency_injects_state(self):
        dep = rate_limit_dependency(rate=100, burst=10)
        request = MagicMock()
        request.headers = {"X-Real-IP": "10.0.0.3"}
        await dep(request)
        assert request.state.rate_limit_remaining == 9
        assert request.state.rate_limit_wait >= 0

    def test_login_rate_limit_dependency_creates(self):
        dep = login_rate_limit_dependency()
        assert dep is not None
        assert callable(dep)


# ── 便捷函数测试 ────────────────────────────────────


class TestConvenienceFunctions:
    def test_get_global_limiter(self):
        limiter = get_global_limiter()
        assert isinstance(limiter, TokenBucketRateLimiter)
        assert limiter.rate == 100

    def test_get_login_limiter(self):
        limiter = get_login_limiter()
        assert isinstance(limiter, TokenBucketRateLimiter)
        assert limiter.rate == 5
        assert limiter.burst == 10

    def test_check_rate_limit_allowed(self):
        allowed, remaining = check_rate_limit("test_key")
        assert allowed is True
        assert remaining >= 0

    def test_check_rate_limit_custom_limiter(self):
        custom = TokenBucketRateLimiter(rate=100, burst=2, cleanup_interval=999)
        allowed, _ = check_rate_limit("ck", limiter=custom)
        assert allowed is True
        custom.stop()


# ── RedisRateLimiter 降级测试 ──────────────────────────────


class TestRedisRateLimiter:
    """测试 RedisRateLimiter 在 Redis 不可用时的内存降级行为"""

    @pytest.fixture
    def redis_limiter(self):
        """指向不可达 Redis 的限流器（强制降级到内存模式）"""
        rl = RedisRateLimiter(rate=10, burst=5, ttl=60, redis_url="redis://127.0.0.1:16379")
        yield rl
        rl.stop()

    # ── 初始化 ────────────────────────────────────

    def test_init_attributes(self, redis_limiter):
        """burst/rate/ttl 属性可正常访问"""
        assert redis_limiter.burst == 5
        assert redis_limiter.rate == 10
        assert redis_limiter.ttl == 60

    def test_init_fallback_created(self, redis_limiter):
        """降级用的内存 fallback 已创建"""
        assert redis_limiter._fallback is not None
        assert isinstance(redis_limiter._fallback, TokenBucketRateLimiter)
        assert redis_limiter._fallback.rate == 10
        assert redis_limiter._fallback.burst == 5

    # ── allow() ────────────────────────────────────

    def test_allow_returns_bool(self, redis_limiter):
        """allow() 返回 bool 类型"""
        result = redis_limiter.allow("test_key")
        assert isinstance(result, bool)

    def test_allow_first_request_allowed(self, redis_limiter):
        """首次请求应该允许通过（降级到内存模式后桶初始满）"""
        assert redis_limiter.allow("first_key") is True

    def test_allow_exhaust_burst(self, redis_limiter):
        """耗尽突发容量后拒绝"""
        for _ in range(5):
            assert redis_limiter.allow("burst_key") is True
        assert redis_limiter.allow("burst_key") is False

    def test_allow_different_keys_independent(self, redis_limiter):
        """不同 key 独立限流"""
        for _ in range(5):
            redis_limiter.allow("keyA")
        assert redis_limiter.allow("keyA") is False
        assert redis_limiter.allow("keyB") is True

    # ── get_remaining() ────────────────────────────

    def test_get_remaining_returns_tuple(self, redis_limiter):
        """get_remaining() 返回 tuple[int, float]"""
        remaining = redis_limiter.get_remaining("test_key")
        assert isinstance(remaining, tuple)
        assert len(remaining) == 2
        assert isinstance(remaining[0], int)
        assert isinstance(remaining[1], float)

    def test_get_remaining_new_key(self, redis_limiter):
        """新 key 应返回 burst 容量"""
        remaining, wait = redis_limiter.get_remaining("new_key")
        assert remaining == 5
        assert wait == 0.0

    def test_get_remaining_after_consumption(self, redis_limiter):
        """消耗令牌后剩余数减少"""
        redis_limiter.allow("rem_key")
        remaining, _ = redis_limiter.get_remaining("rem_key")
        assert remaining == 4

    # ── reset() ────────────────────────────────────

    def test_reset_key(self, redis_limiter):
        """reset 后 key 被清空，下次请求重新获取满桶"""
        redis_limiter.allow("reset_key")
        redis_limiter.reset("reset_key")
        # reset 后该 key 重新从满桶开始
        remaining, _ = redis_limiter.get_remaining("reset_key")
        assert remaining == 5

    def test_reset_nonexistent_key(self, redis_limiter):
        """reset 不存在的 key 不抛异常"""
        redis_limiter.reset("no_such_key")

    # ── 降级机制 ────────────────────────────────────

    def test_redis_unavailable_marks_fallback(self, redis_limiter):
        """Redis 不可用后 _available 标记为 False"""
        # 触发一次 allow 以确保连接尝试发生
        redis_limiter.allow("trigger_key")
        assert redis_limiter._available is False

    def test_redis_client_none_after_failure(self, redis_limiter):
        """Redis 不可用后 _client 为 None"""
        redis_limiter.allow("trigger_key")
        assert redis_limiter._client is None

    # ── stop() ────────────────────────────────────

    def test_stop_closes_resources(self, redis_limiter):
        """stop 正常执行不抛异常"""
        redis_limiter.allow("before_stop")
        redis_limiter.stop()
        # fallback 的清理线程应已停止
        redis_limiter._fallback._cleanup_thread.join(timeout=3)
        assert not redis_limiter._fallback._cleanup_thread.is_alive()


# ── create_rate_limiter 工厂函数测试 ──────────────────────


class TestCreateRateLimiter:
    """测试 create_rate_limiter 工厂函数自动选择后端"""

    def test_empty_url_returns_memory_limiter(self):
        """空字符串 redis_url → TokenBucketRateLimiter"""
        lim = create_rate_limiter(rate=10, burst=20, redis_url="")
        assert isinstance(lim, TokenBucketRateLimiter)
        assert lim.rate == 10
        assert lim.burst == 20
        lim.stop()

    def test_redis_url_returns_redis_limiter(self):
        """非空 redis_url → RedisRateLimiter"""
        lim = create_rate_limiter(rate=10, burst=20, redis_url="redis://localhost:6379")
        assert isinstance(lim, RedisRateLimiter)
        assert lim.rate == 10
        assert lim.burst == 20
        lim.stop()

    def test_none_url_reads_from_settings(self):
        """None redis_url → 从 settings.REDIS_URL 读取"""
        lim = create_rate_limiter(rate=10, burst=20, redis_url=None)
        # settings.REDIS_URL 默认为空 → 内存后端
        assert isinstance(lim, TokenBucketRateLimiter)
        lim.stop()

    def test_default_params(self):
        """默认参数 rate=100, burst=200, ttl=300"""
        lim = create_rate_limiter(redis_url="")
        assert lim.rate == 100
        assert lim.burst == 200
        assert lim.ttl == 300
        lim.stop()

    def test_custom_ttl(self):
        """自定义 ttl 参数"""
        lim = create_rate_limiter(rate=5, burst=10, ttl=600, redis_url="")
        assert lim.ttl == 600
        lim.stop()


# ── 辅助 ────────────────────────────────────────────


class AsyncMock(MagicMock):
    async def __call__(self, *args, **kwargs):
        return super().__call__(*args, **kwargs)
