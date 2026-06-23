/**
 * AuthService — Supabase Auth 统一封装
 * ======================================
 *
 * 所有 supabase.auth 调用应通过本模块，禁止在组件/路由守卫/Service 中直接调用 supabase.auth.*。
 * 迁移进度：auth.ts 中已有封装的函数直接 re-export，新增 getToken() 统一入口。
 */

import { supabase } from '@/plugins/supabase'

// ── Session / Token ─────────────────────────────────────────────────

/**
 * 获取当前 Session（最常用操作，替代散落各处的 supabase.auth.getSession()）
 */
export async function getSession() {
  return supabase.auth.getSession()
}

/**
 * 获取当前 Access Token（便捷方法，替代 7+ 处重复的 getSession → accessToken 模式）
 * @returns token 字符串，未登录返回 null
 */
export async function getAccessToken(): Promise<string | null> {
  const { data } = await supabase.auth.getSession()
  return data.session?.access_token ?? null
}

/**
 * 获取当前用户（替代散落的 supabase.auth.getUser()）
 */
export async function getUser() {
  return supabase.auth.getUser()
}

// ── 认证操作 ────────────────────────────────────────────────────────

/**
 * 邮箱密码登录
 */
export async function signInWithPassword(params: { email: string; password: string }) {
  return supabase.auth.signInWithPassword(params)
}

/**
 * 注册
 * options 支持 Supabase Auth 标准字段（data / emailRedirectTo）
 */
export async function signUp(params: {
  email: string
  password: string
  options?: { data?: Record<string, unknown>; emailRedirectTo?: string | undefined }
}) {
  return supabase.auth.signUp(params)
}

/**
 * 登出
 */
export async function signOut() {
  return supabase.auth.signOut()
}

/**
 * 刷新 Session
 */
export async function refreshSession() {
  return supabase.auth.refreshSession()
}

/**
 * 更新用户（密码/元数据）
 */
export async function updateUser(attrs: Record<string, unknown>) {
  return supabase.auth.updateUser(attrs)
}

/**
 * 发送密码重置邮件
 */
export async function resetPasswordForEmail(email: string, options?: { redirectTo?: string }) {
  return supabase.auth.resetPasswordForEmail(email, options)
}
