"""异步 HTTP 客户端 —— 重试 + 限速 + 超时。

迁移自 cattle_global/src/common/http.py，
改为 asyncio + aiohttp，保持与原有 HttpClient 相同的语义。

P1-8: 统一指数退避重试策略（max_retries=3, backoff_factor=1s）。
"""

from __future__ import annotations

import asyncio
import logging
import os as _os
from contextlib import asynccontextmanager
from typing import Any

import aiohttp

from backend.src.shared.core.ssrf import guard_url, guarded_session

logger = logging.getLogger(__name__)

# 429 专用退避基数（秒）：配额型限流需分钟级冷却，与 5xx 的秒级退避区分
RATE_LIMIT_BACKOFF_FACTOR: float = 30.0

# ─────────────────────────────────────────────────────────────────────────────
# 熔断保护（C1）：复用 circuit_breaker_manager 已注册的 "crawler" 熔断器
#
# 设计取舍：
#   - 只做"薄封装"：请求前 check-open（快速失败），请求后记录成败；
#     不改变现有重试 / 代理回退 / SSL-EOF 容错语义。
#   - 全部包在 try/except 里：CB 不可用 / 抛异常时静默降级为"无熔断"，
#     绝不拖累采集主链路（与 safe_http.py 的容错基调一致）。
#   - 环境变量 CRAWLER_CB_ENABLED=0 可整开关闭（应急回退开关）。
#   - 注意：已注册的 "crawler" 熔断器 failure_threshold=0.5，按当前窗口口径
#     单次失败即开闸（1/1=100%）；这是配置问题，不在 C1 改动范围，
#     见执行记录"待调优"项。
# ─────────────────────────────────────────────────────────────────────────────

try:
    from backend.src.shared.core.circuit_breaker import CircuitOpenError
    from backend.src.shared.core.circuit_breaker_manager import get_circuit_breaker

    _CB_AVAILABLE = True
except Exception:  # pragma: no cover - CB 基础设施缺失时降级
    _CB_AVAILABLE = False
    CircuitOpenError = RuntimeError  # type: ignore[assignment, misc]

    def get_circuit_breaker(_name: str):  # type: ignore[no-redef]
        return None


CRAWLER_CB_NAME = "crawler"
CRAWLER_CB_ENABLED = _os.environ.get("CRAWLER_CB_ENABLED", "1") != "0"


class CrawlerCircuitOpenError(RuntimeError):
    """采集熔断器开启：上游持续失败，快速失败而非继续打它（被 job 层当作硬失败→退避）。"""


def _crawler_breaker() -> Any | None:
    if not (_CB_AVAILABLE and CRAWLER_CB_ENABLED):
        return None
    try:
        return get_circuit_breaker(CRAWLER_CB_NAME)
    except Exception:
        return None


def _cb_check_open() -> None:
    """请求前调用：熔断器已开则快速失败。"""
    cb = _crawler_breaker()
    if cb is not None and cb.is_open:
        raise CrawlerCircuitOpenError(f"[crawler] circuit '{CRAWLER_CB_NAME}' OPEN; 跳过本次请求以避免持续打失败的上游")


def _cb_record(success: bool, exc: Exception | None = None) -> None:
    """请求后调用：记录成败到熔断器（单逻辑请求计一次，而非每次重试）。"""
    cb = _crawler_breaker()
    if cb is None:
        return
    try:
        cb._total_calls += 1  # 与 safe_http.py 同口径：每次逻辑请求 +1
        if success:
            cb._on_success()
        elif exc is not None:
            cb._on_failure(exc)
    except Exception:
        pass


class TransientError(Exception):
    """可重试的临时错误（429/5xx）。"""


class RateLimitError(TransientError, RuntimeError):
    """429 限流错误。

    与 5xx 不同，429 通常是**配额型**限流（如 UN Comtrade 匿名端点按小时配额），
    秒级退避只会持续撞墙，需要分钟级冷却；重试耗尽后调用方应中止本轮扫描，
    而不是继续遍历剩余切片。继承 RuntimeError 以兼容既有 except RuntimeError 分支。
    """


class ProxySwitchableError(ValueError):
    """直连返回 401/403/407 —— 可能被代理绕过，触发直连→代理回退。

    继承自 ValueError 以兼容既有 `except ValueError` 分支，但被 HttpClient /
    request_fallback 的「直连不通就切代理」逻辑专门识别。
    """


