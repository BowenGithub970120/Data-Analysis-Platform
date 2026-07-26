/**
 * system-manage 模块类型定义
 * 仅包含本地特有的接口，通用业务类型使用全局 Api.SystemManage 命名空间
 */

/** 角色信息（数据库行） */
export interface RoleItem {
  id?: string
  role_id?: string
  role_name?: string
  roleName?: string
  role_code?: string
  roleCode?: string
  role_type?: string
  description?: string
  enabled?: boolean
  created_at?: string
  createdAt?: string
  updated_at?: string
  updatedAt?: string
}

/** 菜单信息（数据库行） */
export interface MenuItem {
  id: string
  name?: string
  path?: string
  component?: string | null
  type?: string
  sort?: number
  meta?: Record<string, unknown> | null
  parentId?: string | null
  parent_id?: string | null
  parent?: MenuItem | null
  children?: MenuItem[]
  created_at?: string
  updated_at?: string
  [key: string]: unknown
}

/** 按钮权限行 */
export interface FrontendButtonPermissionRow {
  role_id: string
  button_key: string
}

/** 菜单权限同步结果 */
export interface FrontendMenuPermissionSyncResult {
  menuCount: number
  menuPermissionCount: number
  buttonPermissionCount: number
}

/** Supabase 查询/变更的通用返回类型（PostgrestBuilder 是 PromiseLike） */
export type SupabaseResult = PromiseLike<{
  data: unknown
  error: { message: string } | null
  count: number | null
}>

/** 菜单同步参数 */
export interface MenuSyncPayload {
  id: string
  parentId?: string | null
  parent_id?: string | null
  path: string
  name: string
  component?: string
  type?: string
  sort?: number
  meta?: Record<string, unknown>
}

/** 角色菜单权限行 */
export interface RoleMenuRow {
  role_id: string
  menu_id: string
}
