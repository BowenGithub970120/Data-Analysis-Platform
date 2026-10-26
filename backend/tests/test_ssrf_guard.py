"""SSRF 防护单元测试 — backend/src/shared/core/ssrf.py"""

from __future__ import annotations

import pytest

from backend.src.shared.core.config import settings
from backend.src.shared.core.ssrf import SSRFBlockedError, validate_url_security


@pytest.fixture
def block_private(monkeypatch):
    # settings 单例在导入期固化（pydantic），monkeypatch.setenv 不生效——
    # 必须 patch settings 属性（项目已知陷阱，同 test_fallback_uses_dev_user_id_env）。
    monkeypatch.setattr(settings, "SSRF_ALLOW_PRIVATE_IPS", "0", raising=False)
    monkeypatch.setattr(settings, "SSRF_ALLOWED_DOMAINS", "", raising=False)


# ── 协议白名单 ────────────────────────────────────────────────────────────


def test_blocks_non_http_schemes(block_private):
    for url in ("file:///etc/passwd", "ftp://example.com/x", "gopher://host", "javascript:alert(1)"):
        with pytest.raises(SSRFBlockedError):
            validate_url_security(url)


def test_blocks_empty_and_hostless(block_private):
    with pytest.raises(SSRFBlockedError):
        validate_url_security("")
    with pytest.raises(SSRFBlockedError):
        validate_url_security("https:///only-path")


# ── 内网/保留地址拦截 ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8000/api",
        "http://10.1.2.3/x",
        "http://192.168.1.1/router",
        "http://172.16.0.9/x",
        "http://169.254.169.254/latest/meta-data",  # 云元数据端点（经典 SSRF 目标）
        "http://[::1]/x",
        "http://[::ffff:127.0.0.1]/x",  # IPv4-mapped IPv6 绕过尝试
        "http://0.0.0.0/x",
    ],
)
def test_blocks_private_ips(block_private, url):
    with pytest.raises(SSRFBlockedError):
        validate_url_security(url)


def test_allows_public_ip_literal(block_private):
    url = "https://93.184.216.34/data"
    assert validate_url_security(url) == url


# ── 开发环境放行开关 ──────────────────────────────────────────────────────


def test_private_allowed_when_env_set(monkeypatch):
    monkeypatch.setattr(settings, "SSRF_ALLOW_PRIVATE_IPS", "1", raising=False)
    url = "http://127.0.0.1:8002/healthz"
    assert validate_url_security(url) == url


# ── 域名白名单 ────────────────────────────────────────────────────────────


def test_domain_whitelist(monkeypatch):
    monkeypatch.setattr(settings, "SSRF_ALLOW_PRIVATE_IPS", "0", raising=False)
    monkeypatch.setattr(settings, "SSRF_ALLOWED_DOMAINS", "api.data.gov,downloads.example.org", raising=False)
    # 白名单命中（DNS 失败时保守放行到 HTTP 层处理，不抛 SSRF）
    assert validate_url_security("https://api.data.gov/v1/x")
    # 子域命中
    assert validate_url_security("https://cdn.downloads.example.org/f.zip")
    # 非白名单 → 拦截
    with pytest.raises(SSRFBlockedError):
        validate_url_security("https://evil.example.com/steal")


# ── 一行接入工厂：guarded_session / guarded_httpx_client / guard_request ──


async def test_guarded_session_blocks_private_before_connect(block_private):
    """aiohttp 守卫会话：内网 URL 在发起连接前即被拦截。"""
    import aiohttp

    from backend.src.shared.core.ssrf import guarded_session

    async with guarded_session(timeout=aiohttp.ClientTimeout(total=2)) as session:
        with pytest.raises(SSRFBlockedError):
            await session.get("http://127.0.0.1:9/x")


async def test_guarded_session_preserves_kwargs(block_private):
    """守卫会话透传 ClientSession 构造参数（headers/timeout 等）。"""
    import aiohttp

    from backend.src.shared.core.ssrf import guarded_session

    s = guarded_session(headers={"X-Test": "1"})
    try:
        assert isinstance(s, aiohttp.ClientSession)
        assert s.headers.get("X-Test") == "1"
    finally:
        await s.close()


async def test_guarded_async_httpx_blocks_private(block_private):
    from backend.src.shared.core.ssrf import guarded_async_httpx_client

    async with guarded_async_httpx_client(timeout=2) as client:
        with pytest.raises(SSRFBlockedError):
            await client.get("http://10.1.2.3/x")


def test_guarded_httpx_blocks_private(block_private):
    from backend.src.shared.core.ssrf import guarded_httpx_client

    with guarded_httpx_client(timeout=2) as client:
        with pytest.raises(SSRFBlockedError):
            client.get("http://192.168.1.1/x")


def test_guard_request_blocks_private(block_private):
    """urllib Request 守卫：校验 full_url 并原样放行合法请求。"""
    import urllib.request

    from backend.src.shared.core.ssrf import guard_request

    with pytest.raises(SSRFBlockedError):
        guard_request(urllib.request.Request("http://169.254.169.254/latest/meta-data"))
    ok = urllib.request.Request("https://api.example.com/x")
    assert guard_request(ok) is ok


# ── 生产环境判定（与 config.py 的 APP_ENV 对齐）──────────────────────────


def test_production_blocks_private_by_default(monkeypatch):
    """APP_ENV=production 且未显式配置时，内网必须被强制拦截。"""
    monkeypatch.setattr(settings, "SSRF_ALLOW_PRIVATE_IPS", None, raising=False)
    # IS_PRODUCTION 是类级 @property，须在类上 patch（pydantic 实例不允许写非字段属性）
    monkeypatch.setattr(type(settings), "IS_PRODUCTION", property(lambda self: True))
    with pytest.raises(SSRFBlockedError):
        validate_url_security("http://127.0.0.1:8000/api")


def test_development_allows_private_by_default(monkeypatch):
    monkeypatch.setattr(settings, "SSRF_ALLOW_PRIVATE_IPS", None, raising=False)
    monkeypatch.setattr(type(settings), "IS_PRODUCTION", property(lambda self: False))
    assert validate_url_security("http://127.0.0.1:8000/api") == "http://127.0.0.1:8000/api"
