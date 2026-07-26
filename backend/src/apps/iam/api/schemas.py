"""IAM 身份认证上下文 - API Schemas"""

from pydantic import BaseModel, Field

# ── 用户 Schemas ──────────────────────────────────────────────────────────


class UserCreate(BaseModel):
    """创建用户请求"""

    username: str = Field(..., min_length=3, max_length=50, description="用户名")
    email: str = Field(..., min_length=5, max_length=255, pattern=r'^[^@]+@[^@]+\.[^@]+$', description="邮箱")
    password: str = Field(..., min_length=8, max_length=128, description="密码")
    is_active: bool = Field(default=True, description="是否激活")
    is_superuser: bool = Field(default=False, description="是否超级用户")
    roles: list[str] | None = Field(default=None, description="角色ID列表")


class UserUpdate(BaseModel):
    """更新用户请求"""

    username: str | None = Field(default=None, description="用户名")
    email: str | None = Field(default=None, description="邮箱")
    password: str | None = Field(default=None, description="密码")
    is_active: bool | None = Field(default=None, description="是否激活")
    is_superuser: bool | None = Field(default=None, description="是否超级用户")
    roles: list[str] | None = Field(default=None, description="角色ID列表")


class UserResponse(BaseModel):
    """用户响应"""

    id: str
    username: str
    email: str
    isActive: bool
    isSuperuser: bool
    roles: list[str]
    createdAt: str
    updatedAt: str
    lastLogin: str | None = None


class UserListResponse(BaseModel):
    """用户列表响应"""

    data: list[UserResponse]
    total: int
    page: int = 1
    pageSize: int = 20
    success: bool = True


# ── 角色 Schemas ──────────────────────────────────────────────────────────


class RoleCreate(BaseModel):
    """创建角色请求"""

    name: str = Field(..., description="角色名称")
    code: str = Field(..., description="角色代码")
    description: str = Field(default="", description="描述")
    permissions: list[str] | None = Field(default=None, description="权限ID列表")
    is_system: bool = Field(default=False, description="是否系统内置")


class RoleUpdate(BaseModel):
    """更新角色请求"""

    name: str | None = Field(default=None, description="角色名称")
    description: str | None = Field(default=None, description="描述")
    permissions: list[str] | None = Field(default=None, description="权限ID列表")


class RoleResponse(BaseModel):
    """角色响应"""

    id: str
    name: str
    code: str
    description: str
    permissions: list[str]
    isSystem: bool
    createdAt: str
    updatedAt: str


class RoleListResponse(BaseModel):
    """角色列表响应"""

    data: list[RoleResponse]
    success: bool = True


# ── 权限 Schemas ──────────────────────────────────────────────────────────


class PermissionCreate(BaseModel):
    """创建权限请求"""

    name: str = Field(..., description="权限名称")
    code: str = Field(..., description="权限代码")
    description: str = Field(default="", description="描述")
    resource: str = Field(default="", description="资源类型")
    action: str = Field(default="", description="操作类型")
    scope: str = Field(default="own", description="权限范围")
    is_system: bool = Field(default=False, description="是否系统内置")


class PermissionUpdate(BaseModel):
    """更新权限请求"""

    name: str | None = Field(default=None, description="权限名称")
    description: str | None = Field(default=None, description="描述")
    scope: str | None = Field(default=None, description="权限范围")


class PermissionResponse(BaseModel):
    """权限响应"""

    id: str
    name: str
    code: str
    description: str
    resource: str
    action: str
    scope: str
    isSystem: bool
    createdAt: str


class PermissionListResponse(BaseModel):
    """权限列表响应"""

    data: list[PermissionResponse]
    success: bool = True


# ── 认证 Schemas ──────────────────────────────────────────────────────────


class LoginRequest(BaseModel):
    """登录请求"""

    identifier: str = Field(..., min_length=1, max_length=255, description="用户名或邮箱")
    password: str = Field(..., min_length=1, max_length=128, description="密码")


class LoginResponse(BaseModel):
    """登录响应"""

    success: bool
    userId: str | None = None
    username: str | None = None
    email: str | None = None
    roles: list[str] = []
    permissions: list[str] = []
    error: str | None = None
    accessToken: str | None = None
    tokenType: str | None = None


class AssignRoleRequest(BaseModel):
    """分配角色请求"""

    role_id: str = Field(..., description="角色ID")


class AssignPermissionRequest(BaseModel):
    """分配权限请求"""

    permission_id: str = Field(..., description="权限ID")


# ── 字段权限 Schemas ─────────────────────────────────────────────────────────


class FieldPermCreate(BaseModel):
    """创建字段权限请求"""

    resource: str = Field(..., description="资源标识")
    field_name: str = Field(..., description="字段名称")
    field_label: str = Field(default="", description="字段显示名称")
    role_id: str = Field(..., description="角色ID")
    perm_type: int = Field(default=2, description="权限类型: 0=隐藏, 1=只读, 2=可编辑")


class FieldPermUpdate(BaseModel):
    """更新字段权限请求"""

    perm_type: int | None = Field(default=None, description="权限类型: 0=隐藏, 1=只读, 2=可编辑")
    field_label: str | None = Field(default=None, description="字段显示名称")


class FieldPermResponse(BaseModel):
    """字段权限响应"""

    id: str
    resource: str
    fieldName: str
    fieldLabel: str
    roleId: str
    permType: int
    createdAt: str
    updatedAt: str


class FieldPermBatchItem(BaseModel):
    """批量字段权限项"""

    fieldName: str = Field(..., description="字段名称")
    fieldLabel: str = Field(default="", description="字段显示名称")
    permType: int = Field(default=2, description="权限类型: 0=隐藏, 1=只读, 2=可编辑")


class FieldPermBatchSave(BaseModel):
    """批量保存字段权限请求"""

    resource: str = Field(..., description="资源标识")
    role_id: str = Field(..., description="角色ID")
    perms: list[FieldPermBatchItem] = Field(..., description="字段权限列表")


class FieldPermListResponse(BaseModel):
    """字段权限列表响应"""

    data: list[FieldPermResponse]
    success: bool = True


class FieldPermMergeResponse(BaseModel):
    """字段权限合并响应"""

    resource: str
    permissions: dict[str, int]  # {fieldName: permType}
    editableFields: list[str] = []
    readonlyFields: list[str] = []
    hiddenFields: list[str] = []


class DeleteFieldPermsByResourceRequest(BaseModel):
    """删除指定资源和角色字段权限请求"""

    resource: str = Field(..., description="资源标识")
    role_id: str = Field(..., description="角色ID")
