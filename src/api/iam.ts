/**
 * IAM (身份认证) API module
 * 对接后端 /api/iam/* 路由
 */
import { createApi } from '@/utils/http/api-base'

const { req } = createApi('/api/v1/iam')

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export type UserStatus = 'active' | 'inactive' | 'locked'
export type PermissionEffect = 'allow' | 'deny'

export interface User {
  id: string
  username: string
  email: string
  phone?: string
  avatar?: string
  status: UserStatus
  roles: Role[]
  permissions: Permission[]
  created_at: string
  updated_at: string
  last_login_at?: string
}

export interface Role {
  id: string
  name: string
  code: string
  description: string
  permissions: Permission[]
  user_count: number
  created_at: string
  updated_at: string
}

export interface Permission {
  id: string
  name: string
  code: string
  resource: string
  action: string
  effect: PermissionEffect
  description: string
  created_at: string
}

export interface PaginationParams {
  page?: number
  page_size?: number
  keyword?: string
}

export interface UserListParams extends PaginationParams {
  status?: UserStatus
  role_id?: string
}

export interface LoginPayload {
  username: string
  password: string
  remember_me?: boolean
}

export interface RegisterPayload {
  username: string
  email: string
  password: string
  phone?: string
}

export interface UserCreatePayload {
  username: string
  email: string
  password?: string
  phone?: string
  status?: UserStatus
  role_ids?: string[]
}

export interface RoleCreatePayload {
  name: string
  code: string
  description?: string
  permission_ids?: string[]
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

export const iamApi = {
  // ── 认证 ─────────────────────────────────────────────────────────────────

  /** 用户登录 */
  login(payload: LoginPayload) {
    return req<{ token: string; user: User }>('/auth/login', { method: 'POST', body: payload })
  },

  /** 用户登出 */
  logout() {
    return req<{ success: boolean }>('/auth/logout', { method: 'POST' })
  },

  /** 用户注册 */
  register(payload: RegisterPayload) {
    return req<{ token: string; user: User }>('/auth/register', { method: 'POST', body: payload })
  },

  /** 刷新令牌 */
  refreshToken() {
    return req<{ token: string }>('/auth/refresh', { method: 'POST' })
  },

  /** 获取当前用户 */
  fetchCurrentUser() {
    return req<User>('/auth/me')
  },

  // ── 用户管理 ─────────────────────────────────────────────────────────────

  /** 获取用户列表 */
  fetchUsers(params?: UserListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: User[]; total: number }>(qs ? `/users?${qs}` : '/users')
  },

  /** 获取单个用户 */
  fetchUserById(id: string) {
    return req<User>(`/users/${id}`)
  },

  /** 创建用户 */
  createUser(payload: UserCreatePayload) {
    return req<User>('/users', { method: 'POST', body: payload })
  },

  /** 更新用户 */
  updateUser(id: string, payload: Partial<UserCreatePayload>) {
    return req<User>(`/users/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除用户 */
  deleteUser(id: string) {
    return req<{ deleted: boolean; id: string }>(`/users/${id}`, { method: 'DELETE' })
  },

  /** 修改密码 */
  changePassword(id: string, oldPassword: string, newPassword: string) {
    return req<{ success: boolean }>(`/users/${id}/password`, {
      method: 'PUT',
      body: { old_password: oldPassword, new_password: newPassword }
    })
  },

  // ── 角色管理 ─────────────────────────────────────────────────────────────

  /** 获取角色列表 */
  fetchRoles() {
    return req<Role[]>('/roles')
  },

  /** 获取单个角色 */
  fetchRoleById(id: string) {
    return req<Role>(`/roles/${id}`)
  },

  /** 创建角色 */
  createRole(payload: RoleCreatePayload) {
    return req<Role>('/roles', { method: 'POST', body: payload })
  },

  /** 更新角色 */
  updateRole(id: string, payload: Partial<RoleCreatePayload>) {
    return req<Role>(`/roles/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除角色 */
  deleteRole(id: string) {
    return req<{ deleted: boolean; id: string }>(`/roles/${id}`, { method: 'DELETE' })
  },

  // ── 权限管理 ─────────────────────────────────────────────────────────────

  /** 获取权限列表 */
  fetchPermissions() {
    return req<Permission[]>('/permissions')
  },

  /** 获取用户权限 */
  fetchUserPermissions(userId: string) {
    return req<Permission[]>(`/users/${userId}/permissions`)
  },

  // ── 角色分配 ─────────────────────────────────────────────────────────────

  /** 分配角色给用户 */
  assignRole(userId: string, roleId: string) {
    return req<{ success: boolean }>(`/users/${userId}/roles/${roleId}`, { method: 'POST' })
  },

  /** 撤销用户角色 */
  revokeRole(userId: string, roleId: string) {
    return req<{ success: boolean }>(`/users/${userId}/roles/${roleId}`, { method: 'DELETE' })
  },

  // ── 权限检查 ─────────────────────────────────────────────────────────────

  /** 检查用户权限 */
  checkPermission(userId: string, permissionCode: string) {
    return req<{ allowed: boolean }>(
      `/users/${userId}/check-permission?permission=${permissionCode}`
    )
  },

  /** 批量检查用户权限 */
  checkPermissions(userId: string, permissionCodes: string[]) {
    return req<{ results: Record<string, boolean> }>(`/users/${userId}/check-permissions`, {
      method: 'POST',
      body: { permissions: permissionCodes }
    })
  }
}

// Named exports for store imports
export const {
  login,
  logout,
  register,
  refreshToken,
  fetchCurrentUser,
  fetchUsers,
  fetchUserById,
  createUser,
  updateUser,
  deleteUser,
  changePassword,
  fetchRoles,
  fetchRoleById,
  createRole,
  updateRole,
  deleteRole,
  fetchPermissions,
  assignRole,
  revokeRole,
  checkPermission,
  checkPermissions
} = iamApi

export default iamApi
