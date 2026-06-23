"""IAM 身份认证上下文 - 领域层"""

from .entities import Permission, Role, User
from .repositories import PermissionRepository, RoleRepository, UserRepository
from .services import AuthService, PermissionService
from .value_objects import LoginResult, PermissionScope, UserCredential

__all__ = [
    # 实体
    "User",
    "Role",
    "Permission",
    # 值对象
    "UserCredential",
    "PermissionScope",
    "LoginResult",
    # 服务
    "AuthService",
    "PermissionService",
    # 仓储接口
    "UserRepository",
    "RoleRepository",
    "PermissionRepository",
]