class HttpClient:
    """异步 HTTP 客户端，支持指数退避重试 + 请求间隔限速 + 代理。

    P1-8 统一重试策略：
    - max_retries=3（可通过环境变量 HTTP_MAX_RETRIES 覆盖）
    - backoff_factor=1.0s（指数退避: delay = backoff_factor * (2 ** (attempt-1))）
    - 最大等待时间 capped 在 120s

    Usage:
        client = HttpClient(delay=1.0, max_retries=3, timeout=30)
        data = await client.get_json("https://api.example.com/data")
        text = await client.get_text("https://example.com/page")
        raw  = await client.get_bytes("https://example.com/file.csv")

        # 使用代理（从环境变量读取）
        client = HttpClient(delay=2.0, proxy=os.environ.get("PROXY_HTTP"))

    会话管理：内部复用同一个 ClientSession 以提高效率。
    调用方在完成所有请求后应调用 await client.close() 释放资源。
    """

    # P1-8: 环境变量覆盖默认重试次数
    _DEFAULT_MAX_RETRIES: int = int(_os.environ.get("HTTP_MAX_RETRIES", "3"))

    def __init__(
        self,
        delay: float = 1.0,
        max_retries: int | None = None,
        timeout: float = 30,
        user_agent: str = "cattle-global/1.0",
        extra_headers: dict | None = None,
        proxy: str | None = None,
        proxy_fallback: bool = True,
        backoff_factor: float = 1.0,
    ) -> None:
        self.delay = delay
        self.max_retries = max_retries if max_retries is not None else self._DEFAULT_MAX_RETRIES
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self.user_agent = user_agent
        self.extra_headers = extra_headers or {}
        # 未显式传代理时，自动从环境变量发现（PROXY_HTTP/HTTPS_PROXY/HTTP_PROXY）
        if proxy is None:
            proxy = (
                _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTPS_PROXY") or _os.environ.get("HTTP_PROXY") or None
            )
        self._proxy: str | None = proxy
        # 直连优先、直连不通再切代理（默认开启）
        self._proxy_fallback: bool = proxy_fallback
        self._session: aiohttp.ClientSession | None = None
        self._headers: dict | None = None
        self._backoff_factor = backoff_factor

    async def _ensure_session(self) -> aiohttp.ClientSession:
        """延迟创建并缓存 ClientSession。"""
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(limit=1, force_close=False, enable_cleanup_closed=True)
            self._headers = {"User-Agent": self.user_agent}
            self._headers.update(self.extra_headers)
            self._session = aiohttp.ClientSession(
                timeout=self.timeout,
                headers=self._headers,
                connector=connector,
            )
        return self._session

    async def close(self) -> None:
        """关闭内部 session（调用方在不再使用时调用）。"""
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None

    def __del__(self) -> None:
        """Fallback: try to close the session synchronously on GC."""
        if self._session and not self._session.closed:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self._session.close())
                else:
                    loop.run_until_complete(self._session.close())
            except Exception:
                logger.exception("Unexpected error in http_client")

                pass

    async def get_text(self, url: str, params: dict | None = None) -> str:
        return await self._request_body("GET", url, params=params, as_text=True)

    async def get_json(self, url: str, params: dict | None = None) -> Any:
        return await self._request_body("GET", url, params=params, as_json=True)

    async def get_bytes(self, url: str, params: dict | None = None) -> bytes:
        return await self._request_body("GET", url, params=params, as_bytes=True)

    async def post_json(self, url: str, params: dict | None = None, json_body: dict | None = None) -> Any:
        return await self._request_body("POST", url, params=params, json_body=json_body, as_json=True)

    def _strategies(self) -> list[str | None]:
        """连接策略顺序：默认 [直连, 代理]；未配置代理或关闭回退时为 [直连]/[代理]。"""
        if self._proxy and self._proxy_fallback:
            return [None, self._proxy]
        if self._proxy:
            return [self._proxy]
        return [None]

    @staticmethod
    def _is_switchable(exc: Exception) -> bool:
        """直连层错误 → 应切换到代理重试。"""
        if isinstance(
            exc,
            (
                aiohttp.ClientConnectionError,
                aiohttp.ClientConnectorError,
                aiohttp.ClientSSLError,
            ),
        ):
            return True
        if isinstance(exc, asyncio.TimeoutError):
            return True
        if isinstance(exc, ProxySwitchableError):
            return True
        return False

    async def _request_body(
        self,
        method: str,
        url: str,
        params: dict | None = None,
        json_body: dict | None = None,
        as_text: bool = False,
        as_json: bool = False,
        as_bytes: bool = False,
    ) -> Any:
        """Execute request with retry and return the parsed body.

        直连优先、直连不通（连接错误/超时/401/403/407）自动切代理重试。
        429/5xx 等非直连层错误只在当前策略内退避重试，不切换代理。
        """
        guard_url(url)  # SSRF 守卫：禁止内网/保留地址与危险协议
        _cb_check_open()  # C1: 熔断器已开则快速失败，不再持续打失败的上游
        last_err: Exception | None = None

        for proxy in self._strategies():
            switch_strategy = False
            attempt = 0
            while attempt < self.max_retries:
                session = await self._ensure_session()
                try:
                    if method == "GET":
                        async with session.get(url, params=params, proxy=proxy) as r:
                            await self._check_status(r, url)
                            body = await self._read_body(r, as_text, as_json, as_bytes)
                    elif method == "POST":
                        async with session.post(url, params=params, json=json_body, proxy=proxy) as r:
                            await self._check_status(r, url)
                            body = await self._read_body(r, as_text, as_json, as_bytes)
                    else:
                        raise ValueError(f"Unsupported method: {method}")

                    await asyncio.sleep(self.delay)
                    _cb_record(True)
                    return body

                except (aiohttp.ClientError, TransientError, asyncio.TimeoutError) as e:
                    last_err = e
                    # 直连层错误且有代理可回退 → 跳出内层重试，切到代理策略
                    if self._is_switchable(e) and proxy is None and self._proxy:
                        logger.warning("[http] 直连 %s 失败(%s)；切换代理重试", url, e)
                        switch_strategy = True
                        break
                    attempt += 1
                    # P1-8: 指数退避重试 — delay = backoff_factor * (2 ** (attempt-1)), capped at 120s
                    if isinstance(e, RateLimitError):
                        # 429 为配额型限流：秒级退避无效，改用分钟级冷却（30/60/120…s）
                        wait = min(RATE_LIMIT_BACKOFF_FACTOR * (2 ** (attempt - 1)), 300)
                    else:
                        wait = min(self._backoff_factor * (2 ** (attempt - 1)), 120)
                    logger.warning(
                        "HTTP %s %s attempt %d/%d failed: %s; retry in %.1fs (backoff=%.1fs)",
                        method,
                        url,
                        attempt,
                        self.max_retries,
                        e,
                        wait,
                        self._backoff_factor,
                    )
                    # On connection errors, recreate the session
                    if isinstance(e, aiohttp.ClientConnectionError):
                        await self.close()
                    await asyncio.sleep(wait)
            if switch_strategy:
                # 切到下一个策略（代理）重试
                continue
            # 当前策略内重试耗尽（非直连层错误，或已是最后一个策略）→ 终止
            break

        _cb_record(False, last_err)
        if isinstance(last_err, RateLimitError):
            raise RateLimitError(f"Rate limited after {self.max_retries} retries: {url}; last={last_err}")
        raise RuntimeError(f"Failed after {self.max_retries} retries: {url}; last={last_err}")

    @staticmethod
    async def _read_body(
        r: aiohttp.ClientResponse,
        as_text: bool,
        as_json: bool,
        as_bytes: bool,
    ) -> Any:
        if as_text:
            return await r.text()
        if as_json:
            return await r.json()
        if as_bytes:
            return await r.read()
        raise ValueError("No body reader specified")

    @staticmethod
    async def _check_status(r: aiohttp.ClientResponse, url: str) -> None:
        if r.status in (500, 502, 503, 504):
            raise TransientError(f"HTTP {r.status} for {url}")
        if r.status == 429:
            # Rate limited — 配额型限流，走 RateLimitError 的分钟级退避
            raise RateLimitError(f"HTTP 429 (rate limited) for {url}")
        if r.status in (401, 403, 407):
            # 直连被拦截/需鉴权 —— 抛 ProxySwitchableError 触发「直连→代理」回退
            raise ProxySwitchableError(f"HTTP {r.status} (auth/forbidden) for {url}")
        if r.status >= 400:
            # 其他 4xx（404/400/405…）—— 不可恢复的永久错误，不重试也不切代理
            # 抛出 ValueError 而非 ClientResponseError，避免被重试逻辑捕获
            raise ValueError(f"HTTP {r.status} for {url}")


