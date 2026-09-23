"""IAM 身份认证上下文 - API 控制器"""

# ── router 注册元信息（声明式配置，被 router_registry 消费）──
__router_meta__ = {
    "auth_router": {"domain": "IAM"},
    "user_router": {"domain": "IAM"},
    "role_router": {"domain": "IAM"},
    "permission_router": {"domain": "IAM"},
    "field_perm_router": {"domain": "IAM"},
}

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from backend.src.shared.core.auth import get_current_user
from backend.src.shared.core.logs import save_login_log
from backend.src.shared.core.masking import mask_email
from backend.src.shared.core.middleware.rate_limit import login_rate_limit_dependency
from backend.src.shared.core.permissions import require_perm

from ..application.command_handlers import (
    FieldPermCommandHandler,
    PermissionCommandHandler,
    RoleCommandHandler,
    UserCommandHandler,
)
from ..application.commands import (
    AssignPermissionToRoleCommand,
    AssignRoleCommand,
    BatchSaveFieldPermCommand,
    CreateFieldPermCommand,
    CreatePermissionCommand,
    CreateRoleCommand,
    CreateUserCommand,
    DeleteFieldPermCommand,
    DeletePermissionCommand,
    DeleteRoleCommand,
    DeleteUserCommand,
    UpdateFieldPermCommand,
    UpdatePermissionCommand,
    UpdateRoleCommand,
    UpdateUserCommand,
)
from ..application.queries import (
    GetFieldPermByIdQuery,
    GetFieldPermsByResourceAndRolesQuery,
    GetPermissionByIdQuery,
    GetRoleByIdQuery,
    GetUserByIdQuery,
    GetUserPermissionsQuery,
    ListFieldPermsQuery,
    ListPermissionsQuery,
    ListRolesQuery,
    ListUsersQuery,
)
from ..application.query_handlers import (
    FieldPermQueryHandler,
    PermissionQueryHandler,
    RoleQueryHandler,
    UserQueryHandler,
)
from ..domain.services import AuthService
from ..infrastructure.repositories import (
    SQLiteFieldPermRepository,
    SQLitePermissionRepository,
    SQLiteRoleRepository,
    SQLiteUserRepository,
    SupabaseRoleRepository,
)
from .schemas import (
    AssignPermissionRequest,
    AssignRoleRequest,
    FieldPermBatchSave,
    FieldPermCreate,
    FieldPermUpdate,
    LoginRequest,
    LoginResponse,
    PermissionCreate,
    PermissionListResponse,
    PermissionUpdate,
    RoleCreate,
    RoleListResponse,
    RoleUpdate,
    UserCreate,
    UserListResponse,
    UserUpdate,
)

# 管理员角色白名单
_ADMIN_ROLE_CODES = {"R_SUPER", "R_ADMIN", "R_IAM_ADMIN"}

logger = logging.getLogger(__name__)


def _is_admin(user: dict[str, Any]) -> bool:
    """判断是否为管理员（归一化为大写后比较）"""
    app_meta = user.get("app_metadata", {})
    role = app_meta.get("role", "") if isinstance(app_meta, dict) else ""
    if not role:
        role = user.get("role", "") or ""
    return bool(role.strip().upper() in _ADMIN_ROLE_CODES)


# Module-level lazy singletons for repository instances (避免每次请求重建)
_user_repo_singleton: SQLiteUserRepository | None = None
_role_repo_singleton: SQLiteRoleRepository | SupabaseRoleRepository | None = None
_permission_repo_singleton: SQLitePermissionRepository | None = None


def _get_user_repos():
    """获取用户仓储（模块级单例，避免每次请求新建）"""
    global _user_repo_singleton, _role_repo_singleton, _permission_repo_singleton
    if _user_repo_singleton is None:
        _user_repo_singleton = SQLiteUserRepository()
    if _role_repo_singleton is None:
        _role_repo_singleton = SupabaseRoleRepository()
    if _permission_repo_singleton is None:
        _permission_repo_singleton = SQLitePermissionRepository()
    return _user_repo_singleton, _role_repo_singleton, _permission_repo_singleton


def _get_role_repo():
    """获取角色仓储（Supabase public.roles，替代 SQLite iam_roles）"""
    global _role_repo_singleton
    if _role_repo_singleton is None:
        _role_repo_singleton = SupabaseRoleRepository()
    return _role_repo_singleton


