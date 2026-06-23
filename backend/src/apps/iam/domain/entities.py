"""IAM 身份认证上下文 - 领域实体"""

import hashlib
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class User:
    """
    用户聚合根

    代表系统中的用户实体。

    Attributes:
        id: 用户ID
        username: 用户名
        email: 邮箱
        password_hash: 密码哈希
        salt: 盐值
        is_active: 是否激活
        is_superuser: 是否超级用户
        roles: 角色列表
        created_at: 创建时间
        updated_at: 更新时间
        last_login: 最后登录时间
    """

    username: str
    email: str
    id: str | None = None
    password_hash: str = ""
    salt: str = ""
    is_active: bool = True
    is_superuser: bool = False
    roles: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_login: datetime | None = None

    # 密码哈希版本迭代：
    #   v0 (无前缀)  = PBKDF2-SHA256, 100,000 次 (2021 OWASP)  ← 历史密码
    #   v2            = PBKDF2-SHA256, 600,000 次 (2023 OWASP)  ← 当前标准
    _CURRENT_HASH_VERSION = "v2"
    _CURRENT_ITERATIONS = 600_000
    _LEGACY_ITERATIONS = 100_000

    def set_password(self, password: str) -> None:
        """设置密码（v2: PBKDF2-SHA256, 600,000 iterations, OWASP 2023）"""
        self.salt = secrets.token_hex(16)
        hash_raw = self._hash_password_raw(password, self.salt, self._CURRENT_ITERATIONS)
        self.password_hash = f"{self._CURRENT_HASH_VERSION}:{hash_raw}"
        self.updated_at = datetime.now(timezone.utc)

    def verify_password(self, password: str) -> bool:
        """验证密码（兼容 v0 历史哈希 与 v2 新哈希）"""
        if not self.password_hash or not self.salt:
            return False

        # 版本化哈希格式: "v2:hashhex"
        if ":" in self.password_hash:
            version, hash_value = self.password_hash.split(":", 1)
            if version == "v2":
                return hash_value == self._hash_password_raw(password, self.salt, self._CURRENT_ITERATIONS)
            return False  # 未知版本

        # 遗留格式（无版本前缀，100,000 次迭代）
        return self.password_hash == self._hash_password_raw(password, self.salt, self._LEGACY_ITERATIONS)

    def _hash_password_raw(self, password: str, salt: str, iterations: int) -> str:
        """底层哈希函数"""
        return hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            iterations=iterations,
            dklen=32,
        ).hex()

    def assign_role(self, role_id: str) -> None:
        """分配角色"""
        if role_id not in self.roles:
            self.roles.append(role_id)
            self.updated_at = datetime.now(timezone.utc)

    def remove_role(self, role_id: str) -> None:
        """移除角色"""
        if role_id in self.roles:
            self.roles.remove(role_id)
            self.updated_at = datetime.now(timezone.utc)

    def has_role(self, role_id: str) -> bool:
        """检查是否有指定角色"""
        return role_id in self.roles

    def has_any_role(self, role_ids: list[str]) -> bool:
        """检查是否有任意一个角色"""
        return any(rid in self.roles for rid in role_ids)

    def deactivate(self) -> None:
        """停用用户"""
        self.is_active = False
        self.updated_at = datetime.now(timezone.utc)

    def activate(self) -> None:
        """激活用户"""
        self.is_active = True
        self.updated_at = datetime.now(timezone.utc)

    def update_last_login(self) -> None:
        """更新最后登录时间"""
        self.last_login = datetime.now(timezone.utc)
        self.updated_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "username": self.username,
            "email": self.email,
            "isActive": self.is_active,
            "isSuperuser": self.is_superuser,
            "roles": self.roles,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
            "lastLogin": self.last_login.isoformat() if self.last_login else None,
        }


