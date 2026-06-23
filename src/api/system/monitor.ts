/**
 * 监控模块 API
 * 包含在线用户、操作日志、登录日志、系统日志、IP白名单、服务器监控
 *
 * 日志类数据（操作日志、系统日志、登录日志、在线用户）统一存储在本地 SQLite
 * 通过 Python 统一后端（端口 8002）读写，不依赖 Supabase。
 */
import { useSupabase } from '@/hooks'

// ⚠️ useSupabase() 必须在函数内部调用，避免在模块顶层调用 Composable（违反 Vue Composition API 规范）
function getSupabase() {
  return useSupabase()
}

/** Supabase 变更操作的通用返回类型（PostgrestBuilder 是 PromiseLike 非 Promise） */
type SupabaseResult = PromiseLike<{
  data: unknown
  error: { message: string } | null
  count: number | null
}>

// 日志服务已合并到 Python 统一后端（端口 8002）
import { logsGet, logsRequest } from '@/utils/http/logs-client'
import { authFetch } from '@/utils/http/auth-fetch'

// ─── 在线用户 ────────────────────────────────────────────────────────────────

export interface OnlineUser {
  id?: string
  userId?: string
  userName?: string
  nickName?: string
  ip?: string
  loginTime?: string
  lastActiveTime?: string
  browser?: string
  os?: string
  sessionId?: string
}

export async function fetchOnlineUsers(params?: {
  user_email?: string
  status?: string
  userName?: string
  current?: number
  size?: number
}) {
  const current = params?.current ?? 1
  const size = params?.size ?? 20
  try {
    return await logsGet('/online-users', {
      current,
      size,
      user_email: params?.user_email,
      status: params?.status
    })
  } catch (error) {
    console.error('[monitor->size] request failed:', error)
    return { records: [], total: 0, current, size }
  }
}

export async function forceOfflineUser(sessionId: string) {
  if (!sessionId) {
    return { data: null, error: new Error('sessionId 不能为空') }
  }
  try {
    await logsRequest('POST', `/online-users/${encodeURIComponent(sessionId)}/offline`)
    return { data: true, error: null }
  } catch (e) {
    return { data: null, error: e }
  }
}

// ─── 操作日志 ────────────────────────────────────────────────────────────────

export interface OperationLog {
  id?: string
  userId?: string
  userName?: string
  user_email?: string
  user_name?: string
  module?: string
  action?: string
  operation_type?: string
  description?: string
  operation_desc?: string
  ip?: string
  ip_address?: string
  status?: string
  response_status?: number
  response_message?: string
  duration?: number
  execution_time?: number
  createTime?: string
  created_at?: string
  requestParams?: unknown
  request_params?: unknown
  request_method?: string
  request_url?: string
}

export async function fetchOperationLogs(params?: {
  user_email?: string
  userEmail?: string
  userName?: string
  module?: string
  operation_type?: string
  operationType?: string
  action?: string
  startTime?: string
  endTime?: string
  current?: number
  size?: number
}) {
  const current = params?.current ?? 1
  const size = params?.size ?? 20
  try {
    return await logsGet('/operation-logs', {
      current,
      size,
      user_email: params?.user_email || params?.userEmail,
      module: params?.module,
      operation_type: params?.operation_type || params?.operationType || params?.action,
      startTime: params?.startTime,
      endTime: params?.endTime
    })
  } catch (error) {
    console.error('[monitor->size] request failed:', error)
    return { records: [], total: 0, current, size }
  }
}

export async function deleteOperationLog(id: string) {
  try {
    await logsRequest('DELETE', `/operation-logs/${id}`)
    return { data: true, error: null }
  } catch (e) {
    return { data: null, error: e }
  }
}

export async function clearOperationLogs() {
  try {
    await logsRequest('DELETE', '/operation-logs')
    return { data: true, error: null }
  } catch (e) {
    return { data: null, error: e }
  }
}

// ─── 登录日志 ────────────────────────────────────────────────────────────────

export interface LoginLog {
  id?: string
  userId?: string
  userName?: string
  ip?: string
  status?: string
  failReason?: string
  browser?: string
  os?: string
  loginTime?: string
}