# ━━━ 跨栈健壮 GET：*.usda.gov TLS EOF 容错 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
#
# 现象：USDA 系域名（www.ers.usda.gov / api.ers.usda.gov / api.fas.usda.gov /
# quickstats.nass.usda.gov）对 **urllib3(requests)** 与 **httpx** 的 TLS 握手会
# 被中途重置：SSLError(SSLEOFError(8, 'UNEXPECTED_EOF_WHILE_READING'))；
# **aiohttp** 对同一 URL 可正常完成握手并取到 200。
# 结论：这是环境侧/TLS 指纹相关的握手中断，不是业务参数错误；但可以在代码层面
# 通过「换用 aiohttp + 直连失败回退代理 + SSL 错误专项重试」把绝大多数请求救回来。
_SSL_EOF_MARKERS: tuple[str, ...] = (
    "UNEXPECTED_EOF_WHILE_READING",
    "SSLV3_ALERT_HANDSHAKE_FAILURE",
    "SSLV3_ALERT_BAD_CERTIFICATE",
    "TLSV1_ALERT_INTERNAL_ERROR",
    "SSL_ERROR_SYSCALL",
    "Server disconnected",
)


def discover_proxy() -> str | None:
    """从环境变量发现代理地址（PROXY_HTTP / HTTPS_PROXY / HTTP_PROXY）。"""
    return _os.environ.get("PROXY_HTTP") or _os.environ.get("HTTPS_PROXY") or _os.environ.get("HTTP_PROXY") or None


