/**
 * system-manage 角色管理 API
 */
import { useSupabase } from '@/hooks'
import { toNextDayStartUTC, toStartOfDayUTC } from '@/utils'
import type { AppRouteRecord } from '@/types/router'
import type { RoleItem, RoleMenuRow, SupabaseResult } from './system-manage.types'

const { supabase, keysToSnakeDeep, responseHandle } = useSupabase()

// 获取所有用户可分配的角色
export async function fetchGetEnableRoleList() {
  return await responseHandle<RoleItem[]>(
    () =>
      supabase.from('roles').select() as unknown as Promise<{
        data: RoleItem[] | null
        error: { message: string } | null
        count: number | null
      }>,
    { ignoreCheck: true }
  )
}

// 获取角色列表
export async function fetchGetRoleList(params: Api.SystemManage.RoleSearchParams) {
  const {
    roleName,
    roleCode,
    description,
    enabled,
    startTime = '',
    endTime = '',
    from = 0,
    to = 9
  } = params

  let query = supabase
    .from('roles')
    .select('*', { count: 'exact' })
    .order('create_time', { ascending: false })
    .range(from, to)

  if (roleName && roleName.trim()) {
    query = query.ilike('role_name', `%${roleName}%`)
  }
  if (roleCode && roleCode.trim()) {
    query = query.eq('role_code', roleCode)
  }
  if (description && description.trim()) {
    query = query.ilike('description', `%${description}%`)
  }
  if (enabled !== undefined && enabled !== null) {
    query = query.eq('enabled', enabled)
  }
  if (startTime && startTime.trim()) {
    query = query.gte('create_time', toStartOfDayUTC(startTime))
  }
  if (endTime && endTime.trim()) {
    query = query.lte('create_time', toNextDayStartUTC(endTime))
  }

  return await responseHandle<RoleItem[]>(
    () =>
      query as unknown as Promise<{
        data: RoleItem[] | null
        error: { message: string } | null
        count: number | null
      }>,
    { ignoreCheck: true }
  )
}

/*删除角色*/
export async function deleteRole(params: Api.SystemManage.RoleListItem) {
  const { id } = params
  return await responseHandle(
    () =>
      supabase.from('roles').delete().eq('id', id!) as unknown as Promise<{
        data: null
        error: { message: string } | null
        count: number | null
      }>,
    {
      showMessage: true
    }
  )
}

/*新增角色*/
export async function addRole(params: Api.SystemManage.RoleListItem) {
  return await responseHandle(
    () =>
      supabase
        .from('roles')
        .insert(
          keysToSnakeDeep<Record<string, unknown>>(params) as never
        ) as unknown as SupabaseResult,
    {
      showMessage: true,
      message: '角色添加成功'
    }
  )
}

/*编辑角色*/
export async function editRole(params: Api.SystemManage.RoleListItem) {
  const { id } = params
  return await responseHandle(
    () =>
      supabase
        .from('roles')
        .update(keysToSnakeDeep<Record<string, unknown>>(params) as never)
        .eq('id', id!) as unknown as SupabaseResult,
    {
      showMessage: true,
      message: '角色更新成功'
    }
  )
}

/*获取当前角色拥有的菜单*/
export async function getCurrentRoleMenus(params: AppRouteRecord) {
  const { id } = params
  return await responseHandle<RoleMenuRow[]>(
    () =>
      supabase.from('sys_role_menu').select().eq('role_id', id!) as unknown as Promise<{
        data: RoleMenuRow[] | null
        error: { message: string } | null
        count: number | null
      }>,
    {
      ignoreCheck: true
    }
  )
}