def _get_permission_repo():
    """获取权限仓储"""
    global _permission_repo_singleton
    if _permission_repo_singleton is None:
        _permission_repo_singleton = SQLitePermissionRepository()
    return _permission_repo_singleton


# ── 认证路由 ────────────────────────────────────────────────────────────

from backend.src.apps import ROUTER_PREFIX

auth_router = APIRouter(prefix=f"{ROUTER_PREFIX}/iam/auth", tags=["IAM认证"])


@auth_router.post("/login", response_model=LoginResponse)
@require_perm("iam:api:login")
def login(
    credentials: LoginRequest,
    request: Request,
    _rate_limit: None = Depends(login_rate_limit_dependency()),
):
    """用户登录 (rate-limited: 5req/5min per IP)"""
    user_repo = SQLiteUserRepository()
    role_repo = SupabaseRoleRepository()
    permission_repo = SQLitePermissionRepository()

    # 提取客户端信息
    ip_address = request.client.host if request.client else "unknown"
    user_agent = request.headers.get("user-agent", "unknown")
    identifier = credentials.identifier

    def _record(status: str, fail_reason: str = "", email: str = ""):
        """记录登录日志，不抛出异常"""
        try:
            save_login_log(
                {
                    "user_email": email or identifier,
                    "ip_address": ip_address,
                    "user_agent": user_agent,
                    "login_status": status,
                    "fail_reason": fail_reason,
                }
            )
        except Exception as _exc:
            logger.exception("Suppressed error in controllers")
            logging.getLogger(__name__).warning("记录登录日志失败", exc_info=True)

    # 查找用户（支持用户名或邮箱登录）
    user = user_repo.get_by_username(identifier)
    if not user:
        user = user_repo.get_by_email(identifier)

    if not user:
        _record("failure", "用户不存在")
        return LoginResponse(success=False, error="用户不存在")

    if not user.is_active:
        _record("failure", "用户已停用", email=user.email)
        return LoginResponse(success=False, error="用户已停用")

    # 验证密码
    if not AuthService.authenticate(user, credentials.password):
        _record("failure", "密码错误", email=user.email)
        return LoginResponse(success=False, error="密码错误")

    # 自动升级旧格式密码（v0 100k → v2 600k iterations）
    if ":" not in user.password_hash:
        user.set_password(credentials.password)
        user_repo.update(user.id, {"password_hash": user.password_hash, "salt": user.salt})
        logger.info("IAM 用户 %s 密码已自动升级至 v2 (600k iterations)", mask_email(user.email))

    # 更新最后登录时间
    user.update_last_login()
    user_repo.update(user.id, {"last_login": user.last_login})

    # 生成令牌
    token = AuthService.generate_token(user)

    # 获取用户权限
    permissions = AuthService.get_user_permissions(user, role_repo, permission_repo)

    # 记录登录成功
    _record("success", email=user.email)

    return LoginResponse(
        success=True,
        userId=user.id,
        username=user.username,
        email=user.email,
        roles=user.roles,
        permissions=permissions,
        accessToken=token,
        tokenType="Bearer",
    )


@auth_router.post("/refresh-perms", response_model=dict)
@require_perm("iam:auth:refreshPerms")
def refresh_perms(
    _user: dict[str, Any] = Depends(get_current_user),
):
    """
    强制刷新当前用户的按钮权限缓存。

    业务场景：管理员在角色管理 UI 修改按钮权限后，前端可调此端点
    强制 backend/core/permissions.py 的内存缓存失效，下次请求
    重新从 sys_role_button_permissions 拉真值。

    角色↔用户 双向 trigger（perm_migration.sql 4.2/4.3）会自动维护
    sys_user_button_permissions 快照表；本端点只需清空 _perm_cache。
    """
    try:
        from backend.src.shared.core.permissions import _extract_role_code, clear_cache

        role_code = _extract_role_code(_user)
        if role_code:
            clear_cache(str(role_code))
        # 同时清空全量缓存（保守做法：影响范围小，5 分钟 TTL 也能接受）
        clear_cache()
    except ImportError:
        # backend.src.shared.core.permissions 不在 PYTHONPATH 上时兜底放过
        pass
    return {"data": {"refreshed": True}, "error": None}


# ── 用户管理路由 ─────────────────────────────────────────────────────────

user_router = APIRouter(prefix=f"{ROUTER_PREFIX}/iam/users", tags=["IAM用户管理"])