export async function fetchLoginLogs(params?: {
  userName?: string
  user_email?: string
  login_status?: string
  ip_address?: string
  status?: string
  startTime?: string
  endTime?: string
  current?: number
  size?: number
}) {
  const current = params?.current ?? 1
  const size = params?.size ?? 20
  try {
    return await logsGet('/login-logs', {
      current,
      size,
      user_email: params?.user_email || params?.userName,
      ip_address: params?.ip_address,
      login_status: params?.login_status || params?.status,
      startTime: params?.startTime,
      endTime: params?.endTime
    })
  } catch (error) {
    console.error('[monitor->size] request failed:', error)
    return { records: [], total: 0, current, size }
  }
}

export async function clearLoginLogs() {
  try {
    await logsRequest('DELETE', '/login-logs')
    return { data: true, error: null }
  } catch (e) {
    return { data: null, error: e }
  }
}

// ─── 系统日志 ────────────────────────────────────────────────────────────────

export async function fetchSystemLogs(params?: {
  log_level?: string
  logLevel?: string
  log_type?: string
  logType?: string
  module?: string
  level?: string
  keyword?: string
  startTime?: string
  endTime?: string
  current?: number
  size?: number
}) {
  const current = params?.current ?? 1
  const size = params?.size ?? 20
  try {
    return await logsGet('/system-logs', {
      current,
      size,
      log_level: params?.log_level || params?.logLevel || params?.level,
      log_type: params?.log_type || params?.logType,
      module: params?.module,
      startTime: params?.startTime,
      endTime: params?.endTime
    })
  } catch (error) {
    console.error('[monitor->size] request failed:', error)
    return { records: [], total: 0, current, size }
  }
}

export async function clearSystemLogs() {
  try {
    await logsRequest('DELETE', '/system-logs')
    return { data: true, error: null }
  } catch (e) {
    return { data: null, error: e }
  }
}

export async function compactLogsDatabase() {
  try {
    const result = await logsRequest('POST', '/logs/compact')
    return { data: result, error: null }
  } catch (e) {
    return { data: null, error: e }
  }
}

// ─── IP 白名单 ───────────────────────────────────────────────────────────────

export interface IpWhitelistItem {
  id?: string
  ip: string
  description?: string
  status?: string
  createTime?: string
}

export async function fetchIpWhitelist(params?: {
  ip?: string
  ip_address?: string
  enabled?: boolean
  current?: number
  size?: number
  from?: number
  to?: number
}) {
  const current = params?.current ?? 1
  const size = params?.size ?? 20
  const from = params?.from ?? (current - 1) * size
  const to = params?.to ?? from + size - 1
  const { supabase } = getSupabase()
  const { data, error, count } = await (() => {
    let q = supabase.from('ip_whitelist').select('*', { count: 'exact' })
    if (params?.ip) q = q.ilike('ip_address', `%${params.ip}%`)
    if (params?.ip_address) q = q.ilike('ip_address', `%${params.ip_address}%`)
    if (params?.enabled !== undefined && params?.enabled !== null)
      q = q.eq('enabled', params.enabled)
    return q.order('create_time', { ascending: false }).range(from, to)
  })()
  if (error) return { records: [], total: 0, current, size }
  return { records: data ?? [], total: count ?? 0, current, size }
}

export async function addIpWhitelist(data: Omit<IpWhitelistItem, 'id'>) {
  const { supabase, responseHandle } = getSupabase()
  return responseHandle(
    () =>
      supabase
        .from('ip_whitelist')
        .insert(data as never)
        .select()
        .single() as unknown as SupabaseResult
  )
}

export async function editIpWhitelist(id: string, data: Partial<IpWhitelistItem>) {
  const { supabase, responseHandle } = getSupabase()
  return responseHandle(
    () =>
      supabase
        .from('ip_whitelist')
        .update(data as never)
        .eq('id', id)
        .select()
        .single() as unknown as SupabaseResult
  )
}

export async function deleteIpWhitelist(id: string) {
  const { supabase, responseHandle } = getSupabase()
  return responseHandle(() => supabase.from('ip_whitelist').delete().eq('id', id))
}

// ─── 服务器监控 ──────────────────────────────────────────────────────────────

