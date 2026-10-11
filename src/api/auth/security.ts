/**
 * 安全相关 API
 * IP 白名单校验、密码策略等
 */
import { useSupabase } from '@/composables'
import type { Database, Json } from '@/types/database.generated'
import { appConfig } from '@/config/app.config'

const { supabase, responseHandle } = useSupabase()

// 日志服务已合并到 Python 统一后端（端口 8002）
import { logsGet, logsRequest } from '@/utils/http/logs-client'
import { getAccessToken } from '@/services/auth/auth-service'

// ─── 类型定义 ─────────────────────────────────────────────────────────────────
// NOTE: 字段同时保留 snake_case（后端 DB 列名）和 camelCase（前端惯例）两套命名，
// 以兼容新旧调用方。新代码优先使用 snake_case（与后端 PostgreSQL 列名一致）。

export interface IPWhitelistItem {
  id?: string
  ip_address: string
  /** @deprecated 使用 ip_address */
  ipAddress?: string
  description?: string
  enabled?: boolean
  /** @deprecated 使用 created_at */
  createTime?: string
  created_at?: string
}

export interface LoginLogItem {
  id?: string
  /** @deprecated 使用 user_email */
  userEmail?: string
  user_email?: string
  /** @deprecated 使用 ip_address */
  ipAddress?: string
  ip_address?: string
  /** @deprecated 使用 user_agent */
  userAgent?: string
  user_agent?: string
  /** @deprecated 使用 login_status */
  loginStatus?: string
  login_status?: string
  /** @deprecated 使用 fail_reason */
  failReason?: string
  fail_reason?: string
  /** @deprecated 使用 login_time */
  loginTime?: string
  login_time?: string
}

export async function fetchLoginLogsList(params?: {
  userEmail?: string
  user_email?: string
  loginStatus?: string
  login_status?: string
  ip_address?: string
  startTime?: string
  endTime?: string
  current?: number
  size?: number
}): Promise<{ records: LoginLogItem[]; total: number; current: number; size: number }> {
  const current = params?.current ?? 1
  const size = params?.size ?? 20
  try {
    return await logsGet('/login-logs', {
      current,
      size,
      user_email: params?.user_email || params?.userEmail,
      ip_address: params?.ip_address,
      login_status: params?.login_status || params?.loginStatus,
      startTime: params?.startTime,
      endTime: params?.endTime
    })
  } catch {
    return { records: [], total: 0, current, size }
  }
}

export async function clearLoginLogs(): Promise<void> {
  await logsRequest('DELETE', '/login-logs')
}

export async function addIPWhitelist(data: Omit<IPWhitelistItem, 'id'>): Promise<IPWhitelistItem> {
  const ipAddr = data.ip_address || data.ipAddress || ''
  const { data: result, error } = await supabase
    .from('ip_whitelist')
    .insert({ ip_address: ipAddr, description: data.description, enabled: data.enabled ?? true })
    .select()
    .single()
  if (error) throw error
  return result as IPWhitelistItem
}

export async function updateIPWhitelist(
  id: string,
  data: Partial<IPWhitelistItem>
): Promise<IPWhitelistItem> {
  const ipAddr = data.ip_address || data.ipAddress
  // Supabase update() 要求与表结构完全匹配的类型，动态字段构造必须使用 any

  const updatePayload: Database['public']['Tables']['ip_whitelist']['Update'] = {}
  if (ipAddr !== undefined) updatePayload.ip_address = ipAddr
  if (data.description !== undefined) updatePayload.description = data.description
  if (data.enabled !== undefined) updatePayload.enabled = data.enabled
  const { data: result, error } = await supabase
    .from('ip_whitelist')
    .update(updatePayload)
    .eq('id', id)
    .select()
    .single()
  if (error) throw error
  return result as IPWhitelistItem
}

/**
 * 校验当前 IP 是否在白名单中
 */
export async function checkIpAccess(ip?: string): Promise<{ allowed: boolean; ip: string }> {
  // 开发环境跳过 IP 白名单校验
  if (appConfig.isDev) {
    return { allowed: true, ip: ip ?? '' }
  }

  try {
    const token = (await getAccessToken()) ?? ''
    const res = await supabase.functions.invoke('check-ip-access', {
      body: ip ? { ip } : {},
      headers: { Authorization: `Bearer ${token}` }
    })
    if (res.error) throw res.error
    return res.data as { allowed: boolean; ip: string }
  } catch (err) {
    // 生产环境 fail-closed：校验失败时默认拒绝，防止 DoS 绕过白名单
    console.error('[checkIpAccess] IP 白名单校验失败，默认拒绝:', err)
    return { allowed: false, ip: ip ?? '' }
  }
}

/**
 * 获取密码策略配置
 */
export interface PasswordPolicy {
  minLength: number
  requireUppercase: boolean
  requireLowercase: boolean
  requireNumber: boolean
  requireSpecialChar: boolean
  maxLoginAttempts: number
  lockoutDuration: number
}

export async function fetchPasswordPolicy(): Promise<PasswordPolicy> {
  const { data, error } = await supabase
    .from('system_configs')
    .select('config_value')
    .eq('config_key', 'password_policy')
    .maybeSingle()

  if (error || !data) {
    return {
      minLength: 6,
      requireUppercase: false,
      requireLowercase: false,
      requireNumber: false,
      requireSpecialChar: false,
      maxLoginAttempts: 5,
      lockoutDuration: 30
    }
  }
  return data.config_value as unknown as PasswordPolicy
}

/**
 * 更新密码策略
 */
export async function updatePasswordPolicy(policy: PasswordPolicy) {
  return responseHandle(
    () =>
      supabase
        .from('system_configs')
        .upsert({
          config_key: 'password_policy',
          config_value: policy as unknown as Json
        })
        .select()
        .single() as unknown as Promise<{
        data: { config_key: string; config_value: PasswordPolicy } | null
        error: null
      }>
  )
}

// IP 白名单配置接口
export interface IpWhitelistConfig {
  enabled: boolean
}

// 获取 IP 白名单配置
export async function fetchIpWhitelistConfig(): Promise<IpWhitelistConfig> {
  const { data, error } = await supabase
    .from('system_configs')
    .select('config_value')
    .eq('config_key', 'ip_whitelist_config')
    .maybeSingle()

  if (error || !data) {
    return { enabled: false }
  }
  return data.config_value as unknown as IpWhitelistConfig
}

// 更新 IP 白名单配置
export async function updateIpWhitelistConfig(config: IpWhitelistConfig) {
  return responseHandle(
    () =>
      supabase
        .from('system_configs')
        .upsert({
          config_key: 'ip_whitelist_config',
          config_value: { enabled: config.enabled }
        })
        .select()
        .single() as unknown as Promise<{
        data: { config_key: string; config_value: IpWhitelistConfig } | null
        error: null
      }>
  )
}
