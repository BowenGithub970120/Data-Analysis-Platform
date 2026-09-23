"""IAM 身份认证上下文 - 领域服务"""

import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt as _jwt

from backend.src.shared.core.config import settings

logger = logging.getLogger(__name__)

from ..domain.entities import FieldPerm, User
from ..domain.repositories import PermissionRepository, RoleRepository

# JWT 签名密钥（与 Supabase AuthMiddleware 共享，确保 IAM token 被主鉴权链接受）
_JWT_SECRET: str | None = settings.JWT_SECRET or None
_JWT_ALGORITHM = "HS256"
_IS_PRODUCTION: bool = os.getenv("APP_ENV", "").strip().lower() in ("production", "prod")
_is_fake_secret: bool = _JWT_SECRET is not None and (len(_JWT_SECRET) < 64 and "-" in _JWT_SECRET)


class AuthService:
    """
    认证服务

    处理用户认证相关的领域逻辑。
    """

    @staticmethod
    def authenticate(user: User, password: str) -> bool:
        """
        验证用户凭证

        Args:
            user: 用户实体
            password: 待验证密码

        Returns:
            是否验证成功
        """
        if not user.is_active:
            return False
        return user.verify_password(password)

    @staticmethod
    def generate_token(user: User, expires_delta: timedelta | None = None) -> str:
        """
        生成 Supabase 兼容 JWT 访问令牌

        使用与 AuthMiddleware 共享的 SUPABASE_JWT_SECRET 签名，
        确保 IAM 登录产出的 token 能被主鉴权链接受。
        若 JWT_SECRET 未配置，在非生产环境回退到 base64 格式（仅开发用）。

        Args:
            user: 用户实体
            expires_delta: 过期时间增量

        Returns:
            JWT 令牌字符串
        """
        if expires_delta is None:
            expires_delta = timedelta(hours=24)

        now = datetime.now(timezone.utc)
        exp_time = now + expires_delta

        payload: dict[str, Any] = {
            "sub": user.id,
            "email": user.email,
            "aud": "authenticated",
            "role": "authenticated",
            "iat": int(now.timestamp()),
            "exp": int(exp_time.timestamp()),
            # 自定义 claims：IAM 角色信息
            "app_metadata": {
                "iam_roles": user.roles,
                "iam_username": user.username,
                "iam_superuser": user.is_superuser,
            },
        }

        if _JWT_SECRET and not _is_fake_secret:
            return _jwt.encode(payload, _JWT_SECRET, algorithm=_JWT_ALGORITHM)

        if _IS_PRODUCTION:
            raise RuntimeError(
                "生产环境拒绝生成未签名的 IAM 令牌。请配置 JWT_SECRET（与 Supabase 共享的 HS256 密钥）。"
            )

        # 开发回退：base64 JSON（开发环境 AuthMiddleware 跳过验证）
        logger.warning("开发环境：JWT_SECRET 未配置或为占位值，回退到 base64 令牌（仅开发可用）")
        import base64
        import json

        payload_for_fallback = {
            "sub": user.id,
            "username": user.username,
            "email": user.email,
            "roles": user.roles,
            "exp": exp_time.isoformat(),
        }
        token_data = json.dumps(payload_for_fallback).encode("utf-8")
        return base64.urlsafe_b64encode(token_data).decode("utf-8")

    @staticmethod
    def validate_token(token: str) -> dict[str, Any] | None:
        """
        验证令牌

        优先使用 JWT 签名验证（HS256），
        若 JWT_SECRET 不可用则回退到 base64 解码（仅开发环境）。

        Args:
            token: 令牌字符串

        Returns:
            解析后的 payload，无效则返回 None
        """
        if _JWT_SECRET and not _is_fake_secret:
            try:
                return _jwt.decode(
                    token,
                    _JWT_SECRET,
                    algorithms=[_JWT_ALGORITHM],
                    options={"verify_exp": True},
                )
            except _jwt.PyJWTError:
                return None

        # 开发回退：base64 解码
        try:
            import base64
            import json

            padded = token + "=" * (4 - len(token) % 4)
            decoded = base64.urlsafe_b64decode(padded).decode("utf-8")
            payload = json.loads(decoded)

            exp_str = payload.get("exp")
            if exp_str:
                try:
                    exp_time = datetime.fromisoformat(exp_str)
                except (ValueError, TypeError):
                    return None
                if datetime.now(timezone.utc) > exp_time:
                    return None

            return payload
        except Exception:
            logger.exception("Unexpected error in services")

            return None

    @staticmethod
    def get_user_permissions(
        user: User,
        role_repo: RoleRepository,
        permission_repo: PermissionRepository,
    ) -> list[str]:
        """
        获取用户所有权限

        Args:
            user: 用户实体
            role_repo: 角色仓储
            permission_repo: 权限仓储

        Returns:
            权限代码列表
        """
        permissions: list[str] = []

        for role_id in user.roles:
            role = role_repo.get_by_id(role_id)
            if role:
                for perm_id in role.permissions:
                    perm = permission_repo.get_by_id(perm_id)
                    if perm:
                        permissions.append(perm.code)

        return list(set(permissions))  # 去重


