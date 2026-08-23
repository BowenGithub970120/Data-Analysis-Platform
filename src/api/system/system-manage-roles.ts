/**
 * system-manage 角色管理 API
 *
 * 已从 Supabase 直连迁移到后端 /api/v1/iam/roles/* API
 * 使用 createRawApi 以获取原始响应（create/update/delete 无 data 字段）
 */
import { createRawApi } from '@/utils/http/api-base'
import type { RoleItem, RoleMenuRow } from './system-manage.types'
import type { ApiResponse } from '@/types/api'

const { get, post, put, req } = createRawApi('/api/v1/iam/roles')

// ─── 后端响应类型 ───────────────────────────────────────────────────────────

/** 后端 RoleResponse (camelCase) */
interface IamRoleResponse {
  id: string
  name: string
  code: string
  description: string
  permissions: string[]
  isSystem: boolean
  createdAt: string
  updatedAt: string
}

/** 后端角色列表响应（扩展自统一 ApiResponse） */
interface IamRoleListResponse extends ApiResponse<IamRoleResponse[]> {
  success: boolean
}

/** 后端通用操作响应（扩展自统一 ApiResponse） */
interface IamGenericResponse extends ApiResponse<unknown> {
  success: boolean
  error?: string
}

/** 后端单个角色响应（扩展自统一 ApiResponse） */
interface _IamRoleDetailResponse extends ApiResponse<IamRoleResponse> {
  success: boolean
}

// ─── 适配函数：后端 camelCase → 前端 snake_case ─────────────────────────────

function adaptRole(item: IamRoleResponse): RoleItem {
  return {
    id: item.id,
    role_id: item.id,
    role_name: item.name,
    roleName: item.name,
    role_code: item.code,
    roleCode: item.code,
    description: item.description,
    enabled: true, // 后端 Role 实体目前没有 enabled 字段，默认 true
    created_at: item.createdAt,
    createdAt: item.createdAt,
    updated_at: item.updatedAt,
    updatedAt: item.updatedAt
  }
}

// ─── 导出函数（保持原有签名不变）────────────────────────────────────────────

/** 获取所有用户可分配的角色（与 fetchGetRoleList 相同，不分页） */
export async function fetchGetEnableRoleList() {
  const result = await get<IamRoleListResponse>('/list', { keyword: '' })
  const roles = (result.data || []).map(adaptRole)
  return { data: roles, error: null, total: roles.length }
}

/** 获取角色列表（分页 + 搜索） */
export async function fetchGetRoleList(params: Api.SystemManage.RoleSearchParams) {
  const {
    roleName,
    roleCode,
    description: _desc,
    enabled: _enabled,
    startTime: _st,
    endTime: _et,
    from = 0,
    to = 9
  } = params

  // 后端 /list 只支持 keyword 参数，不支持分页和高级过滤
  // 使用 roleName 或 roleCode 作为 keyword
  const keyword = roleName?.trim() || roleCode?.trim() || ''

  const result = await get<IamRoleListResponse>('/list', keyword ? { keyword } : {})

  let roles = (result.data || []).map(adaptRole)

  // 前端分页（后端 /list 不支持分页，全量返回后前端切片）
  const total = roles.length
  roles = roles.slice(from, to + 1)

  return { data: roles, error: null, total }
}

/** 删除角色 */
export async function deleteRole(params: Api.SystemManage.RoleListItem) {
  const { id } = params
  if (!id) return { data: null, error: { message: '缺少角色ID' }, total: null }

  const result = await req<IamGenericResponse>(`/${id}`, { method: 'DELETE' })

  if (result && !result.success) {
    return { data: null, error: { message: result.error || '删除失败' }, total: null }
  }

  return { data: null, error: null, total: null }
}

/** 新增角色 */
export async function addRole(params: Api.SystemManage.RoleListItem) {
  const body = {
    name: params.roleName || '',
    code: params.roleCode || '',
    description: params.description || '',
    is_system: false
  }

  const result = await post<IamGenericResponse>('/create', body)

  if (result && !result.success) {
    return { data: null, error: { message: result.error || '创建失败' }, total: null }
  }

  return { data: result, error: null, total: null }
}

/** 编辑角色 */
export async function editRole(params: Api.SystemManage.RoleListItem) {
  const { id } = params
  if (!id) return { data: null, error: { message: '缺少角色ID' }, total: null }

  const body: Record<string, unknown> = {}
  if (params.roleName) body.name = params.roleName
  if (params.description) body.description = params.description

  const result = await put<IamGenericResponse>(`/${id}`, body)

  if (result && !result.success) {
    return { data: null, error: { message: result.error || '更新失败' }, total: null }
  }

  return { data: result, error: null, total: null }
}

/** 获取当前角色拥有的菜单（保留 Supabase 直连，后端暂无此 API） */
export async function getCurrentRoleMenus(params: { id?: string }) {
  // 保留 Supabase 直连：后端 IAM 目前没有 sys_role_menu 对应的 API
  // 此函数仅被 role-permission-dialog 使用，暂时保留原逻辑
  const { useSupabase } = await import('@/hooks')
  const { supabase } = useSupabase()

  const { id } = params
  if (!id) return { data: null, error: { message: '缺少角色ID' }, total: null }

  const { data, error, count } = (await supabase
    .from('sys_role_menu')
    .select()
    .eq('role_id', id!)) as unknown as {
    data: RoleMenuRow[] | null
    error: { message: string } | null
    count: number | null
  }

  return { data, error, total: count }
}
