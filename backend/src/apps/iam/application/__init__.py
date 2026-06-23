"""IAM 身份认证上下文 - 应用层"""

from .command_handlers import (
    PermissionCommandHandler,
    RoleCommandHandler,
    UserCommandHandler,
)
from .commands import (
    AssignPermissionToRoleCommand,
    AssignRoleCommand,
    CreatePermissionCommand,
    CreateRoleCommand,
    CreateUserCommand,
    DeletePermissionCommand,
    DeleteRoleCommand,
    DeleteUserCommand,
    RemovePermissionFromRoleCommand,
    RemoveRoleCommand,
    UpdatePermissionCommand,
    UpdateRoleCommand,
    UpdateUserCommand,
)
from .queries import (
    GetPermissionByCodeQuery,
    GetPermissionByIdQuery,
    GetRoleByCodeQuery,
    GetRoleByIdQuery,
    GetUserByEmailQuery,
    GetUserByIdQuery,
    GetUserByUsernameQuery,
    GetUserPermissionsQuery,
    GetUserRolesQuery,
    ListPermissionsQuery,
    ListRolesQuery,
    ListUsersQuery,
    SearchUsersQuery,
)
from .query_handlers import (
    PermissionQueryHandler,
    RoleQueryHandler,
    UserQueryHandler,
)

__all__ = [
    # 命令处理器
    "UserCommandHandler",
    "RoleCommandHandler",
    "PermissionCommandHandler",
    # 命令
    "CreateUserCommand",
    "UpdateUserCommand",
    "DeleteUserCommand",
    "AssignRoleCommand",
    "RemoveRoleCommand",
    "CreateRoleCommand",
    "UpdateRoleCommand",
    "DeleteRoleCommand",
    "AssignPermissionToRoleCommand",
    "RemovePermissionFromRoleCommand",
    "CreatePermissionCommand",
    "UpdatePermissionCommand",
    "DeletePermissionCommand",
    # 查询处理器
    "UserQueryHandler",
    "RoleQueryHandler",
    "PermissionQueryHandler",
    # 查询
    "GetUserByIdQuery",
    "GetUserByUsernameQuery",
    "GetUserByEmailQuery",
    "ListUsersQuery",
    "SearchUsersQuery",
    "GetRoleByIdQuery",
    "GetRoleByCodeQuery",
    "ListRolesQuery",
    "GetPermissionByIdQuery",
    "GetPermissionByCodeQuery",
    "ListPermissionsQuery",
    "GetUserRolesQuery",
    "GetUserPermissionsQuery",
]