def _is_ssl_eof(exc: BaseException) -> bool:
    """判断异常是否为 TLS 握手被中途重置（此类错误换栈/切代理往往能成功）。"""
    msg = f"{type(exc).__name__}: {exc}"
    return any(marker in msg for marker in _SSL_EOF_MARKERS)


async def fetch_bytes(
    url: str,
    *,
    params: dict | None = None,
    headers: dict | None = None,
    timeout: float = 120.0,
    retries: int = 3,
    proxy: str | None = None,
    as_text: bool = False,
) -> Any:
    """跨栈健壮 GET（aiohttp + 直连优先 + SSL/连接错误回退代理 + 指数退避）。

    与 :class:`HttpClient` 的区别：本函数**每次尝试都新建 session**，不做连接复用，
    因此在 TLS 握手被重置时更容易自愈；且返回原始 bytes/str，便于 CSV/JSON 自行解析。

    Args:
        url: 目标 URL（会先过 SSRF 守卫）。
        params: query 参数。
        headers: 额外请求头（默认带一个浏览器风格 UA）。
        timeout: 单次请求总超时（秒）。
        retries: **每个连接策略**内的重试次数。
        proxy: 显式代理；None 时自动从环境变量发现。
        as_text: True 返回 str，否则返回 bytes。

    Returns:
        bytes 或 str（取决于 as_text）。

    Raises:
        RuntimeError: 所有策略与重试均失败。
    """
    guard_url(url)
    _cb_check_open()  # C1: 熔断器已开则快速失败
    effective_proxy = proxy if proxy is not None else discover_proxy()
    strategies: list[str | None] = [None, effective_proxy] if effective_proxy else [None]

    default_ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) cattle-global/1.0"
    merged_headers = {"User-Agent": default_ua, "Accept": "*/*"}
    merged_headers.update(headers or {})

    last_err: Exception | None = None
    for strategy in strategies:
        for attempt in range(1, retries + 1):
            try:
                session_timeout = aiohttp.ClientTimeout(total=timeout, connect=min(30.0, timeout))
                async with guarded_session(timeout=session_timeout, headers=merged_headers) as session:
                    async with session.get(url, params=params, proxy=strategy) as resp:
                        if resp.status >= 400:
                            # 4xx/5xx 交由调用方按业务语义处理：这里直接带状态码抛出
                            raise RuntimeError(f"HTTP {resp.status} for {url}")
                        body = await resp.text() if as_text else await resp.read()
                _cb_record(True)
                return body
            except Exception as exc:  # noqa: BLE001 - 需要捕获所有传输层异常以切换策略
                last_err = exc
                # 4xx 是确定的业务错误，不重试也不切代理（404/400 重试无意义）；
                # 但 429 属配额型限流，仍交给退避重试处理。
                if isinstance(exc, RuntimeError) and "HTTP 4" in str(exc) and "HTTP 429" not in str(exc):
                    raise
                if attempt < retries:
                    wait = min(2.0 * (2 ** (attempt - 1)), 30.0)
                    logger.warning(
                        "[robust-get] %s (proxy=%s) attempt %d/%d failed: %s; retry in %.1fs",
                        url,
                        strategy,
                        attempt,
                        retries,
                        exc,
                        wait,
                    )
                    await asyncio.sleep(wait)
                elif strategy is None and effective_proxy:
                    logger.warning(
                        "[robust-get] 直连 %s 失败(%s)；切换代理重试", url, _is_ssl_eof(exc) and "TLS EOF" or exc
                    )
    _cb_record(False, last_err)
    raise RuntimeError(f"robust GET failed for {url}; last={last_err}")


