/**
 * IAM Repository — 身份认证与访问管理领域数据访问层
 * 封装 @/api/iam 调用，解耦 Store 与 API 直连
 * 处理 API 返回类型与 Store 领域类型之间的映射
 */
import {
  login as apiLogin,
  logout as apiLogout,
  register as apiRegister,
  fetchCurrentUser as apiFetchCurrentUser,
  fetchUsers as apiFetchUsers,
  fetchUserById as apiFetchUserById,
  createUser as apiCreateUser,
  updateUser as apiUpdateUser,
  deleteUser as apiDeleteUser,
  fetchRoles as apiFetchRoles,
  fetchPermissions as apiFetchPermissions,
  assignRole as apiAssignRole,
  revokeRole as apiRevokeRole
} from '@/api/iam'
import type {
  LoginPayload,
  RegisterPayload,
  UserCreatePayload,
  User as ApiUser,
  Role as ApiRole,
  Permission as ApiPermission,
  UserListParams
} from '@/api/iam'

// ─── Store 领域类型（与 API 类型不同，需要映射）──────────────────────────

export interface User {
  id: string
  username: string
  email: string
  avatar?: string
  roles: string[]
  permissions: string[]
  created_at: string
  updated_at: string
}

export interface Role {
  id: string
  name: string
  description: string
  permissions: string[]
  created_at: string
  updated_at: string
}

export interface Permission {
  id: string
  name: string
  code: string
  description: string
  resource: string
  action: string
}

export interface LoginParams {
  username: string
  password: string
}

export interface RegisterParams {
  username: string
  email: string
  password: string
}

export interface CreateUserParams {
  username: string
  email: string
  password: string
  roles?: string[]
}

export interface UpdateUserParams {
  username?: string
  email?: string
  password?: string
  roles?: string[]
}

export interface AssignRoleParams {
  userId: string
  roleId: string
}

// ─── 类型映射工具 ────────────────────────────────────────────────────────

function mapApiUserToStoreUser(apiUser: ApiUser): User {
  return {
    id: apiUser.id,
    username: apiUser.username,
    email: apiUser.email,
    avatar: apiUser.avatar,
    roles: apiUser.roles?.map((r) => (typeof r === 'string' ? r : r.id)) ?? [],
    permissions: apiUser.permissions?.map((p) => (typeof p === 'string' ? p : p.code)) ?? [],
    created_at: apiUser.created_at,
    updated_at: apiUser.updated_at
  }
}

function mapApiRoleToStoreRole(apiRole: ApiRole): Role {
  return {
    id: apiRole.id,
    name: apiRole.name,
    description: apiRole.description,
    permissions: apiRole.permissions?.map((p) => (typeof p === 'string' ? p : p.code)) ?? [],
    created_at: apiRole.created_at,
    updated_at: apiRole.updated_at
  }
}

function mapApiPermissionToStorePermission(apiPerm: ApiPermission): Permission {
  return {
    id: apiPerm.id,
    name: apiPerm.name,
    code: apiPerm.code,
    description: apiPerm.description,
    resource: apiPerm.resource,
    action: apiPerm.action
  }
}

// ─── Repository ──────────────────────────────────────────────────────────

export class IamRepository {
  /** 用户登录 */
  async login(params: LoginParams) {
    const result = await apiLogin(params as LoginPayload)
    return {
      token: result.token,
      user: mapApiUserToStoreUser(result.user)
    }
  }

  /** 用户登出 */
  async logout() {
    return await apiLogout()
  }

  /** 用户注册 */
  async register(params: RegisterParams) {
    return await apiRegister(params as RegisterPayload)
  }

  /** 获取当前用户 */
  async fetchCurrentUser(): Promise<User> {
    const apiUser = await apiFetchCurrentUser()
    return mapApiUserToStoreUser(apiUser)
  }

  /** 获取用户列表 */
  async fetchUsers(params?: { page?: number; pageSize?: number; keyword?: string }) {
    const result = await apiFetchUsers(params as UserListParams | undefined)
    return {
      data: (result.data ?? []).map(mapApiUserToStoreUser),
      total: result.total
    }
  }

  /** 获取单个用户详情 */
  async fetchUserById(userId: string) {
    return await apiFetchUserById(userId)
  }

  /** 创建用户 */
  async createUser(params: CreateUserParams) {
    return await apiCreateUser(params as UserCreatePayload)
  }

  /** 更新用户 */
  async updateUser(userId: string, params: UpdateUserParams) {
    return await apiUpdateUser(userId, params as Partial<UserCreatePayload>)
  }

  /** 删除用户 */
  async deleteUser(userId: string) {
    return await apiDeleteUser(userId)
  }

  /** 获取角色列表 */
  async fetchRoles(): Promise<Role[]> {
    const apiRoles = await apiFetchRoles()
    return (apiRoles ?? []).map(mapApiRoleToStoreRole)
  }

  /** 获取权限列表 */
  async fetchPermissions(): Promise<Permission[]> {
    const apiPerms = await apiFetchPermissions()
    return (apiPerms ?? []).map(mapApiPermissionToStorePermission)
  }

  /** 分配角色 */
  async assignRole(userId: string, roleId: string) {
    return await apiAssignRole(userId, roleId)
  }

  /** 撤销角色 */
  async revokeRole(userId: string, roleId: string) {
    return await apiRevokeRole(userId, roleId)
  }
}

let _instance: IamRepository | null = null
export const useIamRepository = () => {
  if (!_instance) _instance = new IamRepository()
  return _instance
}
