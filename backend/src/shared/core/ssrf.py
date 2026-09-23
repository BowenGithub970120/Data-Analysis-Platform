"""SSRF 防护 — 采集出口 URL 安全校验

交付文档《安全设计》要求：采集系统所有外呼必须校验目标地址，
禁止指向内网/保留地址，可选域名白名单收口。

用法（适配器直接调用）::

    from backend.src.shared.core.ssrf import guard_url

    url = guard_url("https://api.example.com/data")   # 通过则原样返回
    # 抛出 SSRFBlockedError 表示目标被禁止

safe_http.py 已自动接入本模块；直接使用 requests/httpx 的适配器
建议在构造 URL 后调用 guard_url 收口。

环境变量：
    SSRF_ALLOWED_DOMAINS   逗号分隔域名白名单；为空 = 不限制公网域名
    SSRF_ALLOW_PRIVATE_IPS "1" 允许内网/回环地址（默认：非 production 环境允许，
                           production 环境强制禁止，除非显式设 1）
"""

from __future__ import annotations

import ipaddress
import logging
import os
import socket
from typing import Any
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

_MAX_REDIRECT_HOSTS = 10


class SSRFBlockedError(ValueError):
    """目标 URL 被 SSRF 防护拦截。"""

    def __init__(self, url: str, reason: str):
        self.url = url
        self.reason = reason
        super().__init__(f"SSRF blocked: {reason} (url={url[:128]})")


def _allow_private_ips() -> bool:
    """是否允许内网/回环地址。默认仅在非 production 环境放行（开发/测试兼容）。

    生产判定与 config.py 对齐：优先 APP_ENV（应用规范变量），兼容 ENV。
    """
    explicit = os.getenv("SSRF_ALLOW_PRIVATE_IPS")
    if explicit is not None:
        return explicit.strip() in ("1", "true", "yes", "on")
    env = (os.getenv("APP_ENV") or os.getenv("ENV") or "development").lower()
    return env not in ("production", "prod")


def _allowed_domains() -> set[str]:
    raw = os.getenv("SSRF_ALLOWED_DOMAINS", "").strip()
    if not raw:
        return set()
    return {d.strip().lower() for d in raw.split(",") if d.strip()}


def _host_matches_whitelist(host: str, whitelist: set[str]) -> bool:
    host = host.lower().rstrip(".")
    for entry in whitelist:
        if host == entry:
            return True
        # 子域放行：*.example.com 语义（以 . 开头的条目或直接后缀匹配）
        suffix = entry.lstrip(".")
        if host.endswith("." + suffix):
            return True
    return False


def _is_disallowed_ip(ip: str) -> str | None:
    """返回拒绝原因，None 表示允许。"""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return f"invalid ip literal: {ip}"
    # IPv4-mapped IPv6 归一化后再判
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_reserved
        or addr.is_multicast
        or addr.is_unspecified
    ):
        return f"private/reserved address: {addr}"
    return None


def _resolve_host_ips(host: str) -> list[str]:
    """解析域名到 IP 列表；解析失败返回空列表（由调用方决定是否放行）。"""
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return []
    ips: list[str] = []
    for info in infos:
        ip = info[4][0]
        if ip not in ips:
            ips.append(ip)
    return ips


