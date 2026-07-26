/**
 * =============================================================================
 * Supabase 类型定义
 * 项目：数据分析平台
 * =============================================================================
 */

import {
  type RoleCode,
  type RoleType,
  type UserStatus,
  type LoginStatus,
  type MenuType,
  type Gender
} from '@/config/supabase.config'

/**
 * 角色类型
 */
export interface Role {
  id: string
  roleCode: RoleCode
  roleName: string
  roleType: RoleType
  description?: string
  enabled: boolean
  createTime: string
  updateTime: string
}

/**
 * 用户类型
 */
export interface AppUser {
  id: string
  authUserId: string
  userEmail: string
  userName: string
  nickName?: string
  userPhone?: string
  userGender?: Gender
  avatar?: string
  status: UserStatus
  roleId?: string
  deptId?: string
  tags?: string[]
  remark?: string
  createTime: string
  updateTime: string
  // 关联数据
  roles?: Role
  departments?: Department
}

/**
 * 菜单类型
 */
export interface Menu {
  id: string
  parentId?: string
  path: string
  name: string
  component?: string
  type: MenuType
  sort: number
  meta: MenuMeta
  createTime: string
  updateTime: string
  // 前端使用
  children?: Menu[]
}

/**
 * 菜单元数据
 */
export interface MenuMeta {
  title: string
  icon?: string
  hidden?: boolean
  keepAlive?: boolean
  alwaysShow?: boolean
  breadcrumb?: boolean
  affix?: boolean
  noCache?: boolean
  activeMenu?: string
  [key: string]: unknown
}

/**
 * 角色菜单关联
 */
export interface RoleMenu {
  id: string
  roleId: string
  menuId: string
  createTime: string
}

/**
 * 登录日志
 */
export interface LoginLog {
  id: string
  userEmail: string
  ipAddress: string
  userAgent?: string
  loginStatus: LoginStatus
  failReason?: string
  loginTime: string
}

/**
 * IP白名单
 */
export interface IpWhitelist {
  id: string
  ipAddress: string
  description?: string
  enabled: boolean
  createTime: string
  updateTime: string
}

/**
 * 部门类型
 */
export interface Department {
  id: string
  deptName: string
  deptCode?: string
  parentId?: string
  description?: string
  enabled: boolean
  createTime: string
  updateTime: string
  // 前端使用
  children?: Department[]
}

/**
 * 用户会话信息
 */
export interface UserSession {
  user: AppUser
  role: Role
  permissions: string[]
  menus: Menu[]
}

/**
 * 登录参数
 */
export interface LoginParams {
  email: string
  password: string
}

/**
 * 注册参数
 */
export interface RegisterParams {
  email: string
  password: string
  userName?: string
  nickName?: string
}

/**
 * 更新用户参数
 */
export interface UpdateUserParams {
  id: string
  userName?: string
  nickName?: string
  userPhone?: string
  userGender?: Gender
  avatar?: string
  status?: UserStatus
  roleId?: string
  deptId?: string
  tags?: string[]
  remark?: string
}

/**
 * 创建用户参数
 */
export interface CreateUserParams {
  userEmail: string
  password: string
  userName: string
  nickName?: string
  userPhone?: string
  userGender?: Gender
  avatar?: string
  status?: UserStatus
  roleId?: string
  deptId?: string
  remark?: string
}

/**
 * 用户查询参数
 */
export interface UserSearchParams {
  userName?: string
  userPhone?: string
  userGender?: Gender
  userEmail?: string
  status?: UserStatus
  roleId?: string
  deptId?: string
  from?: number
  to?: number
}

/**
 * 角色查询参数
 */
export interface RoleSearchParams {
  roleName?: string
  roleCode?: string
  roleType?: RoleType
  enabled?: boolean
  from?: number
  to?: number
}

/**
 * 菜单查询参数
 */
export interface MenuSearchParams {
  name?: string
  path?: string
  type?: MenuType
  parentId?: string
}

/**
 * 分页响应
 */
export interface PaginatedResponse<T> {
  data: T[]
  total: number
  from: number
  to: number
}

/**
 * Supabase 查询响应（与 types/api.ts 中的 ApiResponse 不同，此为 Supabase SDK 返回格式）
 */
export interface SupabaseApiResponse<T = unknown> {
  data: T | null
  error: unknown | null
  total?: number
}
