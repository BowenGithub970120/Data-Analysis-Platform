"""IAM 身份认证上下文 - API 层"""

from .controllers import (
    auth_router,
    field_perm_router,
    permission_router,
    role_router,
    user_router,
)

__all__ = [
    "auth_router",
    "user_router",
    "role_router",
    "permission_router",
    "field_perm_router",
]
