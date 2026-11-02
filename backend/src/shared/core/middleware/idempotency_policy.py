"""写接口幂等键必带策略（C10）：显式声明哪些写接口必须带 ``X-Idempotency-Key``。

为什么需要它
────────────
``IdempotencyMiddleware`` 早已实现，但「哪些写接口必须带键」从未被定义——
中间件对「无键请求」一律零开销透传，等于这个去重能力是选答而非必答。
重复下单 / 重复创建策略这类操作，缺键重试会真出事。

本模块把策略变成**显式清单 + 判定函数**，中间件据此处决缺失键请求：
- ``REQUIRED_IDEMPOTENCY_PATHS``：必须带键的路由前缀集合（前缀匹配，避免逐路由维护）。
- 仅对写方法（POST/PUT/PATCH/DELETE）生效；GET 永不要求。
- 强制开关 ``IDEMPOTENCY_ENFORCE``（默认关）：开启后，命中必带清单却缺键的写请求
  返回 400 + ``IDEMPOTENCY_KEY_REQUIRED``；关闭时静默放行（保持现状，不立即打断前端）。

默认关是为了渐进式上线：**先把发键逻辑在前端就绪，再翻转开关强制**。
新增要求幂等的写接口，改 ``REQUIRED_IDEMPOTENCY_PATHS`` 一处即可。
"""

from __future__ import annotations

import urllib.parse

from backend.src.shared.core.config import settings

# 显式必带幂等键的路由前缀（按「重复创建/重复提交代价高」挑选的写重接口）。
# 前缀匹配："/api/orders" 同时命中 "/api/orders" 与 "/api/orders/123/cancel"。
REQUIRED_IDEMPOTENCY_PATHS: frozenset[str] = frozenset(
    {
        # 真库策略创建（重复创建代价高）。
        # ⚠️ 2026-11-02：原为 "/api/strategies"（内存假实现路由面），该面已下线，
        #    且前端一直走单数 "/api/strategy" → 旧前缀从未命中过任何真实请求。
        #    现指向真库路由；前缀匹配不会误伤 "/api/strategy-version/*"。
        "/api/strategy",
        "/api/orders",  # 下单（金融交易，重复下单灾难性）
        "/api/portfolios",  # 组合创建
        "/api/backtests",  # 回测任务提交
        "/api/alerts",  # 告警规则创建
        "/api/jobs",  # 作业提交（与 jobs 系统对齐）
    }
)

_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def is_enforcement_enabled() -> bool:
    """强制开关：默认关，开启后缺失键的必带写接口直接 400。"""
    return settings.IDEMPOTENCY_ENFORCE


def is_idempotency_required(method: str, path: str) -> bool:
    """判定某请求是否命中必带清单（仅写方法 + 前缀匹配）。"""
    if method not in _WRITE_METHODS:
        return False
    clean = urllib.parse.urlparse(path).path
    return any(clean == p or clean.startswith(p + "/") for p in REQUIRED_IDEMPOTENCY_PATHS)