@dataclass
class Role:
    """
    角色实体

    代表系统中的角色。

    Attributes:
        id: 角色ID
        name: 角色名称
        code: 角色代码
        description: 描述
        permissions: 权限列表
        is_system: 是否系统内置角色
        created_at: 创建时间
        updated_at: 更新时间
    """

    name: str
    code: str
    id: str | None = None
    description: str = ""
    permissions: list[str] = field(default_factory=list)
    is_system: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def assign_permission(self, permission_id: str) -> None:
        """分配权限"""
        if permission_id not in self.permissions:
            self.permissions.append(permission_id)
            self.updated_at = datetime.now(timezone.utc)

    def remove_permission(self, permission_id: str) -> None:
        """移除权限"""
        if permission_id in self.permissions:
            self.permissions.remove(permission_id)
            self.updated_at = datetime.now(timezone.utc)

    def has_permission(self, permission_id: str) -> bool:
        """检查是否有指定权限"""
        return permission_id in self.permissions

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "description": self.description,
            "permissions": self.permissions,
            "isSystem": self.is_system,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }


@dataclass
class ApiPerm:
    """
    API 权限实体

    控制角色对 API 接口（操作）的访问权限。

    Attributes:
        id: 权限ID
        resource: 资源标识（如 "user", "order"）
        action: 操作类型（create, read, update, delete）
        role_id: 角色ID
        perm_type: 权限类型（0=禁止, 1=只读, 2=可写）
        created_at: 创建时间
        updated_at: 更新时间
    """

    resource: str
    action: str
    role_id: str
    id: str | None = None
    perm_type: int = 2  # 默认可写
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def is_allowed(self) -> bool:
        """是否允许访问"""
        return self.perm_type > 0

    def is_readonly(self) -> bool:
        """是否为只读"""
        return self.perm_type == 1

    def is_writable(self) -> bool:
        """是否可写"""
        return self.perm_type == 2

    def update(self, perm_type: int) -> None:
        """更新权限类型"""
        self.perm_type = perm_type
        self.updated_at = datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "resource": self.resource,
            "action": self.action,
            "roleId": self.role_id,
            "permType": self.perm_type,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }


@dataclass
class Permission:
    """
    权限实体

    代表系统中的权限实体。
    """

    name: str
    code: str
    id: str | None = None
    description: str = ""
    resource: str = ""
    action: str = ""
    scope: str = "own"
    is_system: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def matches(self, resource: str, action: str) -> bool:
        """检查权限是否匹配指定资源和操作"""
        return self.resource == resource and self.action == action

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "code": self.code,
            "description": self.description,
            "resource": self.resource,
            "action": self.action,
            "scope": self.scope,
            "isSystem": self.is_system,
            "createdAt": self.created_at.isoformat(),
        }


@dataclass
class FieldPerm:
    """
    字段权限实体

    代表某个资源下某个字段的权限配置。

    Attributes:
        id: 字段权限ID
        resource: 资源标识（如 "user", "order", "inventory_item"）
        field_name: 字段名称
        field_label: 字段显示名称（可选，用于前端展示）
        role_id: 角色ID
        perm_type: 权限类型（0=隐藏, 1=只读, 2=可编辑）
        created_at: 创建时间
        updated_at: 更新时间
    """

    resource: str
    field_name: str
    role_id: str
    perm_type: int  # 0=hidden, 1=readonly, 2=editable
    id: str | None = None
    field_label: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "resource": self.resource,
            "fieldName": self.field_name,
            "fieldLabel": self.field_label,
            "roleId": self.role_id,
            "permType": self.perm_type,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }


@dataclass
class Field:
    """
    字段实体

    代表某个资源下的字段定义。

    Attributes:
        id: 字段ID
        resource: 资源标识
        name: 字段名称
        label: 显示名称
        data_type: 数据类型
        is_required: 是否必填
        is_system: 是否系统字段
        created_at: 创建时间
        updated_at: 更新时间
    """

    resource: str
    name: str
    label: str
    id: str | None = None
    data_type: str = "string"
    is_required: bool = False
    is_system: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "resource": self.resource,
            "name": self.name,
            "label": self.label,
            "dataType": self.data_type,
            "isRequired": self.is_required,
            "isSystem": self.is_system,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
        }