def validate_url_security(url: str) -> str:
    """校验外呼 URL 是否安全，通过则原样返回，不通过抛 SSRFBlockedError。

    规则：
    1. 仅允许 http/https 协议（禁 file/ftp/gopher 等危险协议）
    2. 必须有 host
    3. 配置了 SSRF_ALLOWED_DOMAINS 时，host 必须命中白名单
    4. 内网/回环/保留地址默认拦截（production 强制；开发环境可用
       SSRF_ALLOW_PRIVATE_IPS=1 放行）
    5. 域名会做 DNS 解析并校验解析结果（防 DNS rebinding 的第一层）
    """
    if not url or not isinstance(url, str):
        raise SSRFBlockedError(str(url)[:128], "empty url")

    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme not in ("http", "https"):
        raise SSRFBlockedError(url, f"scheme not allowed: {scheme or '(none)'}")

    host = parsed.hostname
    if not host:
        raise SSRFBlockedError(url, "missing host")

    # 域名白名单（配置后才启用）
    whitelist = _allowed_domains()
    if whitelist and not _host_matches_whitelist(host, whitelist):
        raise SSRFBlockedError(url, f"domain not in whitelist: {host}")

    # IP 字面量直接判；域名解析后逐个判
    try:
        ipaddress.ip_address(host)
        resolved = [host]
    except ValueError:
        if _allow_private_ips():
            return url
        resolved = _resolve_host_ips(host)
        if not resolved:
            # 解析失败交给后续 HTTP 层报错，不做 SSRF 判定
            return url

    if not _allow_private_ips():
        for ip in resolved:
            reason = _is_disallowed_ip(ip)
            if reason:
                raise SSRFBlockedError(url, reason)

    return url


def guard_url(url: str) -> str:
    """validate_url_security 的语义化别名，供采集适配器使用。"""
    return validate_url_security(url)


def guard_request(request: Any) -> Any:
    """urllib.request.Request 守卫：校验 full_url 后原样返回。

    供 ``urllib.request.urlopen(req)`` 场景一行接入::

        urllib.request.urlopen(guard_request(req), timeout=20)
    """
    validate_url_security(str(getattr(request, "full_url", request)))
    return request


# 懒构建的守卫版 aiohttp 会话工厂（避免 ssrf 模块顶层依赖 aiohttp）


def guarded_session(**kwargs: Any) -> Any:
    """构造带 SSRF 守卫的 aiohttp.ClientSession（所有请求发出前经 guard_url 校验）。

    通过官方 TraceConfig 在 on_request_start 阶段校验目标 URL —— 连接建立前
    即拦截，异常直接向调用方抛出 SSRFBlockedError。

    采集适配器一行接入（替换 ``aiohttp.ClientSession(...)``）::

        from backend.src.shared.core.ssrf import guarded_session

        async with guarded_session(timeout=timeout) as session:
            async with session.get(url) as resp:   # 发出前自动校验 URL
                ...
    """
    import aiohttp

    trace_config = aiohttp.TraceConfig()

    async def _on_request_start(
        _session: Any,
        _context: Any,
        params: Any,
    ) -> None:
        validate_url_security(str(params.url))

    trace_config.on_request_start.append(_on_request_start)
    trace_configs = list(kwargs.pop("trace_configs", None) or [])
    trace_configs.append(trace_config)
    kwargs["trace_configs"] = trace_configs
    return aiohttp.ClientSession(**kwargs)


def _with_httpx_guard(kwargs: dict[str, Any], hook: Any) -> dict[str, Any]:
    """合并 event_hooks，把守卫钩子加到 request 事件（保留调用方已有钩子）。"""
    hooks = dict(kwargs.pop("event_hooks", None) or {})
    request_hooks = list(hooks.get("request", []))
    request_hooks.append(hook)
    hooks["request"] = request_hooks
    kwargs["event_hooks"] = hooks
    return kwargs


def _httpx_guard_sync(request: Any) -> None:
    validate_url_security(str(request.url))


async def _httpx_guard_async(request: Any) -> None:
    validate_url_security(str(request.url))


def guarded_httpx_client(**kwargs: Any) -> Any:
    """构造带 SSRF 守卫的 httpx.Client（一行替换 ``httpx.Client(...)``）。"""
    import httpx

    return httpx.Client(**_with_httpx_guard(kwargs, _httpx_guard_sync))


def guarded_async_httpx_client(**kwargs: Any) -> Any:
    """构造带 SSRF 守卫的 httpx.AsyncClient（一行替换 ``httpx.AsyncClient(...)``）。"""
    import httpx

    return httpx.AsyncClient(**_with_httpx_guard(kwargs, _httpx_guard_async))
