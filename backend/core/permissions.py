"""
权限装饰器与注册表

提供：
  - PERM_REGISTRY  权限注册表（domain:resource:action）
  - @require_perm        同步装饰器
  - @require_perm_async   异步装饰器（推荐，FastAPI 路由 95% 是 async）
  - require_perm_or_403   手动调用工具

设计：
  - 默认放行（不强制新接口 403），靠 perm_lint.py CI 闸门强制新增
  - 超级管理员（role_code in {r_super, super_admin, service_role}）直接放行
  - 业务权限数据走 Supabase sys_role_button_permissions
  - 5 分钟内存缓存（避免每次 RPC 一次）
"""
from __future__ import annotations

import asyncio
import functools
import logging
import time
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Optional, Set, Union

from fastapi import HTTPException, status

logger = logging.getLogger(__name__)

# ── 常量 ──────────────────────────────────────────────────────────────────────

# 角色码大小写不敏感，存为小写比较
SUPER_ROLE_CODES: Set[str] = {"r_super", "super_admin", "service_role"}

# 5 分钟缓存 TTL
CACHE_TTL_SECONDS: int = 5 * 60


# ── 权限注册表 ────────────────────────────────────────────────────────────────

# 启动时由 sync_perm_registry.py 同步到 Supabase iam_permissions 表
# 这里只保留「已知权限全集」用于 lint 与单元测试
# 启动时由 sync_perm_registry.py 同步（也可直接 import 此模块后手动 register_perm）
# 内置一份最小子集用于开发期；sync 工具会覆盖/补充
PERM_REGISTRY: Dict[str, Dict[str, Any]] = {
    # iam 域
    "iam:auth:refreshPerms": {"code": "iam:auth:refreshPerms", "domain": "iam", "resource": "auth", "action": "refreshPerms", "method": "POST", "path": "/api/v1/iam/auth/refresh-perms"},
    "iam:api:login":         {"code": "iam:api:login",         "domain": "iam", "resource": "api",   "action": "login",         "method": "POST", "path": "/api/v1/iam/auth/login"},
    "iam:user:add":          {"code": "iam:user:add",          "domain": "iam", "resource": "user",  "action": "add",           "method": "POST", "path": "/api/v1/iam/users"},
    "iam:role:add":          {"code": "iam:role:add",          "domain": "iam", "resource": "role",  "action": "add",           "method": "POST", "path": "/api/v1/iam/roles"},
}


def register_perm(code: str, *, domain: str, resource: str, action: str, method: str = "POST", path: str = "") -> None:
    """注册一条权限（被 sync_perm_registry.py 调用）"""
    PERM_REGISTRY[code] = {
        "code": code,
        "domain": domain,
        "resource": resource,
        "action": action,
        "method": method,
        "path": path,
    }


def get_registry() -> List[Dict[str, Any]]:
    """获取全量注册表（按 code 排序）"""
    return sorted(PERM_REGISTRY.values(), key=lambda x: x["code"])


# ── 缓存 ──────────────────────────────────────────────────────────────────────

# role_code -> (timestamp, set[perm_code])
_perm_cache: Dict[str, tuple] = {}


def _cache_get(role_code: str) -> Optional[Set[str]]:
    entry = _perm_cache.get(role_code)
    if not entry:
        return None
    ts, perms = entry
    if time.time() - ts > CACHE_TTL_SECONDS:
        return None
    return perms


def _cache_set(role_code: str, perms: Set[str]) -> None:
    _perm_cache[role_code] = (time.time(), perms)


def clear_cache(role_code: Optional[str] = None) -> None:
    """清理缓存；不传 role_code 则清全部"""
    if role_code is None:
        _perm_cache.clear()
    else:
        _perm_cache.pop(role_code, None)


# ── 解析当前用户 ──────────────────────────────────────────────────────────────

