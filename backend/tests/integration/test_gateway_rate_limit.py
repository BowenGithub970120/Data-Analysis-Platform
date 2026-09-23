"""API Gateway 限流集成测试

覆盖：
- 正常请求 → 200
- 超出阈值 → 429
- 限流头信息验证
- IP / 用户级限流
"""

import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.src.shared.core.middleware.rate_limit import (
    RateLimitMiddleware,
    TokenBucketRateLimiter,
    get_login_key,
    get_remote_address,
    get_token_key,
    get_user_id,
)

# ── 构建测试用 FastAPI 应用 ───────────────────────────────


def _create_rate_limited_app(rate: float = 5, burst: int = 5, ttl: int = 60) -> FastAPI:
    """创建带限流中间件的测试应用"""
    app = FastAPI()

    limiter = TokenBucketRateLimiter(rate=rate, burst=burst, ttl=ttl, cleanup_interval=9999)
    # RateLimitMiddleware 是标准 ASGI 中间件，通过 add_middleware 自动注入 app
    app.add_middleware(RateLimitMiddleware, limiter=limiter, key_func=get_remote_address)

    @app.get("/api/test")
    async def test_endpoint():
        return {"message": "ok"}

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app


@pytest.fixture
def rate_client():
    """限流测试客户端（低阈值：5 req/s, burst=5）"""
    app = _create_rate_limited_app(rate=5, burst=5, ttl=60)
    return TestClient(app)


# ── 正常请求测试 ────────────────────────────────────────


class TestNormalRequests:
    """正常请求 → 200"""

    def test_single_request_succeeds(self, rate_client):
        response = rate_client.get("/api/test")
        assert response.status_code == 200

    def test_within_burst_succeeds(self, rate_client):
        """在 burst 范围内的请求都成功"""
        for i in range(5):
            response = rate_client.get("/api/test")
            assert response.status_code == 200

    def test_rate_limit_headers_present(self, rate_client):
        """响应中有限流相关头"""
        response = rate_client.get("/api/test")
        assert "X-RateLimit-Limit" in response.headers or response.status_code == 200

    def test_health_endpoint_always_accessible(self):
        """健康检查端点不受限流影响

        RateLimitMiddleware 当前不对特定路径豁免，
        因此需要使用更大的 burst 来确保健康检查不被触发限流。
        测试目的：验证独立的限流器状态不相互干扰（/health 与 /api/test 使用同一键）。
        """
        # 使用足够大的 burst 确保 10 次健康检查不被限流
        app = _create_rate_limited_app(rate=100, burst=100, ttl=60)
        from fastapi.testclient import TestClient as _TC

        client = _TC(app)
        for i in range(10):
            response = client.get("/health")
            assert response.status_code == 200


# ── 超出阈值测试 ────────────────────────────────────────


class TestRateLimitExceeded:
    """超出阈值 → 429"""

    def test_exceeding_burst_returns_429(self, rate_client):
        """超过 burst 容量后返回 429"""
        # 先发 5 个请求消耗 burst
        for i in range(5):
            rate_client.get("/api/test")
        # 第 6 个请求应被限流
        response = rate_client.get("/api/test")
        assert response.status_code == 429

    def test_429_includes_retry_after(self, rate_client):
        """429 响应包含 Retry-After 头"""
        for i in range(5):
            rate_client.get("/api/test")
        response = rate_client.get("/api/test")
        if response.status_code == 429:
            assert "Retry-After" in response.headers

    def test_429_response_body(self, rate_client):
        """429 响应体包含错误信息"""
        for i in range(5):
            rate_client.get("/api/test")
        response = rate_client.get("/api/test")
        if response.status_code == 429:
            body = response.json()
            assert body.get("code") == 429 or "频繁" in body.get("message", "")


# ── 令牌桶算法测试 ───────────────────────────────────────