export interface ServerMetrics {
  cpu: { usage: number; cores: number }
  memory: { total: number; used: number; free: number; usage: number }
  disk: { total: number; used: number; free: number; usage: number }
  uptime: number
  loadAverage: number[]
  /** 额外透传字段，供 server-monitor 页面使用 */
  disk_list?: unknown[]
  network?: unknown
  process?: unknown
  system?: unknown
}

// ─── 部门管理 ─────────────────────────────────────────────────────────────────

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
  const { data, error, count } = await query.order('create_time', { ascending: false })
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
    createTime: item.create_time,
    createdAt: item.create_time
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

// ─── 在线用户别名 ─────────────────────────────────────────────────────────────
export const fetchOnlineUsersList = fetchOnlineUsers
export const forceUserOffline = forceOfflineUser

// ─── 操作日志别名 ─────────────────────────────────────────────────────────────
export const fetchOperationLogsList = fetchOperationLogs

// ─── 登录日志别名 ─────────────────────────────────────────────────────────────
export const fetchLoginLogsList = fetchLoginLogs

// ─── 系统日志 ─────────────────────────────────────────────────────────────────

export interface SystemLog {
  id?: string
  level?: string
  log_level?: string
  message?: string
  module?: string
  log_type?: string
  ip_address?: string
  stack_trace?: string
  request_id?: string
  createdAt?: string
  created_at?: string
}

export const fetchSystemLogsList = fetchSystemLogs

// ─── 健康检查 ─────────────────────────────────────────────────────────────────

export interface HealthCheck {
  status: 'ok' | 'degraded' | 'error'
  database?: boolean
  storage?: boolean
  functions?: boolean
  latency?: number
  timestamp?: string
  issues?: Array<{ level: 'info' | 'warning' | 'critical'; message: string }>
}

export async function fetchHealthCheck(): Promise<HealthCheck> {
  try {
    const { supabase } = getSupabase()
    const start = Date.now()
    const { error } = await supabase.from('app_users').select('id', { count: 'exact', head: true })
    const latency = Date.now() - start
    return { status: error ? 'degraded' : 'ok', database: !error, latency }
  } catch (error) {
    console.error('[monitor->latency] request failed:', error)
    return { status: 'error', database: false, latency: 0 }
  }
}

export async function fetchServerMetrics(): Promise<ServerMetrics> {
  const fallback: ServerMetrics = {
    cpu: { usage: 0, cores: 1 },
    memory: { total: 0, used: 0, free: 0, usage: 0 },
    disk: { total: 0, used: 0, free: 0, usage: 0 },
    uptime: 0,
    loadAverage: [0, 0, 0]
  }
  try {
    // 系统监控通过 Vite 代理同源访问：/api/monitor/metrics → /api/v1/monitor/metrics（DDD monitor_ddd_router）
    const controller = new AbortController()
    const timeoutId = setTimeout(() => controller.abort(), 12_000)

    let res: Response
    try {
      // authFetch 自动处理 Token 获取 + 401 刷新重试
      res = await authFetch(`/api/monitor/metrics`, {
        signal: controller.signal
      })
    } finally {
      clearTimeout(timeoutId)
    }

    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const json = await res.json()
    // 兼容后端返回格式 { code, data } 或直接返回数据
    const d = json.data ?? json
    return {
      cpu: d.cpu ?? fallback.cpu,
      memory: d.memory ?? fallback.memory,
      disk: d.disk ?? fallback.disk,
      uptime: d.uptime ?? 0,
      loadAverage: d.load_average ?? d.loadAverage ?? [0, 0, 0],
      // 以下字段供 server-monitor 页面使用，直接透传后端原始值
      disk_list: d.disk_list ?? [],
      network: d.network ?? null,
      process: d.process ?? null,
      system: d.system ?? null
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      console.warn('[fetchServerMetrics] 请求超时（>12s），返回降级数据')
    }
    return fallback
  }
}

// ─── 系统指标别名（必须在 fetchServerMetrics 定义之后）─────────────────────────
export interface SystemMetrics extends ServerMetrics {}
export const fetchSystemMetrics = fetchServerMetrics
