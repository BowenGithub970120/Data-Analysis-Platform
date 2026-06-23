"""IAM 身份认证上下文 - 值对象"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class UserCredential:
    """
    用户凭证值对象

    用于用户认证的信息。

    Attributes:
        identifier: 标识符（用户名或邮箱）
        password: 密码（明文，仅在验证时使用）
    """

    identifier: str
    password: str

    def to_dict(self) -> dict[str, Any]:
        """转换为字典（不包含密码）"""
        return {
            "identifier": self.identifier,
        }


@dataclass(frozen=True)
class PermissionScope:
    """
    权限范围值对象

    定义权限的作用范围。

    Attributes:
        scope_type: 范围类型（own/all/global）
        resource_id: 资源ID（可选，用于细粒度控制）
    """

    scope_type: str = "own"
    resource_id: str | None = None

    def __post_init__(self) -> None:
        """验证范围类型"""
        valid_scopes = {"own", "all", "global"}
        if self.scope_type not in valid_scopes:
            raise ValueError(f"Invalid scope type: {self.scope_type}. Must be one of {valid_scopes}")

    def can_access(self, resource_owner_id: str, current_user_id: str) -> bool:
        """检查是否有权限访问资源"""
        if self.scope_type == "global":
            return True
        if self.scope_type == "all":
            return True
        if self.scope_type == "own":
            return resource_owner_id == current_user_id
        return False

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "scopeType": self.scope_type,
            "resourceId": self.resource_id,
        }


@dataclass(frozen=True)
class LoginResult:
    """
    登录结果值对象

    表示用户登录尝试的结果。

    Attributes:
        success: 是否成功
        user_id: 用户ID（成功时）
        username: 用户名（成功时）
        email: 邮箱（成功时）
        roles: 角色列表（成功时）
        permissions: 权限列表（成功时）
        error: 错误信息（失败时）
        access_token: 访问令牌（成功时）
        token_type: 令牌类型（成功时）
    """

    success: bool
    user_id: str | None = None
    username: str | None = None
    email: str | None = None
    roles: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    error: str | None = None
    access_token: str | None = None
    token_type: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "userId": self.user_id,
            "username": self.username,
            "email": self.email,
            "roles": self.roles,
            "permissions": self.permissions,
            "error": self.error,
            "accessToken": self.access_token,
            "tokenType": self.token_type,
        }


@dataclass(frozen=True)
class PermType:
    """
    字段权限类型值对象

    定义字段级别的权限类型。

    Attributes:
        value: 权限类型值（0=隐藏, 1=只读, 2=可编辑）
    """

    value: int

    def __post_init__(self) -> None:
        """验证权限类型"""
        if self.value not in {0, 1, 2}:
            raise ValueError(f"Invalid perm type: {self.value}. Must be 0 (hidden), 1 (readonly), or 2 (editable)")

    # 常量定义
    HIDDEN: int = 0
    READONLY: int = 1
    EDITABLE: int = 2

    def is_hidden(self) -> bool:
        """是否为隐藏"""
        return self.value == self.HIDDEN

    def is_readonly(self) -> bool:
        """是否为只读"""
        return self.value == self.READONLY

    def is_editable(self) -> bool:
        """是否为可编辑"""
        return self.value == self.EDITABLE

    def can_merge_with(self, other: "PermType") -> "PermType":
        """
        合并两个权限类型（取较高权限）

        权限优先级: hidden(0) < readonly(1) < editable(2)
        """
        return PermType(max(self.value, other.value))

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        labels = {0: "隐藏", 1: "只读", 2: "可编辑"}
        return {
            "value": self.value,
            "label": labels.get(self.value, "未知"),
        }
