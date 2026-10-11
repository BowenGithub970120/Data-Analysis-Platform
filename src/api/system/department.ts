/**
 * 部门管理 API
 * 通过 Supabase 直连操作 departments 表
 */
import { useSupabase } from '@/composables'

function getSupabase() {
  return useSupabase()
}

export interface Department {
  id?: string
  deptName: string
  deptCode?: string
  parentId?: string
  leader?: string
  phone?: string
  email?: string
  sort?: number
  status?: string
  description?: string
  enabled?: boolean
  createTime?: string
  createdAt?: string
  children?: Department[]
}

export async function fetchDepartmentsList(params?: {
  deptName?: string
  status?: string
}): Promise<{ data: Department[]; total: number }> {
  const { supabase } = getSupabase()
  let query = supabase.from('departments').select('*', { count: 'exact' })
  if (params?.deptName) query = query.ilike('dept_name', `%${params.deptName}%`)
  if (params?.status) query = query.eq('status', params.status)
  const { data, error, count } = await query.order('created_at', { ascending: false })
  if (error) throw error
  // 将 snake_case 字段映射为驼峰以匹配前端接口
  const mapped = (data ?? []).map((item) => ({
    id: item.id,
    deptName: item.dept_name,
    deptCode: item.dept_code,
    parentId: item.parent_id,
    leader: item.leader,
    phone: item.phone,
    email: item.email,
    sort: item.sort,
    status: item.status ?? '1',
    description: item.description,
    enabled: item.enabled,
    createTime: item.created_at,
    createdAt: item.created_at
  })) as Department[]
  return { data: mapped, total: count ?? 0 }
}

export async function addDepartment(data: Omit<Department, 'id'>): Promise<Department> {
  const { supabase } = getSupabase()
  // 使用 upsert 代替 insert，避免 409 唯一约束冲突
  const { data: result, error } = await supabase
    .from('departments')
    .upsert(
      {
        dept_name: data.deptName,
        dept_code: data.deptCode,
        parent_id: data.parentId || null,
        leader: data.leader ?? null,
        phone: data.phone ?? null,
        email: data.email ?? null,
        sort: data.sort ?? 0,
        status: data.status ?? '1',
        description: data.description,
        enabled: data.enabled ?? true
      },
      {
        onConflict: 'dept_code', // 如果 dept_code 冲突，则更新现有记录
        ignoreDuplicates: false
      }
    )
    .select()
    .single()
  if (error) throw error
  return result as unknown as Department
}

export async function updateDepartment(id: string, data: Partial<Department>): Promise<Department> {
  const { supabase } = getSupabase()
  // 动态构造 supabase update payload（字段名需匹配 db schema）
  const updatePayload: Record<string, unknown> = {}
  if (data.deptName !== undefined) updatePayload.dept_name = data.deptName
  if (data.deptCode !== undefined) updatePayload.dept_code = data.deptCode
  if (data.parentId !== undefined) updatePayload.parent_id = data.parentId || null
  if (data.leader !== undefined) updatePayload.leader = data.leader
  if (data.phone !== undefined) updatePayload.phone = data.phone
  if (data.email !== undefined) updatePayload.email = data.email
  if (data.sort !== undefined) updatePayload.sort = data.sort
  if (data.status !== undefined) updatePayload.status = data.status
  if (data.description !== undefined) updatePayload.description = data.description
  if (data.enabled !== undefined) updatePayload.enabled = data.enabled
  const { data: result, error } = await supabase
    .from('departments')
    .update(updatePayload as never)
    .eq('id', id)
    .select()
    .single()
  if (error) throw error
  return result as unknown as Department
}

export async function deleteDepartment(id: string): Promise<void> {
  const { supabase } = getSupabase()
  const { error } = await supabase.from('departments').delete().eq('id', id)
  if (error) throw error
}
