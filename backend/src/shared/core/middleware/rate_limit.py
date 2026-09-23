"""
请求限流中间件（吸收 Go Server 精华）

基于令牌桶算法的请求限流实现，支持：
- 基于 IP 的限流
- 基于用户的限流
- 基于 Token 的限流
- 自动清理过期记录
- Redis 分布式限流（可选，跨进程共享）
- 优雅降级：Redis 不可用时自动回退到内存模式

使用方式：
    from backend.src.shared.core.middleware.rate_limit import RateLimiter, rate_limit_dependency

    # 方式1: 使用中间件（全局限流）
    app = FastAPI()
    rate_limiter = RateLimiter(rate=100, burst=200)  # 每秒100请求，突发200
    app.middleware("http")(rate_limiter.middleware)

    # 方式2: 使用依赖注入（路由级限流）
    @router.post("/users", dependencies=[Depends(rate_limit_dependency(rate=10, burst=20))])
    async def create_user():
        ...

    # 方式3: 登录接口专用限流
    login_limiter = RateLimiter(rate=5, burst=10, ttl=300)  # 5分钟内最多10次
    @router.post("/login", dependencies=[Depends(login_limiter.as_dependency(key_func=get_login_key))])
    async def login():
        ...
"""

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Union

from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.src.shared.core.config import settings
from backend.src.shared.core.responses import rate_limited

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    import redis as _redis_pkg

# 限流器公共类型（内存版 / Redis 版）
RateLimiterProtocol = Union["TokenBucketRateLimiter", "RedisRateLimiter"]


# ── 令牌桶算法实现 ─────────────────────────────────────────────────────────────


@dataclass
class TokenBucket:
    """
    令牌桶

    Attributes:
        tokens: 当前令牌数
        last_update: 上次更新时间戳
        rate: 令牌生成速率（每秒）
        burst: 桶容量
    """

    tokens: float
    last_update: float
    rate: float
    burst: int