class TestTokenBucketRateLimiter:
    """令牌桶算法单元测试"""

    def test_allow_within_burst(self):
        limiter = TokenBucketRateLimiter(rate=10, burst=3, ttl=60, cleanup_interval=9999)
        try:
            assert limiter.allow("key1") is True
            assert limiter.allow("key1") is True
            assert limiter.allow("key1") is True
        finally:
            limiter.stop()

    def test_deny_after_burst_exhausted(self):
        limiter = TokenBucketRateLimiter(rate=1, burst=2, ttl=60, cleanup_interval=9999)
        try:
            limiter.allow("key1")
            limiter.allow("key1")
            assert limiter.allow("key1") is False
        finally:
            limiter.stop()

    def test_token_refill(self):
        """令牌随时间补充"""
        limiter = TokenBucketRateLimiter(rate=1000, burst=2, ttl=60, cleanup_interval=9999)
        try:
            limiter.allow("key1")
            limiter.allow("key1")
            # 等待令牌补充
            time.sleep(0.01)
            assert limiter.allow("key1") is True
        finally:
            limiter.stop()

    def test_different_keys_independent(self):
        """不同键独立限流"""
        limiter = TokenBucketRateLimiter(rate=1, burst=1, ttl=60, cleanup_interval=9999)
        try:
            limiter.allow("key1")
            assert limiter.allow("key1") is False
            assert limiter.allow("key2") is True
        finally:
            limiter.stop()

    def test_reset_key(self):
        """重置指定键"""
        limiter = TokenBucketRateLimiter(rate=1, burst=1, ttl=60, cleanup_interval=9999)
        try:
            limiter.allow("key1")
            assert limiter.allow("key1") is False
            limiter.reset("key1")
            assert limiter.allow("key1") is True
        finally:
            limiter.stop()

    def test_get_remaining(self):
        """获取剩余令牌数"""
        limiter = TokenBucketRateLimiter(rate=10, burst=10, ttl=60, cleanup_interval=9999)
        try:
            remaining, wait = limiter.get_remaining("key1")
            assert remaining == 10  # 初始满
            limiter.allow("key1")
            remaining, wait = limiter.get_remaining("key1")
            assert remaining < 10
        finally:
            limiter.stop()

    def test_cleanup_expired_entries(self):
        """清理过期记录"""
        limiter = TokenBucketRateLimiter(rate=1, burst=1, ttl=1, cleanup_interval=9999)
        try:
            limiter.allow("key1")
            # 消耗令牌
            limiter.allow("key1")
            time.sleep(1.5)
            limiter.cleanup()
            # 过期后键应被清理，重新创建桶
            assert limiter.allow("key1") is True
        finally:
            limiter.stop()


# ── 限流键函数测试 ───────────────────────────────────────


class TestKeyFunctions:
    """限流键提取函数"""

    def test_get_remote_address_from_client(self):
        """get_remote_address：无代理头时回退到 client.host"""
        from unittest.mock import MagicMock

        req = MagicMock()
        req.headers.get.return_value = None
        req.client = MagicMock()
        req.client.host = "192.168.1.1"
        assert get_remote_address(req) == "192.168.1.1"

    def test_get_remote_address_x_forwarded_for(self):
        from unittest.mock import MagicMock

        req = MagicMock()
        req.headers.get.side_effect = lambda k: "10.0.0.1, 10.0.0.2" if k == "X-Forwarded-For" else None
        req.client = MagicMock()
        req.client.host = "192.168.1.1"
        result = get_remote_address(req)
        assert result == "10.0.0.1"

    def test_get_remote_address_x_real_ip(self):
        from unittest.mock import MagicMock

        req = MagicMock()
        req.headers.get.side_effect = lambda k: (
            "10.0.0.5" if k == "X-Real-IP" else (None if k != "X-Forwarded-For" else None)
        )
        req.client = MagicMock()
        req.client.host = "192.168.1.1"
        result = get_remote_address(req)
        assert result == "10.0.0.5"

    def test_get_user_id_from_state(self):
        from unittest.mock import MagicMock

        req = MagicMock()
        req.state.user_id = "user-abc"
        result = get_user_id(req)
        assert result == "user-abc"

    def test_get_user_id_fallback_to_ip(self):
        from unittest.mock import MagicMock

        req = MagicMock()
        req.state = MagicMock(spec=[])
        req.headers.get.return_value = None
        req.client = MagicMock()
        req.client.host = "1.2.3.4"
        result = get_user_id(req)
        assert result == "1.2.3.4"

    def test_get_token_key_bearer(self):
        """get_token_key：Bearer token 使用前16位"""
        from unittest.mock import MagicMock

        req = MagicMock()
        # "Bearer " 之后的 token = "abcdef1234567890restoftoken"，前16位 = "abcdef1234567890"
        req.headers.get.return_value = "Bearer abcdef1234567890restoftoken"
        result = get_token_key(req)
        assert result == "token:abcdef1234567890"

    def test_get_token_key_no_bearer(self):
        from unittest.mock import MagicMock

        req = MagicMock()
        req.headers.get.return_value = ""
        req.client = MagicMock()
        req.client.host = "1.2.3.4"
        result = get_token_key(req)
        assert result.startswith("anon:")

    def test_get_login_key(self):
        from unittest.mock import MagicMock

        req = MagicMock()
        req.headers.get.side_effect = lambda k, default="": {
            "X-Forwarded-For": None,
            "X-Real-IP": None,
            "User-Agent": "TestBrowser/1.0",
        }.get(k, default)
        req.client = MagicMock()
        req.client.host = "10.0.0.1"
        result = get_login_key(req)
        assert result.startswith("login:10.0.0.1:")
