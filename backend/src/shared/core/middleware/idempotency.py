"""幂等中间件 — 写接口 X-Idempotency-Key 去重

交付文档《系统设计》§3.5.2 / §4.4.3 要求：所有写接口支持
`X-Idempotency-Key` 请求头，网络重试/客户端重放时返回首次响应，
避免重复创建资源。

行为：
- 仅对带 `X-Idempotency-Key` 头的 POST/PUT/PATCH/DELETE 生效
  （不带头的请求零开销、不拦截）
- 缓存键：`idempotency:{method}:{path}:{key}:{user|ip}`
- 命中缓存 → 直接返回首次响应，并附响应头 `X-Idempotency-Replayed: true`
- 同键并发请求：后到者等待首次请求完成后读取缓存
- 存储：REDIS_URL 存在时用 Redis（TTL 24h），否则进程内存（TTL 24h）

注意：响应体缓存上限 1MB，超限不缓存（只去重不缓存大文件响应）。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import threading
import time
import uuid

from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.src.shared.core.config import settings
from backend.src.shared.core.errors.codes import ErrorCode
from backend.src.shared.core.middleware.idempotency_policy import (
    is_enforcement_enabled,
    is_idempotency_required,
)

logger = logging.getLogger(__name__)

_IDEMPOTENT_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_TTL_SECONDS = 24 * 3600
_MAX_CACHE_BODY_BYTES = 1024 * 1024


class _MemoryStore:
    """线程安全的进程内幂等缓存。"""

    def __init__(self) -> None:
        self._data: dict[str, tuple[float, int, bytes, dict[str, str]]] = {}
        self._inflight: dict[str, threading.Event] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> tuple[int, bytes, dict[str, str]] | None:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expire_at, status, body, headers = item
            if time.time() > expire_at:
                del self._data[key]
                return None
            return status, body, headers

    def put(self, key: str, status: int, body: bytes, headers: dict[str, str]) -> None:
        with self._lock:
            self._data[key] = (time.time() + _TTL_SECONDS, status, body, headers)
            # 简易防膨胀：超过 5000 条清过期
            if len(self._data) > 5000:
                now = time.time()
                expired = [k for k, (exp, *_rest) in self._data.items() if now > exp]
                for k in expired:
                    del self._data[k]

    def acquire_inflight(self, key: str) -> tuple[bool, threading.Event | None]:
        """返回 (是否抢到首次执行权, 等待事件)。"""
        with self._lock:
            if key not in self._inflight:
                self._inflight[key] = threading.Event()
                return True, None
            return False, self._inflight[key]

    def release_inflight(self, key: str) -> None:
        with self._lock:
            ev = self._inflight.pop(key, None)
        if ev is not None:
            ev.set()


_memory_store = _MemoryStore()


def _redis_client():  # noqa: ANN202
    url = getattr(settings, "REDIS_URL", "")
    if not url:
        return None
    try:
        import redis

        client = redis.from_url(url, socket_connect_timeout=3, socket_timeout=3)
        client.ping()
        return client
    except Exception as e:  # noqa: BLE001
        logger.debug("[Idempotency] Redis 不可用，降级内存: %s", e)
        return None


def _build_key(request: Request, idem_key: str) -> str:
    user = getattr(request.state, "user_id", None) or (request.client.host if request.client else "unknown")
    raw = f"{request.method}:{request.url.path}:{idem_key}:{user}"
    return "idempotency:" + hashlib.sha256(raw.encode()).hexdigest()


class IdempotencyMiddleware:
    """用法：app.add_middleware(IdempotencyMiddleware)"""

    def __init__(self, app):
        self.app = app
        self._redis = None
        self._redis_checked = False

    def _get_redis(self):  # noqa: ANN202
        if not self._redis_checked:
            self._redis = _redis_client()
            self._redis_checked = True
        return self._redis

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        idem_key = request.headers.get("X-Idempotency-Key")
        is_write = request.method in _IDEMPOTENT_METHODS

        if not idem_key:
            # 缺键：命中必带清单且强制开关开启 → 400；否则零开销透传（保持现状）
            if is_write and is_idempotency_required(request.method, request.url.path) and is_enforcement_enabled():
                resp = JSONResponse(
                    status_code=400,
                    content={
                        "code": ErrorCode.IDEMPOTENCY_KEY_REQUIRED.value,
                        "message": "该写接口必须携带 X-Idempotency-Key 请求头（防止重复提交）",
                        "detail": {"header": "X-Idempotency-Key"},
                        "request_id": getattr(request.state, "request_id", "") or uuid.uuid4().hex,
                    },
                )
                await resp(scope, receive, send)
                return
            await self.app(scope, receive, send)
            return

        if not is_write:
            await self.app(scope, receive, send)
            return

        key = _build_key(request, idem_key)

        # 1) 缓存命中 → 重放
        cached = self._cache_get(key)
        if cached is not None:
            status, body, headers = cached
            headers = dict(headers)
            headers["X-Idempotency-Replayed"] = "true"
            resp = JSONResponse(
                content=json.loads(body.decode("utf-8")) if body else None,
                status_code=status,
                headers=headers,
            )
            await resp(scope, receive, send)
            return

        # 2) 并发同键：非首次执行者等待后重读缓存
        first, wait_ev = _memory_store.acquire_inflight(key)
        if not first and wait_ev is not None:
            # 等首次请求落库（最多 30s；在线程池等待，避免阻塞事件循环）
            got = await asyncio.to_thread(wait_ev.wait, 30)
            cached = self._cache_get(key) if got else None
            if cached is not None:
                status, body, headers = cached
                headers = dict(headers)
                headers["X-Idempotency-Replayed"] = "true"
                resp = JSONResponse(
                    content=json.loads(body.decode("utf-8")) if body else None,
                    status_code=status,
                    headers=headers,
                )
                await resp(scope, receive, send)
                return
            # 等待超时/无缓存 → 放行执行（保守策略，不阻塞业务）
            _memory_store.release_inflight(key)
            await self.app(scope, receive, send)
            return

        # 3) 首次执行：捕获响应并写缓存
        status_holder: dict[str, int] = {}
        body_chunks: list[bytes] = []

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
            elif message["type"] == "http.response.body":
                body_chunks.append(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            _memory_store.release_inflight(key)

        status = status_holder.get("status", 500)
        body = b"".join(body_chunks)
        # 只缓存 2xx/4xx 且体积可控的 JSON 响应
        if 200 <= status < 500 and 0 < len(body) <= _MAX_CACHE_BODY_BYTES:
            headers_out = {"Content-Type": "application/json"}
            try:
                json.loads(body.decode("utf-8"))
            except Exception:  # noqa: BLE001
                pass
            else:
                self._cache_put(key, status, body, headers_out)

    # ── 缓存后端抽象 ──────────────────────────────────────────────

    def _cache_get(self, key: str) -> tuple[int, bytes, dict[str, str]] | None:
        client = self._get_redis()
        if client is not None:
            try:
                raw = client.get(key)
                if raw:
                    item = json.loads(raw)
                    return item["status"], item["body"].encode(), item["headers"]
            except Exception as e:  # noqa: BLE001
                logger.debug("[Idempotency] redis get failed: %s", e)
        return _memory_store.get(key)

    def _cache_put(self, key: str, status: int, body: bytes, headers: dict[str, str]) -> None:
        _memory_store.put(key, status, body, headers)
        client = self._get_redis()
        if client is not None:
            try:
                client.setex(
                    key,
                    _TTL_SECONDS,
                    json.dumps({"status": status, "body": body.decode("utf-8"), "headers": headers}),
                )
            except Exception as e:  # noqa: BLE001
                logger.debug("[Idempotency] redis set failed: %s", e)