class TokenBucketRateLimiter:
    """
    令牌桶限流器（内存版）

    基于令牌桶算法的内存限流实现，支持：
    - 自动补充令牌
    - 突发流量处理
    - TTL 自动清理
    - 线程安全
    """

    def __init__(
        self,
        rate: float = 100,
        burst: int = 200,
        ttl: int = 300,
        max_entries: int = 10000,
        cleanup_interval: int = 120,
    ):
        """
        初始化限流器

        Args:
            rate: 每秒生成的令牌数（默认 100）
            burst: 令牌桶容量（默认 200）
            ttl: 记录过期时间（秒，默认 5 分钟）
            max_entries: 最大记录数（默认 10000）
            cleanup_interval: 清理间隔（秒，默认 2 分钟）
        """
        self.rate = rate
        self.burst = burst
        self.ttl = ttl
        self.max_entries = max_entries

        # 存储格式: {key: TokenBucket}
        self._buckets: dict[str, TokenBucket] = {}
        self._lock = threading.RLock()

        # 启动后台清理线程
        self._cleanup_interval = cleanup_interval
        self._stop_cleanup = threading.Event()
        self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
        self._cleanup_thread.start()

        logger.info(f"[RateLimiter] 内存后端: rate={rate}/s, burst={burst}, ttl={ttl}s")
        if max_entries >= 10000:
            logger.info(
                "[RateLimiter] [WARN] 内存令牌桶：进程重启后状态丢失，"
                "多 Worker 部署时各进程独立限流（总容量=单进程×Worker数）。"
                "如需跨进程共享，请配置 REDIS_URL 启用 Redis 后端。"
            )

    def _cleanup_loop(self):
        """后台清理线程"""
        while not self._stop_cleanup.wait(self._cleanup_interval):
            try:
                self.cleanup()
            except Exception as e:
                logger.error(f"[RateLimiter] Cleanup error: {e}")

    def cleanup(self):
        """清理过期记录"""
        now = time.time()
        expired_keys = []

        with self._lock:
            for key, bucket in self._buckets.items():
                # 如果令牌已用尽且超过 TTL 未使用，或超过 2 倍 TTL 无论令牌状态
                if (bucket.tokens <= 0 and (now - bucket.last_update) > self.ttl) or (now - bucket.last_update) > (
                    self.ttl * 2
                ):
                    expired_keys.append(key)

            for key in expired_keys:
                del self._buckets[key]

            if expired_keys:
                logger.debug(f"[RateLimiter] Cleaned up {len(expired_keys)} expired entries")

    def allow(self, key: str, tokens: int = 1) -> bool:
        """
        检查是否允许通过

        Args:
            key: 限流键（如 IP、用户ID）
            tokens: 消耗的令牌数

        Returns:
            bool: True 表示允许，False 表示被限流
        """
        now = time.time()

        with self._lock:
            # 获取或创建桶
            if key not in self._buckets:
                # 如果超过最大记录数，先清理
                if len(self._buckets) >= self.max_entries:
                    self._cleanup_locked(now)

                    # 清理后仍超过，移除最旧的（O(n) 扫描，替换为字典迭代器顺序）
                    if len(self._buckets) >= self.max_entries:
                        oldest_key = next(iter(self._buckets))
                        del self._buckets[oldest_key]

                self._buckets[key] = TokenBucket(
                    tokens=float(self.burst),
                    last_update=now,
                    rate=self.rate,
                    burst=self.burst,
                )

            bucket = self._buckets[key]

            # 补充令牌
            elapsed = now - bucket.last_update
            bucket.tokens = min(bucket.burst, bucket.tokens + elapsed * bucket.rate)
            bucket.last_update = now

            # 检查是否足够
            if bucket.tokens >= tokens:
                bucket.tokens -= tokens
                return True
            return False

    def _cleanup_locked(self, now: float):
        """在持有锁的情况下清理（内部使用）"""
        expired_keys = []
        for key, bucket in self._buckets.items():
            if (now - bucket.last_update) > self.ttl:
                expired_keys.append(key)

        for key in expired_keys:
            del self._buckets[key]

    def get_remaining(self, key: str) -> tuple[int, float]:
        """
        获取剩余令牌数

        Args:
            key: 限流键

        Returns:
            tuple: (剩余令牌数, 距离下次补充的时间)
        """
        now = time.time()

        with self._lock:
            if key not in self._buckets:
                return self.burst, 0.0

            bucket = self._buckets[key]

            # 补充令牌
            elapsed = now - bucket.last_update
            current_tokens = min(bucket.burst, bucket.tokens + elapsed * bucket.rate)

            # 计算距离下次令牌生成的时间
            if current_tokens >= bucket.burst:
                wait_time = 0.0
            else:
                tokens_needed = 1.0 - (current_tokens - int(current_tokens))
                wait_time = tokens_needed / bucket.rate

            return int(current_tokens), wait_time

    def reset(self, key: str):
        """重置指定键的限流状态"""
        with self._lock:
            if key in self._buckets:
                del self._buckets[key]

    def stop(self):
        """停止限流器"""
        self._stop_cleanup.set()
        self._cleanup_thread.join(timeout=5)
        logger.info("[RateLimiter] Stopped")


# ── Redis 分布式限流器 ──────────────────────────────────────────────────────────


# Lua 令牌桶脚本（原子操作，保证并发安全）
_TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local burst = tonumber(ARGV[2])
local consume = tonumber(ARGV[3])
local now = tonumber(ARGV[4])
local ttl = tonumber(ARGV[5])

-- 获取当前桶状态
local data = redis.call('HMGET', key, 'tokens', 'last_update')
local tokens = tonumber(data[1])
local last_update = tonumber(data[2])

-- 如果 key 不存在，初始化满桶
if tokens == nil then
    tokens = burst
    last_update = now
end

-- 补充令牌
local elapsed = now - last_update
if elapsed > 0 then
    tokens = math.min(burst, tokens + elapsed * rate)
    last_update = now
end

-- 检查是否足够
local allowed = 0
local remaining = tokens
if tokens >= consume then
    tokens = tokens - consume
    allowed = 1
    remaining = tokens
end

-- 更新桶状态并设置 TTL
redis.call('HMSET', key, 'tokens', tokens, 'last_update', last_update)
redis.call('EXPIRE', key, ttl)

-- 计算等待时间
local wait_time = 0
if remaining < burst and remaining < 1 then
    wait_time = (1 - remaining) / rate
end

return {allowed, remaining, wait_time}
"""

# Lua 查询脚本（不消耗令牌，仅查看剩余数量）
_TOKEN_BUCKET_QUERY_LUA = """
local key = KEYS[1]
local rate = tonumber(ARGV[1])
local burst = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local data = redis.call('HMGET', key, 'tokens', 'last_update')
local tokens = tonumber(data[1])
local last_update = tonumber(data[2])

if tokens == nil then
    return {burst, 0}
