"""IAM 身份认证上下文 - CQRS 查询"""

from dataclasses import dataclass


@dataclass
class GetUserByIdQuery:
    """根据ID获取用户查询"""

    user_id: str


@dataclass
class GetUserByUsernameQuery:
    """根据用户名获取用户查询"""

    username: str


@dataclass
class GetUserByEmailQuery:
    """根据邮箱获取用户查询"""

    email: str


@dataclass
class ListUsersQuery:
    """获取用户列表查询"""

    keyword: str | None = None
    is_active: bool | None = None
    page: int = 1
    page_size: int = 20


@dataclass
class SearchUsersQuery:
    """搜索用户查询"""

    keyword: str
    page: int = 1
    page_size: int = 20


@dataclass
class GetRoleByIdQuery:
    """根据ID获取角色查询"""

    role_id: str


@dataclass
class GetRoleByCodeQuery:
    """根据代码获取角色查询"""

    code: str


@dataclass
class ListRolesQuery:
    """获取角色列表查询"""

    keyword: str | None = None


@dataclass
class GetPermissionByIdQuery:
    """根据ID获取权限查询"""

    permission_id: str


@dataclass
class GetPermissionByCodeQuery:
    """根据代码获取权限查询"""

    code: str


@dataclass
class ListPermissionsQuery:
    """获取权限列表查询"""

    resource: str | None = None


@dataclass
class GetUserRolesQuery:
    """获取用户角色查询"""

    user_id: str


@dataclass
class GetUserPermissionsQuery:
    """获取用户权限查询"""

    user_id: str


@dataclass
class GetFieldPermByIdQuery:
    """根据ID获取字段权限查询"""

    perm_id: str


@dataclass
class ListFieldPermsQuery:
    """获取字段权限列表查询"""

    resource: str | None = None
    role_id: str | None = None
    page: int = 1
    page_size: int = 100


@dataclass
class GetFieldPermsByResourceAndRolesQuery:
    """根据资源和角色列表获取字段权限查询"""

    resource: str
    role_ids: list[str]  # 当前用户的角色列表


@dataclass
class GetMyFieldPermsQuery:
    """获取当前用户字段权限查询"""

    resource: str
    user_id: str
    role_ids: list[str]  # 从 user.roles 获取
