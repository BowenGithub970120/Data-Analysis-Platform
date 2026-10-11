/**
 * system-manage-permissions API
 *
 * 角色分配按钮权限对话框所需的后端交互层。
 * 数据源：Supabase 表 sys_menu / iam_permissions / sys_role_button_permissions
 *
 * 命名规范：domain:resource:action
 *  示例：iam:role:add / article:list:export / market-data:delete
 *
 * 注：saveRoleButtonPermissions / getRoleButtonPermissions 在
 *  system-manage-menus.ts 已有定义，本文件 re-export 避免重复实现。
 */
import { useSupabase } from '@/composables'
import { createApi } from '@/utils/http/api-base'
import {
  saveRoleButtonPermissions as _saveRoleButtonPermissions,
  getRoleButtonPermissions as _getRoleButtonPermissions
} from './system-manage-menus'

const { supabase, responseHandle } = useSupabase()
const { req: iamReq } = createApi('/api/v1/iam')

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
 * 数据源优先级：
 *  1. Supabase iam_permissions 表（plan-role-permission-2026-07-09.md T0.3）
 *  2. Fallback: 后端 /api/v1/iam/permissions/list
 */
export async function fetchAllPermissions() {
  // 数据源优先级：
  //  1. Supabase iam_permissions 表
  //  2. Supabase sys_role_button_permissions 表 (去重 button_key)
  //  3. 后端 /api/v1/iam/permissions/list
  //  4. 空数组

  // 尝试 1: Supabase iam_permissions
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
      { showMessage: false, ignoreCheck: true }
    )
    if (result.data && result.data.length > 0) {
      return { data: result.data as PermissionItem[], error: result.error }
    }
  } catch {
    /* fall through */
  }

  // 尝试 2: Supabase sys_role_button_permissions 去重 button_key
  try {
    const bpResult = await responseHandle<{ button_key: string }[]>(
      () =>
        supabase.from('sys_role_button_permissions').select('button_key') as unknown as Promise<{
          data: { button_key: string }[] | null
          error: { message: string } | null
        }>,
      { showMessage: false, ignoreCheck: true }
    )
    if (bpResult.data && bpResult.data.length > 0) {
      const seen = new Set<string>()
      const mapped: PermissionItem[] = []
      for (const row of bpResult.data) {
        const key =
          (row as { button_key?: string; buttonKey?: string }).button_key ||
          (row as { button_key?: string; buttonKey?: string }).buttonKey
        if (!key || seen.has(key)) continue
        seen.add(key)
        mapped.push({
          code: key,
          name: key,
          domain: '',
          resource: '',
          action: '',
          method: '',
          path: ''
        })
      }
      if (mapped.length > 0) {
        return { data: mapped, error: null }
      }
    }
  } catch {
    /* fall through */
  }

  // 尝试 3: 后端 IAM
  try {
    const fallback = await iamReq<PermissionItem[]>('/permissions/list')
    const list: PermissionItem[] = Array.isArray(fallback) ? fallback : []
    const mapped: PermissionItem[] = list.map((p: PermissionItem) => ({
      code: p.code,
      name: p.name,
      domain: p.domain || p.resource || '',
      resource: p.resource || '',
      action: p.action || '',
      method: p.method || '',
      path: p.path || p.resource || ''
    }))
    return { data: mapped, error: null }
  } catch {
    /* fall through */
  }

  return { data: [] as PermissionItem[], error: null }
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