end

-- 补充令牌（只读，不写入）
local elapsed = now - last_update
local current_tokens = math.min(burst, tokens + elapsed * rate)

local wait_time = 0
if current_tokens < burst and current_tokens < 1 then
    wait_time = (1 - current_tokens) / rate
end

return {math.floor(current_tokens), wait_time}
"""


class RedisRateLimiter:
    """
    Redis 分布式令牌桶限流器

    特性：
    - 跨进程共享令牌桶状态（多 Worker / 多实例部署）
    - Lua 脚本保证原子性（无竞态条件）
    - 惰性连接：首次请求时才连接 Redis
    - 优雅降级：Redis 不可用时自动回退到内存模式
    - 进程重启不丢失状态（Redis 持久化）

    Redis 数据结构：
    - Key: art:ratelimit:{key}
    - Value: Hash {tokens: float, last_update: float}
    - TTL: 由限流器 ttl 参数控制
    """

    def __init__(
        self,
        rate: float = 100,
        burst: int = 200,
        ttl: int = 300,
        redis_url: str = "",
        key_prefix: str = "art:ratelimit:",
    ):
        self.rate = rate
        self.burst = burst
        self.ttl = ttl
        self._redis_url = redis_url
        self._key_prefix = key_prefix

        # 惰性 Redis 客户端
        self._client: _redis_pkg.Redis | None = None
        self._available: bool | None = None  # None=未检测, True=可用, False=不可用
        self._lock = threading.Lock()

        # 降级用的内存 fallback（Redis 不可用时使用）
        self._fallback = TokenBucketRateLimiter(rate=rate, burst=burst, ttl=ttl, max_entries=5000)

        logger.info(
            f"[RateLimiter] Redis 后端配置: rate={rate}/s, burst={burst}, ttl={ttl}s, "
            f"redis_url={redis_url.split('@')[-1] if '@' in redis_url else redis_url}"
        )

    def _ensure_client(self) -> "_redis_pkg.Redis | None":
        """惰性初始化 Redis 连接，失败时标记为不可用"""
        if self._available is False:
            return None
        if self._client is not None:
            return self._client
        with self._lock:
            if self._client is not None or self._available is False:
                return self._client
            try:
                import redis as _redis_mod

                self._client = _redis_mod.from_url(
                    self._redis_url,
                    socket_connect_timeout=3,
                    socket_timeout=3,
                    decode_responses=False,  # Lua 返回需要 bytes 处理
                )
                self._client.ping()
                self._available = True
                logger.info("[RateLimiter] Redis 连接成功，跨进程限流已启用")
            except Exception as e:
                self._available = False
                self._client = None
                logger.warning(f"[RateLimiter] Redis 不可用，降级为内存限流: {e}")
        return self._client

    def _redis_key(self, key: str) -> str:
        """生成 Redis key"""
        return f"{self._key_prefix}{key}"

    def allow(self, key: str, tokens: int = 1) -> bool:
        """
        检查是否允许通过（Redis 原子操作或内存 fallback）

        Args:
            key: 限流键
            tokens: 消耗的令牌数

        Returns:
            bool: True 表示允许，False 表示被限流
        """
        client = self._ensure_client()
        if client is None:
            return self._fallback.allow(key, tokens)

        try:
            now = time.time()
            result = client.eval(
                _TOKEN_BUCKET_LUA,
                1,
                self._redis_key(key),
                str(self.rate),
                str(self.burst),
                str(tokens),
                str(now),
                str(self.ttl),
            )
            # result = [allowed (int), remaining (float), wait_time (float)]
            allowed = int(result[0])
            return allowed == 1
        except Exception as e:
            logger.warning(f"[RateLimiter] Redis eval 失败，降级到内存: {e}")
            self._available = False
            self._client = None
            return self._fallback.allow(key, tokens)

    def get_remaining(self, key: str) -> tuple[int, float]:
        """
        获取剩余令牌数

        Args:
            key: 限流键

        Returns:
            tuple: (剩余令牌数, 距离下次补充的时间)
        """
        client = self._ensure_client()
        if client is None:
            return self._fallback.get_remaining(key)

        try:
            now = time.time()
            result = client.eval(
                _TOKEN_BUCKET_QUERY_LUA,
                1,
                self._redis_key(key),
                str(self.rate),
                str(self.burst),
                str(now),
            )
            # result = [remaining_tokens (int), wait_time (float)]
            remaining = int(result[0])
            wait_time = float(result[1])
            return remaining, wait_time
        except Exception as e:
            logger.warning(f"[RateLimiter] Redis query 失败，降级到内存: {e}")
            self._available = False
            self._client = None
            return self._fallback.get_remaining(key)

    def reset(self, key: str):
        """重置指定键的限流状态"""
        client = self._ensure_client()
        if client is None:
            self._fallback.reset(key)
            return
        try:
            client.delete(self._redis_key(key))
        except Exception as e:
            logger.warning(f"[RateLimiter] Redis delete 失败: {e}")
            self._fallback.reset(key)

    def stop(self):
        """停止限流器（关闭 Redis 连接 + 内存 fallback）"""
        self._fallback.stop()
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                logger.exception("Unexpected error in rate_limit")

                pass
        logger.info("[RateLimiter] Redis 后端已停止")


# ── 工厂函数 ────────────────────────────────────────────────────────────────────


def create_rate_limiter(
    rate: float = 100,
    burst: int = 200,
    ttl: int = 300,
    redis_url: str | None = None,
) -> RateLimiterProtocol:
    """
    创建限流器（自动选择后端）

    根据配置自动选择：
    - REDIS_URL 存在 → RedisRateLimiter（跨进程共享）
    - REDIS_URL 为空 → TokenBucketRateLimiter（内存模式）

    Args:
        rate: 每秒令牌数
        burst: 桶容量
        ttl: 过期时间（秒）
        redis_url: Redis URL（None 则从 settings 读取）

    Returns:
        限流器实例（TokenBucketRateLimiter 或 RedisRateLimiter）
    """
    url = redis_url if redis_url is not None else settings.REDIS_URL
    if url:
        return RedisRateLimiter(
            rate=rate,
            burst=burst,
            ttl=ttl,
            redis_url=url,
        )
    return TokenBucketRateLimiter(rate=rate, burst=burst, ttl=ttl)


# ── 限流键函数 ─────────────────────────────────────────────────────────────────


def get_remote_address(request: Request) -> str:
    """获取客户端 IP 地址"""
    # 优先从 X-Forwarded-For 获取（反向代理场景）
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()

    # 其次从 X-Real-IP 获取
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip

    # 最后从客户端地址获取
    if request.client:
        return request.client.host

    return "unknown"


def get_user_id(request: Request) -> str:
    """获取用户 ID（从 JWT token）"""
    # 从 request.state 获取（由 auth 中间件设置）
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        return str(user_id)

    # 回退到 IP
    return get_remote_address(request)


def get_token_key(request: Request) -> str:
    """获取 Token 键"""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        # 使用 token 的前16位作为键
        return f"token:{token[:16]}"
    return f"anon:{get_remote_address(request)}"


def get_login_key(request: Request) -> str:
    """获取登录接口限流键（基于 IP + User-Agent）"""
    ip = get_remote_address(request)
    ua = request.headers.get("User-Agent", "unknown")
    # 使用 UA 哈希的一部分来区分不同浏览器
    ua_hash = str(hash(ua))[-8:]
    return f"login:{ip}:{ua_hash}"


# ── 全局限流器实例 ──────────────────────────────────────────────────────────────


# 全局限流器（自动选择 Redis / 内存后端）
_global_limiter = create_rate_limiter(
    rate=100,  # 每秒100请求
    burst=200,  # 突发200
    ttl=300,  # 5分钟无活动后清理
)

# 登录限流器（更严格）
_login_limiter = create_rate_limiter(
    rate=5,  # 每秒5请求
    burst=10,  # 突发10
    ttl=300,  # 5分钟
)


# ── FastAPI 中间件 ──────────────────────────────────────────────────────────────


class RateLimitMiddleware:
    """
    限流中间件

    用法:
        app = FastAPI()
        app.add_middleware(RateLimitMiddleware, limiter=_global_limiter)
    """

    def __init__(self, app, limiter: RateLimiterProtocol = None, key_func: Callable[[Request], str] = None):
        self.app = app
        self.limiter = limiter or _global_limiter
        self.key_func = key_func or get_remote_address

    async def __call__(self, scope, receive, send):
        # 只对 HTTP 请求做限流；WebSocket / lifespan 等直接透传
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        from starlette.requests import Request as _Req

        request = _Req(scope, receive)

        key = self.key_func(request)
        if not self.limiter.allow(key):
            logger.warning(f"[RateLimit] Blocked: {key}")
            response = JSONResponse(
                status_code=429,
                content=rate_limited(
                    message="请求过于频繁，请稍后再试",
                    trace_id=request.headers.get("X-Request-ID"),
                ),
                headers={
                    "Retry-After": "60",
                    "X-RateLimit-Limit": str(self.limiter.burst),
                    "X-RateLimit-Remaining": "0",
                },
            )
            await response(scope, receive, send)
            return

        # 预计算 RateLimit 响应头（在请求处理前获取 remaining，避免在 send 阶段加锁）
        _limiter = self.limiter
        _key = key
        _burst_bytes = str(_limiter.burst).encode()
        try:
            _remaining, _ = _limiter.get_remaining(_key)
            _remaining_bytes = str(_remaining).encode()
        except Exception:
            logger.exception("Unexpected error in rate_limit")

            _remaining_bytes = b"0"

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                # 优化：直接在字节列表上追加，避免 dict() 转换
                raw_headers = message.get("headers", [])
                # 检查是否已存在 RateLimit 头，存在则替换
                new_headers = []
                limit_set = False
                remaining_set = False
                for h_name, h_value in raw_headers:
                    if h_name == b"x-ratelimit-limit":
                        new_headers.append((h_name, _burst_bytes))
                        limit_set = True
                    elif h_name == b"x-ratelimit-remaining":
                        new_headers.append((h_name, _remaining_bytes))
                        remaining_set = True
                    else:
                        new_headers.append((h_name, h_value))
                if not limit_set:
                    new_headers.append((b"x-ratelimit-limit", _burst_bytes))
                if not remaining_set:
                    new_headers.append((b"x-ratelimit-remaining", _remaining_bytes))
                message["headers"] = new_headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


# ── 依赖注入函数 ────────────────────────────────────────────────────────────────


def rate_limit_dependency(
    rate: float = 100,
    burst: int = 200,
    ttl: int = 300,
    key_func: Callable[[Request], str] = None,
):
    """
    创建限流依赖注入

    Args:
        rate: 每秒请求数
        burst: 突发容量
        ttl: 过期时间
        key_func: 键提取函数

    Returns:
        依赖函数

    Example:
        @router.post("/users", dependencies=[Depends(rate_limit_dependency(rate=10, burst=20))])
        async def create_user():
            ...
    """
    # 复用全局实例（默认配置时），避免为每个路由创建独立令牌桶字典
    if rate == 100 and burst == 200 and ttl == 300 and key_func is None:
        limiter = _global_limiter
    elif rate == 5 and burst == 10 and ttl == 300 and key_func is None:
        limiter = _login_limiter
    else:
        limiter = create_rate_limiter(rate=rate, burst=burst, ttl=ttl)
    key_func = key_func or get_remote_address

    async def dependency(request: Request):
        key = key_func(request)

        if not limiter.allow(key):
            return JSONResponse(
                status_code=429,
                content=rate_limited(
                    message="请求过于频繁，请稍后再试",
                    trace_id=request.headers.get("X-Request-ID"),
                ),
                headers={"Retry-After": "60"},
            )

        # 将剩余请求数注入 request.state
        remaining, wait_time = limiter.get_remaining(key)
        request.state.rate_limit_remaining = remaining
        request.state.rate_limit_wait = wait_time

        return request

    return dependency


def login_rate_limit_dependency():
    """
    登录接口专用限流依赖

    Example:
        @router.post("/login", dependencies=[Depends(login_rate_limit_dependency())])
        async def login():
            ...
    """
    return rate_limit_dependency(
        rate=5,
        burst=10,
        ttl=300,
        key_func=get_login_key,
    )


# ── 便捷访问器 ─────────────────────────────────────────────────────────────────


def get_global_limiter() -> RateLimiterProtocol:
    """获取全局限流器实例"""
    return _global_limiter


def get_login_limiter() -> RateLimiterProtocol:
    """获取登录限流器实例"""
    return _login_limiter


def check_rate_limit(key: str, limiter: RateLimiterProtocol = None) -> tuple[bool, int]:
    """
    检查限流状态（用于视图函数内部）

    Args:
        key: 限流键
        limiter: 限流器实例，默认使用全局限流器

    Returns:
        tuple: (是否允许, 剩余请求数)
    """
    limiter = limiter or _global_limiter
    remaining, _ = limiter.get_remaining(key)
    allowed = limiter.allow(key)
    return allowed, remaining