@user_router.get("/list", response_model=UserListResponse)
def list_users(
    keyword: str | None = Query(None, description="搜索关键词"),
    is_active: bool | None = Query(None, description="是否激活"),
    page: int = Query(1, description="页码"),
    pageSize: int = Query(20, description="每页数量"),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取用户列表"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    user_repo, _, _ = _get_user_repos()
    handler = UserQueryHandler(user_repo)

    query = ListUsersQuery(
        keyword=keyword,
        is_active=is_active,
        page=page,
        page_size=pageSize,
    )
    return handler.handle_list(query)


@user_router.post("/create", response_model=dict)
@require_perm("iam:user:add")
def create_user(
    data: UserCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建用户"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    user_repo, role_repo, _ = _get_user_repos()
    handler = UserCommandHandler(user_repo, role_repo)

    command = CreateUserCommand(
        username=data.username,
        email=data.email,
        password=data.password,
        is_active=data.is_active,
        is_superuser=data.is_superuser,
        roles=data.roles,
    )
    result = handler.handle_create(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@user_router.get("/{user_id}", response_model=dict)
def get_user(
    user_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取用户详情"""
    user_repo, _, _ = _get_user_repos()
    handler = UserQueryHandler(user_repo)

    query = GetUserByIdQuery(user_id=user_id)
    result = handler.handle_get_by_id(query)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@user_router.put("/{user_id}", response_model=dict)
@require_perm("iam:user:edit")
def update_user(
    user_id: str,
    data: UserUpdate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新用户"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    user_repo, role_repo, _ = _get_user_repos()
    handler = UserCommandHandler(user_repo, role_repo)

    command = UpdateUserCommand(
        user_id=user_id,
        username=data.username,
        email=data.email,
        password=data.password,
        is_active=data.is_active,
        is_superuser=data.is_superuser,
        roles=data.roles,
    )
    result = handler.handle_update(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@user_router.delete("/{user_id}", response_model=dict)
@require_perm("iam:user:delete")
def delete_user(
    user_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除用户"""
    is_admin = _is_admin(_user)
    request_user_id = _user.get("sub", "")

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    user_repo, _, _ = _get_user_repos()
    handler = UserCommandHandler(user_repo)

    command = DeleteUserCommand(
        user_id=user_id,
        request_user_id=request_user_id,
        is_admin=is_admin,
    )
    result = handler.handle_delete(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@user_router.post("/{user_id}/roles", response_model=dict)
@require_perm("iam:user:assignRole")
def assign_role(
    user_id: str,
    data: AssignRoleRequest,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """分配角色给用户"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    user_repo, _, _ = _get_user_repos()
    handler = UserCommandHandler(user_repo)

    command = AssignRoleCommand(
        user_id=user_id,
        role_id=data.role_id,
    )
    result = handler.handle_assign_role(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@user_router.get("/{user_id}/permissions", response_model=dict)
def get_user_permissions(
    user_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取用户权限"""
    user_repo, role_repo, permission_repo = _get_user_repos()
    handler = UserQueryHandler(user_repo, role_repo, permission_repo)

    query = GetUserPermissionsQuery(user_id=user_id)
    return handler.handle_get_permissions(query)


# ── 角色管理路由 ─────────────────────────────────────────────────────────

role_router = APIRouter(prefix=f"{ROUTER_PREFIX}/iam/roles", tags=["IAM角色管理"])


@role_router.get("/list", response_model=RoleListResponse)
def list_roles(
    keyword: str | None = Query(None, description="搜索关键词"),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取角色列表"""
    role_repo = _get_role_repo()
    handler = RoleQueryHandler(role_repo)

    query = ListRolesQuery(keyword=keyword)
    return handler.handle_list(query)


@role_router.post("/create", response_model=dict)
@require_perm("iam:role:add")
def create_role(
    data: RoleCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建角色"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    role_repo = _get_role_repo()
    permission_repo = _get_permission_repo()
    handler = RoleCommandHandler(role_repo, permission_repo)

    command = CreateRoleCommand(
        name=data.name,
        code=data.code,
        description=data.description,
        permissions=data.permissions,
        is_system=data.is_system,
    )
    result = handler.handle_create(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@role_router.get("/{role_id}", response_model=dict)
def get_role(
    role_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取角色详情"""
    role_repo = _get_role_repo()
    handler = RoleQueryHandler(role_repo)

    query = GetRoleByIdQuery(role_id=role_id)
    result = handler.handle_get_by_id(query)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@role_router.put("/{role_id}", response_model=dict)
@require_perm("iam:role:edit")
def update_role(
    role_id: str,
    data: RoleUpdate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新角色"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    role_repo = _get_role_repo()
    permission_repo = _get_permission_repo()
    handler = RoleCommandHandler(role_repo, permission_repo)

    command = UpdateRoleCommand(
        role_id=role_id,
        name=data.name,
        description=data.description,
        permissions=data.permissions,
    )
    result = handler.handle_update(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@role_router.delete("/{role_id}", response_model=dict)
@require_perm("iam:role:delete")
def delete_role(
    role_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除角色"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    role_repo = _get_role_repo()
    handler = RoleCommandHandler(role_repo)

    command = DeleteRoleCommand(role_id=role_id)
    result = handler.handle_delete(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@role_router.post("/{role_id}/permissions", response_model=dict)
@require_perm("iam:role:assignPermissionToRole")
def assign_permission_to_role(
    role_id: str,
    data: AssignPermissionRequest,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """分配权限给角色"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    role_repo = _get_role_repo()
    permission_repo = _get_permission_repo()
    handler = RoleCommandHandler(role_repo, permission_repo)

    command = AssignPermissionToRoleCommand(
        role_id=role_id,
        permission_id=data.permission_id,
    )
    result = handler.handle_assign_permission(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


# ── 权限管理路由 ─────────────────────────────────────────────────────────

permission_router = APIRouter(prefix=f"{ROUTER_PREFIX}/iam/permissions", tags=["IAM权限管理"])


@permission_router.get("/list", response_model=PermissionListResponse)
def list_permissions(
    resource: str | None = Query(None, description="资源类型"),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取权限列表"""
    permission_repo = _get_permission_repo()
    handler = PermissionQueryHandler(permission_repo)

    query = ListPermissionsQuery(resource=resource)
    return handler.handle_list(query)


@permission_router.post("/create", response_model=dict)
@require_perm("iam:permission:add")
def create_permission(
    data: PermissionCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建权限"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    permission_repo = _get_permission_repo()
    handler = PermissionCommandHandler(permission_repo)

    command = CreatePermissionCommand(
        name=data.name,
        code=data.code,
        description=data.description,
        resource=data.resource,
        action=data.action,
        scope=data.scope,
        is_system=data.is_system,
    )
    result = handler.handle_create(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@permission_router.get("/{permission_id}", response_model=dict)
def get_permission(
    permission_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取权限详情"""
    permission_repo = _get_permission_repo()
    handler = PermissionQueryHandler(permission_repo)

    query = GetPermissionByIdQuery(permission_id=permission_id)
    result = handler.handle_get_by_id(query)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@permission_router.put("/{permission_id}", response_model=dict)
@require_perm("iam:permission:edit")
def update_permission(
    permission_id: str,
    data: PermissionUpdate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新权限"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    permission_repo = _get_permission_repo()
    handler = PermissionCommandHandler(permission_repo)

    command = UpdatePermissionCommand(
        permission_id=permission_id,
        name=data.name,
        description=data.description,
        scope=data.scope,
    )
    result = handler.handle_update(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@permission_router.delete("/{permission_id}", response_model=dict)
@require_perm("iam:permission:delete")
def delete_permission(
    permission_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除权限"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    permission_repo = _get_permission_repo()
    handler = PermissionCommandHandler(permission_repo)

    command = DeletePermissionCommand(permission_id=permission_id)
    result = handler.handle_delete(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


# ── 字段权限管理路由 ─────────────────────────────────────────────────────────

field_perm_router = APIRouter(prefix=f"{ROUTER_PREFIX}/iam/field-perms", tags=["IAM字段权限管理"])


def _get_field_perm_repo():
    """获取字段权限仓储"""
    return SQLiteFieldPermRepository()


@field_perm_router.get("/mine", response_model=dict)
def get_my_field_perms(
    resource: str = Query(..., description="资源标识"),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """
    获取当前用户的字段权限

    根据用户角色合并字段权限。
    超级用户（R_SUPER）返回所有字段可编辑。

    角色提取优先级：
    1. app_metadata.iam_roles（IAM token 产出的角色列表）
    2. _user.roles（dev bypass / 旧 token 兼容）
    3. app_metadata.role（单角色字符串）
    4. _user.role（Supabase 原生角色）
    """
    # 提取用户角色（归一化为大写列表）
    app_meta = _user.get("app_metadata", {}) if isinstance(_user.get("app_metadata"), dict) else {}
    iam_roles = app_meta.get("iam_roles", [])
    if isinstance(iam_roles, str):
        iam_roles = [iam_roles]
    roles = iam_roles or _user.get("roles", []) or []
    if isinstance(roles, str):
        roles = [roles]
    # 如果上面都没拿到，尝试从单角色字段提取
    if not roles:
        single_role = app_meta.get("role", "") or _user.get("role", "") or ""
        if single_role:
            roles = [single_role]
    # 归一化为大写
    roles = [str(r).strip().upper() for r in roles if r]

    # 超级用户拥有所有权限
    if "R_SUPER" in roles:
        return {
            "data": {
                "resource": resource,
                "permissions": {},
                "editableFields": [],
                "readonlyFields": [],
                "hiddenFields": [],
                "isSuperuser": True,
            },
            "success": True,
        }

    if not roles:
        return {
            "data": {
                "resource": resource,
                "permissions": {},
                "editableFields": [],
                "readonlyFields": [],
                "hiddenFields": [],
            },
            "success": True,
        }

    repo = _get_field_perm_repo()
    handler = FieldPermQueryHandler(repo)

    query = GetFieldPermsByResourceAndRolesQuery(resource=resource, role_ids=roles)
    return handler.handle_get_by_resource_and_roles(query)


@field_perm_router.get("/list", response_model=dict)
def list_field_perms(
    resource: str | None = Query(None, description="资源标识"),
    role_id: str | None = Query(None, description="角色ID"),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取字段权限列表（管理员）"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    repo = _get_field_perm_repo()
    handler = FieldPermQueryHandler(repo)

    query = ListFieldPermsQuery(resource=resource, role_id=role_id)
    return handler.handle_list(query)


@field_perm_router.get("/{perm_id}", response_model=dict)
def get_field_perm(
    perm_id: str,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """获取字段权限详情（管理员）"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    repo = _get_field_perm_repo()
    handler = FieldPermQueryHandler(repo)

    query = GetFieldPermByIdQuery(perm_id=perm_id)
    result = handler.handle_get_by_id(query)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@field_perm_router.post("/create", response_model=dict)
@require_perm("iam:field-perm:add")
def create_field_perm(
    data: FieldPermCreate,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """创建字段权限（管理员）"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    repo = _get_field_perm_repo()
    handler = FieldPermCommandHandler(repo)

    command = CreateFieldPermCommand(
        resource=data.resource,
        field_name=data.field_name,
        field_label=data.field_label,
        role_id=data.role_id,
        perm_type=data.perm_type,
    )
    result = handler.handle_create(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@field_perm_router.post("/edit", response_model=dict)
@require_perm("iam:field-perm:edit")
def update_field_perm(
    data: FieldPermUpdate,
    perm_id: str = Query(..., description="字段权限ID"),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """更新字段权限（管理员）"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    repo = _get_field_perm_repo()
    handler = FieldPermCommandHandler(repo)

    command = UpdateFieldPermCommand(
        perm_id=perm_id,
        perm_type=data.perm_type,
        field_label=data.field_label,
    )
    result = handler.handle_update(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@field_perm_router.post("/delete", response_model=dict)
@require_perm("iam:field-perm:delete")
def delete_field_perm(
    perm_id: str = Query(..., description="字段权限ID"),
    _user: dict[str, Any] = Depends(get_current_user),
):
    """删除字段权限（管理员）"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    repo = _get_field_perm_repo()
    handler = FieldPermCommandHandler(repo)

    command = DeleteFieldPermCommand(perm_id=perm_id)
    result = handler.handle_delete(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result


@field_perm_router.post("/batch-save", response_model=dict)
@require_perm("iam:field-perm:batchSave")
def batch_save_field_perms(
    data: FieldPermBatchSave,
    _user: dict[str, Any] = Depends(get_current_user),
):
    """批量保存字段权限（管理员）"""
    is_admin = _is_admin(_user)

    if not is_admin:
        raise HTTPException(status_code=403, detail="权限不足")

    repo = _get_field_perm_repo()
    handler = FieldPermCommandHandler(repo)

    perms = [p.model_dump() for p in data.perms]
    command = BatchSaveFieldPermCommand(
        resource=data.resource,
        role_id=data.role_id,
        perms=perms,
    )
    result = handler.handle_batch_save(command)

    if result.get("code"):
        raise HTTPException(status_code=result["code"], detail=result["error"])
    return result
