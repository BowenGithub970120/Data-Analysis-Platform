/**
 * 认证相关 API
 * 基于 Supabase Auth 实现登录、注册、登出等功能
 *
 * 所有 supabase.auth.* 调用通过 authService 统一封装，本文件不再直接调用 supabase.auth。
 */
import type { Session } from '@supabase/supabase-js'
import { useSupabase } from '@/composables'
import type { Database } from '@/types/database.generated'
import type { User } from '@supabase/supabase-js'
import {
  signInWithPassword as authSignIn,
  signUp as authSignUp,
  getUser as authGetUser,
  signOut as authSignOut,
  refreshSession as authRefreshSession,
  resetPasswordForEmail as authResetPassword,
  updateUser as authUpdateUser
} from '@/services/auth/auth-service'

const { supabase } = useSupabase()

/**
 * 判断是否为网络不可用错误（ERR_CONNECTION_CLOSED / Failed to fetch / AbortError）
 * Supabase SDK 将网络错误包装为 AuthRetryableFetchError，message 包含 "Failed to fetch"
 */
export function isNetworkError(error: unknown): boolean {
  if (!error) return false
  const msg = error instanceof Error ? error.message : String(error)
  return (
    msg.includes('Failed to fetch') ||
    msg.includes('NetworkError') ||
    msg.includes('ERR_CONNECTION_CLOSED') ||
    msg.includes('ERR_NETWORK_CHANGED') ||
    msg.includes('signal is aborted') ||
    msg.includes('Supabase request timeout') ||
    (error instanceof Error && (error.name === 'AbortError' || error.name === 'TimeoutError'))
  )
}

/**
 * 获取用户友好的认证错误信息
 */
export function getAuthErrorMessage(error: unknown): string {
  if (isNetworkError(error)) {
    return '网络连接失败，请检查网络后重试'
  }
  if (error instanceof Error) {
    // Supabase 常见错误映射
    const msg = error.message
    if (msg.includes('Invalid login credentials')) return '邮箱或密码错误'
    if (msg.includes('Email not confirmed')) return '邮箱尚未验证，请查收验证邮件'
    if (msg.includes('Too many requests')) return '请求过于频繁，请稍后重试'
    if (msg.includes('User not found')) return '用户不存在'
    if (msg.includes('Password should be')) return '密码格式不符合要求'
    return msg
  }
  return '登录失败，请稍后重试'
}

export interface LoginParams {
  email: string
  password: string
}

/**
 * LoginResult 接口已与 login() 函数实际返回值对齐
 * login() 返回 Supabase signInWithPassword 的 data 结构：{ user, session }
 */
export interface LoginResult {
  user: User | null
  session: Session | null
}

/**
 * 用户登录
 * 网络错误时抛出含 isNetworkError=true 标记的 Error，便于调用方区分处理
 */
export async function login(params: LoginParams) {
  try {
    const { data, error } = await authSignIn({
      email: params.email,
      password: params.password
    })
    if (error) throw error
    return data
  } catch (err) {
    if (isNetworkError(err)) {
      const netErr = new Error('网络连接失败，请检查网络后重试')
      Object.assign(netErr, { isNetworkError: true })
      throw netErr
    }
    throw err
  }
}

/**
 * 用户注册
 */
export async function register(params: Api.Auth.RegisterParams) {
  const { data, error } = await authSignUp({
    email: params.email,
    password: params.password,
    options: {
      data: {
        user_name: params.userName ?? params.email.split('@')[0]
      }
    }
  })
  if (error) throw error
  return data
}

/**
 * 获取当前用户信息（同时从 app_users 获取扩展字段）
 */
export async function fetchGetUserInfo() {
  const {
    data: { user },
    error
  } = await authGetUser()
  if (error) throw error
  if (!user) return { data: null }

  // 查询 app_users 获取扩展字段（address/des/tags/user_phone 等）
  const { data: appUser } = await supabase
    .from('app_users')
    .select('*')
    .eq('auth_user_id', user.id)
    .single()

  // 通过 sys_role_user 多对多表查询角色（不再使用已废弃的 app_users.role_id）
  let roles: Array<{ id: string; role_name: string; role_code: string }> | null = null
  if (appUser?.id) {
    const { data: roleData } = await supabase
      .from('sys_role_user')
      .select('roles:role_id (id, role_name, role_code)')
      .eq('user_id', appUser.id)
    if (roleData && Array.isArray(roleData)) {
      roles = roleData
        .map((r: { roles: { id: string; role_name: string; role_code: string } | null }) => r.roles)
        .filter((r): r is { id: string; role_name: string; role_code: string } => r !== null)
    }
  }

  // 合并 auth user 与 app_users 数据，auth user 的 id 优先保留
  const { id: _appUsersId, ...appUserRest } = appUser ?? {}
  const merged = { ...user, ...appUserRest, roles, auth_user_id: user.id }
  return { data: merged }
}

