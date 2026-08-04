/**
 * 监控模块 API
 * 包含在线用户、操作日志、登录日志、系统日志、IP白名单、服务器监控
 *
 * 日志类数据（操作日志、系统日志、登录日志、在线用户）统一存储在本地 SQLite
 * 通过 Python 统一后端（端口 8002）读写，不依赖 Supabase。
 */

// 日志服务已合并到 Python 统一后端（端口 8002）
import { logsGet, logsRequest } from '@/utils/http/logs-client'
import { authFetch } from '@/utils/http/auth-fetch'

// ─── 在线用户 ────────────────────────────────────────────────────────────────

export interface OnlineUser {
  id?: string
  userId?: string
  user_id?: string
  user_email?: string
  userName?: string
  user_name?: string
  nickName?: string
  ip?: string
  ip_address?: string
  loginTime?: string
  login_time?: string
  lastActiveTime?: string
  last_active_time?: string
  browser?: string
  user_agent?: string
  os?: string
  sessionId?: string
  session_id?: string
  status?: string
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
  } catch {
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
  } catch {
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
  } catch {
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
  } catch {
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
      // /api/v1/system/metrics 返回 {data: {cpu, memory, disk, disk_list, ...}} 格式
      res = await authFetch(`/api/v1/system/metrics`, {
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
