"""IAM 身份认证上下文 - CQRS 命令"""

from dataclasses import dataclass


@dataclass
class CreateUserCommand:
    """创建用户命令"""

    username: str
    email: str
    password: str
    is_active: bool = True
    is_superuser: bool = False
    roles: list[str] | None = None


@dataclass
class UpdateUserCommand:
    """更新用户命令"""

    user_id: str
    username: str | None = None
    email: str | None = None
    password: str | None = None
    is_active: bool | None = None
    is_superuser: bool | None = None
    roles: list[str] | None = None


@dataclass
class DeleteUserCommand:
    """删除用户命令"""

    user_id: str
    request_user_id: str
    is_admin: bool


@dataclass
class AssignRoleCommand:
    """分配角色命令"""

    user_id: str
    role_id: str


@dataclass
class RemoveRoleCommand:
    """移除角色命令"""

    user_id: str
    role_id: str


@dataclass
class CreateRoleCommand:
    """创建角色命令"""

    name: str
    code: str
    description: str = ""
    permissions: list[str] | None = None
    is_system: bool = False


@dataclass
class UpdateRoleCommand:
    """更新角色命令"""

    role_id: str
    name: str | None = None
    description: str | None = None
    permissions: list[str] | None = None


@dataclass
class DeleteRoleCommand:
    """删除角色命令"""

    role_id: str


@dataclass
class AssignPermissionToRoleCommand:
    """分配权限到角色命令"""

    role_id: str
    permission_id: str


@dataclass
class RemovePermissionFromRoleCommand:
    """从角色移除权限命令"""

    role_id: str
    permission_id: str


@dataclass
class CreatePermissionCommand:
    """创建权限命令"""

    name: str
    code: str
    description: str = ""
    resource: str = ""
    action: str = ""
    scope: str = "own"
    is_system: bool = False


@dataclass
class UpdatePermissionCommand:
    """更新权限命令"""

    permission_id: str
    name: str | None = None
    description: str | None = None
    scope: str | None = None


@dataclass
class DeletePermissionCommand:
    """删除权限命令"""

    permission_id: str


@dataclass
class CreateFieldPermCommand:
    """创建字段权限命令"""

    resource: str
    field_name: str
    role_id: str
    perm_type: int  # 0=hidden, 1=readonly, 2=editable
    field_label: str = ""


@dataclass
class UpdateFieldPermCommand:
    """更新字段权限命令"""

    perm_id: str
    perm_type: int | None = None
    field_label: str | None = None


@dataclass
class DeleteFieldPermCommand:
    """删除字段权限命令"""

    perm_id: str


@dataclass
class BatchSaveFieldPermCommand:
    """批量保存字段权限命令"""

    resource: str
    role_id: str
    perms: list[dict]  # [{fieldName: str, fieldLabel: str, permType: int}, ...]


@dataclass
class DeleteFieldPermsByResourceCommand:
    """删除指定资源和角色的所有字段权限命令"""

    resource: str
    role_id: str