class PermissionService:
    """
    权限服务

    处理权限验证相关的领域逻辑。
    """

    @staticmethod
    def has_permission(
        user: User,
        permission_code: str,
        role_repo: RoleRepository,
        permission_repo: PermissionRepository,
    ) -> bool:
        """
        检查用户是否有指定权限

        Args:
            user: 用户实体
            permission_code: 权限代码
            role_repo: 角色仓储
            permission_repo: 权限仓储

        Returns:
            是否有该权限
        """
        if not user.is_active:
            return False

        # 超级用户拥有所有权限
        if user.is_superuser:
            return True

        # 收集用户所有权限
        user_permissions = AuthService.get_user_permissions(user, role_repo, permission_repo)

        return permission_code in user_permissions

    @staticmethod
    def has_any_permission(
        user: User,
        permission_codes: list[str],
        role_repo: RoleRepository,
        permission_repo: PermissionRepository,
    ) -> bool:
        """
        检查用户是否有任意一个权限

        Args:
            user: 用户实体
            permission_codes: 权限代码列表
            role_repo: 角色仓储
            permission_repo: 权限仓储

        Returns:
            是否有任意一个权限
        """
        if not user.is_active:
            return False

        if user.is_superuser:
            return True

        user_permissions = AuthService.get_user_permissions(user, role_repo, permission_repo)

        return any(code in user_permissions for code in permission_codes)

    @staticmethod
    def has_all_permissions(
        user: User,
        permission_codes: list[str],
        role_repo: RoleRepository,
        permission_repo: PermissionRepository,
    ) -> bool:
        """
        检查用户是否有所有权限

        Args:
            user: 用户实体
            permission_codes: 权限代码列表
            role_repo: 角色仓储
            permission_repo: 权限仓储

        Returns:
            是否拥有所有权限
        """
        if not user.is_active:
            return False

        if user.is_superuser:
            return True

        user_permissions = AuthService.get_user_permissions(user, role_repo, permission_repo)

        return all(code in user_permissions for code in permission_codes)

    @staticmethod
    def can_access_resource(
        user: User,
        resource_owner_id: str,
        required_permission: str,
        role_repo: RoleRepository,
        permission_repo: PermissionRepository,
    ) -> bool:
        """
        检查用户是否能访问资源

        Args:
            user: 用户实体
            resource_owner_id: 资源所有者ID
            required_permission: 所需权限
            role_repo: 角色仓储
            permission_repo: 权限仓储

        Returns:
            是否能访问
        """
        # 超级用户或资源所有者可以访问
        if user.is_superuser or user.id == resource_owner_id:
            return True

        # 检查是否有带适当 scope 的权限
        return PermissionService.has_permission(user, required_permission, role_repo, permission_repo)


class FieldPermDomainService:
    """
    字段权限领域服务

    处理字段权限相关的领域逻辑。
    """

    @staticmethod
    def merge_permissions(
        field_perms: list[FieldPerm],
    ) -> dict[str, int]:
        """
        合并多个角色的字段权限

        多个角色时，取最高权限（hidden=0 < readonly=1 < editable=2）

        Args:
            field_perms: 字段权限列表（来自多个角色）

        Returns:
            dict[str, int]: {field_name: merged_perm_type}
        """
        # 按字段名分组
        field_map: dict[str, list[FieldPerm]] = {}
        for perm in field_perms:
            if perm.field_name not in field_map:
                field_map[perm.field_name] = []
            field_map[perm.field_name].append(perm)

        # 对每个字段取最高权限
        result: dict[str, int] = {}
        for field_name, perms in field_map.items():
            max_perm = max(p.perm_type for p in perms)
            result[field_name] = max_perm

        return result

    @staticmethod
    def filter_editable_fields(
        merged_perms: dict[str, int],
    ) -> list[str]:
        """获取可编辑的字段列表"""
        return [f for f, p in merged_perms.items() if p >= 2]

    @staticmethod
    def filter_readonly_fields(
        merged_perms: dict[str, int],
    ) -> list[str]:
        """获取只读字段列表"""
        return [f for f, p in merged_perms.items() if p == 1]

    @staticmethod
    def filter_hidden_fields(
        merged_perms: dict[str, int],
    ) -> list[str]:
        """获取隐藏字段列表"""
        return [f for f, p in merged_perms.items() if p == 0]

    @staticmethod
    def apply_permissions_to_columns(
        columns: list[dict],
        merged_perms: dict[str, int],
    ) -> list[dict]:
        """
        将权限应用到列配置

        Args:
            columns: 原始列配置列表，每个元素包含 field/name/prop 等
            merged_perms: 合并后的权限字典

        Returns:
            处理后的列配置列表（隐藏的列被移除）
        """
        hidden_fields = FieldPermDomainService.filter_hidden_fields(merged_perms)
        return [
            col for col in columns if col.get("field") not in hidden_fields and col.get("prop") not in hidden_fields
        ]
