from __future__ import annotations

from typing import Any

from fastapi import Depends, HTTPException, Request, status

from backend.src.shared.core.auth import _SKIP_AUTH_IN_DEV, _is_localhost_request, get_current_user

PUBLIC_SKTIME_PERMISSIONS: set[str] = {"sktime:view"}


ROLE_PERMISSIONS: dict[str, set[str]] = {
    # R_SUPER：超级管理员，拥有全部权限（包括未来新增的所有权限）
    "R_SUPER": {
        "sktime:view",
        "sktime:train",
        "sktime:predict",
        "sktime:template:save",
        "sktime:template:share",
    },
    "admin": {
        "sktime:view",
        "sktime:train",
        "sktime:predict",
        "sktime:template:save",
        "sktime:template:share",
    },
    "analyst": {
        "sktime:view",
        "sktime:train",
        "sktime:predict",
        "sktime:template:save",
    },
    "viewer": {"sktime:view"},
    "SUPER_ADMIN": {
        "sktime:view",
        "sktime:train",
        "sktime:predict",
        "sktime:template:save",
        "sktime:template:share",
    },
}

# R_SUPER 拥有当前已定义的全部权限（用于权限检查兜底）
_ALL_KNOWN_PERMISSIONS: frozenset[str] = frozenset().union(*ROLE_PERMISSIONS.values())
# 确保 R_SUPER 真的拥有全部权限（动态合并）
ROLE_PERMISSIONS["R_SUPER"] = _ALL_KNOWN_PERMISSIONS


def _normalize_user(user: dict[str, Any]) -> dict[str, Any]:
    user_id = str(user.get("id") or user.get("sub") or "")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户未登录")

    # 角色提取优先级：app_metadata.role（单数，Supabase 自定义声明）
    # → app_metadata.roles（复数列表）→ user.role（Supabase 原生角色）
    # → user.roles（复数列表）
    roles = (
        user.get("app_metadata", {}).get("role")
        or user.get("app_metadata", {}).get("roles")
        or user.get("role")
        or user.get("roles")
        or []
    )
    if isinstance(roles, str):
        roles = [roles]
    tenant_id = user.get("tenant_id") or user.get("app_metadata", {}).get("tenant_id")
    return {
        "user_id": user_id,
        "tenant_id": str(tenant_id) if tenant_id else None,
        "roles": [str(role) for role in roles if role],
    }


async def get_sktime_identity(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return _normalize_user(user)


def check_sktime_permission(permission: str):
    # 本地开发模式：仅 localhost/127.0.0.1 请求跳过鉴权，局域网/公网请求走正常流程
    if _SKIP_AUTH_IN_DEV:

        async def dev_bypass(request: Request) -> dict[str, Any]:
            if not _is_localhost_request(request):
                # 非本地请求：不走 bypass，抛出 401 让客户端提供有效 JWT
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="局域网/公网访问需要认证，请提供有效的 Bearer Token",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            return {
                "user_id": "dev-user",
                "tenant_id": None,
                "roles": ["R_SUPER"],
            }

        return dev_bypass

    if permission in PUBLIC_SKTIME_PERMISSIONS:

        async def public_dependency() -> dict[str, Any]:
            return {
                "user_id": "public-sktime-user",
                "tenant_id": None,
                "roles": ["admin"],
            }

        return public_dependency

    async def dependency(identity: dict[str, Any] = Depends(get_sktime_identity)) -> dict[str, Any]:
        permissions: set[str] = set()
        for role in identity["roles"]:
            permissions.update(ROLE_PERMISSIONS.get(role, set()))
        if not identity["roles"]:
            permissions.update(ROLE_PERMISSIONS.get("admin", set()))
        if permission not in permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无 {permission} 权限（金融操作需合规授权）",
            )
        return identity

    return dependency


def extract_request_context(request: Request, identity: dict[str, Any]) -> dict[str, Any]:
    return {
        "user_id": identity["user_id"],
        "tenant_id": identity.get("tenant_id"),
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
    }