def _extract_role_code(user: Any) -> Optional[str]:
    """兼容多种用户结构：dict / pydantic / 任意含 role_code 字段的对象。

    读取顺序（先 dict 后属性）：
    1. role_code / roleCode / role（顶层）
    2. app_metadata.role（Supabase 标准结构）
    3. 对象属性反射（pydantic / dataclass / 普通对象）
    """
    if user is None:
        return None
    if isinstance(user, dict):
        rc = user.get("role_code") or user.get("roleCode") or user.get("role")
        if rc:
            return rc
        am = user.get("app_metadata")
        if isinstance(am, dict):
            return am.get("role")
        return None
    # pydantic / dataclass / 普通对象
    for attr in ("role_code", "roleCode", "role"):
        v = getattr(user, attr, None)
        if v:
            return v
    am = getattr(user, "app_metadata", None)
    if isinstance(am, dict):
        return am.get("role")
    return None


def _is_super(user: Any) -> bool:
    rc = _extract_role_code(user)
    if not rc:
        return False
    return str(rc).lower() in SUPER_ROLE_CODES


# ── 业务权限查询 ──────────────────────────────────────────────────────────────

def fetch_user_button_perms_sync(role_code: str) -> Set[str]:
    """
    同步获取角色按钮权限码。

    实现说明：真实环境通过 Supabase RPC 查询 sys_role_button_permissions。
    在本文件内不直接 import supabase（保持 pure），调用方可在 app 启动时
    注入 client；找不到 client 时返回空集（默认放行）。
    """
    cached = _cache_get(role_code)
    if cached is not None:
        return cached

    client = _get_supabase_client()
    if client is None:
        # 无 client 时默认放行（开发期体验）
        logger.debug("[permissions] no supabase client, skip perm check for role=%s", role_code)
        return set()

    try:
        # 真实查询：先按 role_code 查 roles.id，再查 sys_role_button_permissions
        # 这里保留原 Supabase 调用语义，懒加载 import
        result = (
            client.from_("roles")
            .select("id")
            .eq("role_code", role_code)
            .single()
            .execute()
        )
        if not result.data:
            return set()
        role_id = result.data["id"]
        perms_result = (
            client.from_("sys_role_button_permissions")
            .select("button_key")
            .eq("role_id", role_id)
            .execute()
        )
        perms: Set[str] = {row["button_key"] for row in (perms_result.data or [])}
        _cache_set(role_code, perms)
        return perms
    except Exception as exc:  # noqa: BLE001
        logger.warning("[permissions] fetch perms failed for role=%s: %s", role_code, exc)
        return set()


async def fetch_user_button_perms_async(role_code: str) -> Set[str]:
    cached = _cache_get(role_code)
    if cached is not None:
        return cached

    # 异步 I/O：在线程池中跑同步实现
    loop = asyncio.get_event_loop()
    perms = await loop.run_in_executor(None, fetch_user_button_perms_sync, role_code)
    return perms


# 全局 client 注入点（启动期由 app_factory 注入）
_supabase_client = None


def set_supabase_client(client: Any) -> None:
    """注入 supabase client（启动期调用一次）"""
    global _supabase_client
    _supabase_client = client
    clear_cache()


def _get_supabase_client() -> Any:
    return _supabase_client


# ── 核心校验 ──────────────────────────────────────────────────────────────────

# Q2 决策（2026-07-09）：默认放行策略
#   - perm_key 未注册到 PERM_REGISTRY → 200 + warn（不阻断业务，靠 lint 强制新增）
#   - perm_key 已注册但角色无该 button_key → 403
#   - perm_key 已注册且角色命中 → 200
# 设计原因：存量 148 个写接口不能"一夜 403"，靠 perm_lint.py --strict 在 CI 闸门
# 强制新接口必须挂装饰器；存量通过 T1.x 阶段逐批补齐。
DEFAULT_ALLOW_UNREGISTERED: bool = True


def _warn_unregistered_perm(perm: str) -> None:
    """未注册 perm_key：记 warn 日志，不阻断请求"""
    if perm not in PERM_REGISTRY:
        logger.warning(
            "[permissions] UNREGISTERED perm_key=%s（默认放行，靠 perm_lint 强制新增）",
            perm,
        )