async def fetch_text(
    url: str,
    *,
    params: dict | None = None,
    headers: dict | None = None,
    timeout: float = 120.0,
    retries: int = 3,
    proxy: str | None = None,
) -> str:
    """``fetch_bytes`` 的文本便捷封装。"""
    return await fetch_bytes(
        url,
        params=params,
        headers=headers,
        timeout=timeout,
        retries=retries,
        proxy=proxy,
        as_text=True,
    )


def fetch_bytes_sync(
    url: str,
    *,
    params: dict | None = None,
    headers: dict | None = None,
    timeout: float = 120.0,
    retries: int = 3,
    proxy: str | None = None,
    as_text: bool = False,
) -> Any:
    """``fetch_bytes`` 的同步封装，供 ``asyncio.to_thread`` 中的同步抓取函数使用。

    在**没有运行事件循环**的工作线程中调用（例如被 ``asyncio.to_thread`` 包裹的
    传统同步适配器），内部自建临时事件循环执行 aiohttp 请求。
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(
            fetch_bytes(
                url,
                params=params,
                headers=headers,
                timeout=timeout,
                retries=retries,
                proxy=proxy,
                as_text=as_text,
            )
        )
    # 已在事件循环中（调用方误用）→ 交由调用方改为 await fetch_bytes
    raise RuntimeError("fetch_bytes_sync() 不能在事件循环中调用；请改用 await fetch_bytes(...)")


@asynccontextmanager
async def request_fallback(
    session: aiohttp.ClientSession,
    method: str,
    url: str,
    *,
    proxy_url: str | None = None,
    params: dict | None = None,
    data: Any = None,
    json_body: Any = None,
    headers: dict | None = None,
    ssl: Any = None,
    timeout: Any = None,
):
    """直连优先的 aiohttp 请求上下文管理器。

    供直接用 ``aiohttp.ClientSession`` 的适配器复用与 HttpClient 一致的
    「直连不通就切代理」策略。连接错误 / 超时 / 401 / 403 / 407 自动回退到代理。

    用法（替换 ``async with session.get(url, proxy=proxy_url) as resp:``）：:

        async with request_fallback(session, "GET", url, proxy_url=proxy_url, params=params) as resp:
            text = await resp.text()

    注意：返回的 ``resp`` 仅在 ``with`` 块内有效，离开块即释放连接。
    """
    guard_url(url)  # SSRF 守卫：禁止内网/保留地址与危险协议
    last_exc: Exception | None = None
    strategies = [None, proxy_url] if proxy_url else [None]
    for proxy in strategies:
        try:
            if method == "GET":
                cm = session.get(url, params=params, headers=headers, ssl=ssl, proxy=proxy, timeout=timeout)
            elif method == "POST":
                cm = session.post(
                    url,
                    params=params,
                    data=data,
                    json=json_body,
                    headers=headers,
                    ssl=ssl,
                    proxy=proxy,
                    timeout=timeout,
                )
            else:
                cm = session.request(
                    method,
                    url,
                    params=params,
                    data=data,
                    json=json_body,
                    headers=headers,
                    ssl=ssl,
                    proxy=proxy,
                    timeout=timeout,
                )
            resp = await cm.__aenter__()
        except (
            aiohttp.ClientConnectionError,
            aiohttp.ClientConnectorError,
            aiohttp.ClientSSLError,
            asyncio.TimeoutError,
        ) as e:
            last_exc = e
            if proxy is None and proxy_url:
                logger.warning("[net] 直连 %s 失败(%s)；切换代理重试", url, e)
                continue
            raise
        # 直连成功但被拦截(401/403/407) → 试代理
        if resp.status in (401, 403, 407) and proxy is None and proxy_url:
            await cm.__aexit__(None, None, None)
            last_exc = aiohttp.ClientResponseError(None, None, status=resp.status, message=f"HTTP {resp.status}")
            logger.warning("[net] 直连 %s 返回 %s；切换代理重试", url, resp.status)
            continue
        try:
            yield resp
        finally:
            await cm.__aexit__(None, None, None)
        return
    raise last_exc or RuntimeError(f"request_fallback: 所有策略均失败 for {url}")