/**
 * 退出登录
 */
export async function logout() {
  const { error } = await authSignOut()
  if (error) throw error
}

/**
 * 刷新 session
 * 网络不可用时静默返回 null，避免触发级联 401 错误
 */
export async function refreshSession() {
  try {
    const { data, error } = await authRefreshSession()
    if (error) {
      if (isNetworkError(error)) return null
      throw error
    }
    return data
  } catch (err) {
    if (isNetworkError(err)) return null
    throw err
  }
}

/**
 * 发送密码重置邮件
 */
export async function sendPasswordResetEmail(email: string) {
  const { error } = await authResetPassword(email, {
    redirectTo: `${window.location.origin}/auth/reset-password`
  })
  if (error) throw error
}

/**
 * 更新当前用户资料
 */
export async function updateCurrentUserProfile(profile: {
  userName?: string
  nickName?: string
  userPhone?: string
  userGender?: string
  avatar?: string
  oldAvatar?: string
  tags?: string[]
  address?: string
  des?: string
}): Promise<{ error: Error | null }> {
  const {
    data: { user },
    error: userError
  } = await authGetUser()
  if (userError || !user) return { error: new Error('用户未登录') }
  // Supabase update() 要求与表结构完全匹配的类型，动态字段构造必须使用 any

  const updatePayload: Database['public']['Tables']['app_users']['Update'] = {
    updated_at: new Date().toISOString()
  }
  if (profile.userName !== undefined) updatePayload.user_name = profile.userName
  if (profile.nickName !== undefined) updatePayload.nick_name = profile.nickName
  if (profile.userPhone !== undefined) updatePayload.user_phone = profile.userPhone
  if (profile.userGender !== undefined) updatePayload.user_gender = profile.userGender
  if (profile.avatar !== undefined) updatePayload.avatar = profile.avatar
  if (profile.tags !== undefined) updatePayload.tags = profile.tags
  if (profile.address !== undefined) updatePayload.address = profile.address
  if (profile.des !== undefined) updatePayload.des = profile.des
  const { error } = await supabase
    .from('app_users')
    .update(updatePayload)
    .eq('auth_user_id', user.id)
  if (error) {
    console.error('[updateCurrentUserProfile] 保存失败:', error)
  }
  return { error: error ?? null }
}

/**
 * 更新密码
 */
export async function updatePassword(newPassword: string) {
  const { data, error } = await authUpdateUser({ password: newPassword })
  if (error) throw error
  return data
}

/**
 * 强制刷新后端按钮权限缓存
 *
 * 业务场景：管理员在角色管理 UI 修改按钮权限后，前端调此 API 强制
 * backend/core/permissions.py 的内存缓存失效，下次业务接口走最新真值。
 *
 * 配套后端：POST /api/v1/iam/auth/refresh-perms（@require_perm('iam:auth:refreshPerms')）
 * 配套 trigger：deliverables/perm_migration.sql 4.2/4.3
 *   维护 sys_user_button_permissions 用户级权限快照
 */
export async function refreshUserButtonPermissions(): Promise<{
  data: unknown
  error: Error | null
}> {
  try {
    const {
      data: { session }
    } = await supabase.auth.getSession()
    if (!session?.access_token) {
      return { data: null, error: new Error('未登录，无需刷新权限') }
    }
    const baseUrl = (import.meta.env?.VITE_API_BASE_URL as string) || ''
    const res = await fetch(`${baseUrl}/api/v1/iam/auth/refresh-perms`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${session.access_token}`
      }
    })
    if (!res.ok) {
      const text = await res.text()
      return { data: null, error: new Error(`refresh-perms ${res.status}: ${text}`) }
    }
    const payload = await res.json()
    return { data: payload, error: null }
  } catch (err) {
    return { data: null, error: err instanceof Error ? err : new Error(String(err)) }
  }
}
