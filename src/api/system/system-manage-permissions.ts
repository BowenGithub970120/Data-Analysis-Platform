/**
 * system-manage-permissions API
 *
 * 角色分配按钮权限对话框所需的后端交互层。
 * 数据源：Supabase 表 sys_menu / iam_permissions / sys_role_button_permissions
 *
 * 命名规范：domain:resource:action
 *  示例：system:role:add / article:list:export / market-data:delete
 *
 * 注：saveRoleButtonPermissions / getRoleButtonPermissions 在
 *  system-manage-menus.ts 已有定义，本文件 re-export 避免重复实现。
 */
import { ElMessage } from '@/utils/element'
import { useSupabase } from '@/hooks'
import {
  saveRoleButtonPermissions as _saveRoleButtonPermissions,
  getRoleButtonPermissions as _getRoleButtonPermissions
} from './system-manage-menus'
import type { SupabaseResult } from './system-manage.types'

const { supabase, responseHandle } = useSupabase()

/** 权限条目（与后端 iam_permissions 表对齐） */
export interface PermissionItem {
  code: string
  name: string
  domain: string
  resource: string
  action: string
  method: string
  path: string
}

/**
 * 拉取全量权限列表（按钮清单）
 *
 * 真实表：iam_permissions（plan-role-permission-2026-07-09.md T0.3）
 * 当前若表不存在 / 列为空，返回空数组（调用方应在前端 button-permissions.ts 兜底）
 */
export async function fetchAllPermissions() {
  try {
    const result = await responseHandle<PermissionItem[]>(
      () =>
        supabase
          .from('iam_permissions')
          .select('code, name, domain, resource, action, method, path')
          .order('code', { ascending: true }) as unknown as Promise<{
          data: PermissionItem[] | null
          error: { message: string } | null
          count: number | null
        }>,
      {
        showMessage: false,
        ignoreCheck: true
      }
    )
    return { data: (result.data || []) as PermissionItem[], error: result.error }
  } catch (error) {
    return { data: [] as PermissionItem[], error }
  }
}

/**
 * 按菜单路径拉取权限列表
 *
 * @param menuPath 菜单 path（与 sys_menu.path 对齐）
 */
export async function fetchPermissionsByMenu(menuPath: string) {
  try {
    const result = await responseHandle<PermissionItem[]>(
      () =>
        supabase
          .from('iam_permissions')
          .select('code, name, domain, resource, action, method, path')
          .like('path', `${menuPath}%`) as unknown as Promise<{
          data: PermissionItem[] | null
          error: { message: string } | null
          count: number | null
        }>,
      {
        showMessage: false,
        ignoreCheck: true
      }
    )
    return { data: (result.data || []) as PermissionItem[], error: result.error }
  } catch (error) {
    return { data: [] as PermissionItem[], error }
  }
}

/** Re-export：避免在 dialog 内重复实现 */
export const saveRoleButtonPermissions = _saveRoleButtonPermissions
export const getRoleButtonPermissions = _getRoleButtonPermissions