def check_perm_or_raise(user: Any, perm: str) -> None:
    """手动校验：失败抛 HTTPException(403)"""
    if _is_super(user):
        return
    # Q2 默认放行：未注册 perm_key 走 warn 路径（必须在 role_code 检查之前，因为 user 可能为 None）
    if DEFAULT_ALLOW_UNREGISTERED and perm not in PERM_REGISTRY:
        _warn_unregistered_perm(perm)
        return
    role_code = _extract_role_code(user)
    if not role_code:
        # 无角色信息（未登录）→ 由 get_current_user 拦截；这里兜底拒绝
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")
    perms = fetch_user_button_perms_sync(str(role_code))
    if perm not in perms:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")


async def check_perm_or_raise_async(user: Any, perm: str) -> None:
    if _is_super(user):
        return
    # Q2 默认放行：未注册 perm_key 走 warn 路径（必须在 role_code 检查之前，因为 user 可能为 None）
    if DEFAULT_ALLOW_UNREGISTERED and perm not in PERM_REGISTRY:
        _warn_unregistered_perm(perm)
        return
    role_code = _extract_role_code(user)
    if not role_code:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")
    perms = await fetch_user_button_perms_async(str(role_code))
    if perm not in perms:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"权限不足：{perm}")


# ── 装饰器 ────────────────────────────────────────────────────────────────────

def require_perm(perm: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    同步装饰器。

    用法：
        @router.post("/foo")
        @require_perm("system:role:add")
        def add_role(payload: RoleIn, user = Depends(get_current_user)):
            ...
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            user = _resolve_user_arg(args, kwargs)
            check_perm_or_raise(user, perm)
            return func(*args, **kwargs)
        return wrapper
    return decorator


def require_perm_async(perm: str) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]]:
    """
    异步装饰器（推荐）。

    用法：
        @router.post("/foo")
        @require_perm_async("system:role:add")
        async def add_role(payload: RoleIn, user = Depends(get_current_user)):
            ...
    """
    def decorator(func: Callable[..., Awaitable[Any]]) -> Callable[..., Awaitable[Any]]:
        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            user = _resolve_user_arg(args, kwargs)
            await check_perm_or_raise_async(user, perm)
            return await func(*args, **kwargs)
        return wrapper
    return decorator


# 用户参数名候选（兼容 user / _user / current_user / *_user）
_USER_KW_NAMES = ("user", "_user", "current_user", "auth_user", "principal")


def _resolve_user_arg(args: tuple, kwargs: dict) -> Any:
    """从函数参数中解析 user 对象。兼容命名风格差异（_user / user / current_user）。"""
    # 1) 关键字参数：直接按候选名查
    for name in _USER_KW_NAMES:
        if name in kwargs:
            return kwargs[name]
    # 2) 位置参数：找第一个 dict 且包含 role 字段（或 pydantic 对象）
    for a in args:
        if isinstance(a, dict) and (
            "role" in a or "role_code" in a or "roleCode" in a
            or "app_metadata" in a or "sub" in a or "email" in a
        ):
            return a
        if hasattr(a, "role_code") or hasattr(a, "role") or hasattr(a, "roleCode"):
            return a
    # 3) 兜底：kwargs 里扫所有 *_user 命名
    for k, v in kwargs.items():
        if k.endswith("_user") or k == "user":
            return v
    return None


# ── 工具函数 ──────────────────────────────────────────────────────────────────

def require_perm_or_403(user: Any, perm: str) -> None:
    """在 handler 体内手动调用（装饰器不可用场景）"""
    check_perm_or_raise(user, perm)


def list_perms_for_role(role_code: str) -> List[str]:
    """供测试 / 调试用"""
    return sorted(fetch_user_button_perms_sync(role_code))


def is_valid_perm_code(code: str) -> bool:
    """校验权限码格式：domain:resource:action
    domain 允许小写字母数字 + 下划线 + 连字符（兼容 code_generator / futures_discount）
    resource/action 允许字母数字 + 下划线（兼容 camelCase 与 snake_case）
    """
    import re
    pattern = re.compile(r"^[a-z][a-z0-9_-]*:[a-zA-Z][\w-]*:[a-zA-Z][\w-]*$")
    return bool(pattern.match(code))
