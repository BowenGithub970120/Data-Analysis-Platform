import { authFetch } from '@/utils/http/auth-fetch'
import { fetchJSON, BASE } from './crawler-core'
import type { ApiResponse } from '@/types/api'

export interface MooketAuthStatus {
  has_auth: boolean
  captured_at: string | null
  has_local_storage: boolean
  has_cookies: boolean
}

export async function getMooketAuthStatus(): Promise<MooketAuthStatus> {
  const res = await fetchJSON<MooketAuthStatus>('/mooket/auth-status')
  return res
}

export async function deleteMooketAuth(): Promise<{ success: boolean; message: string }> {
  return fetchJSON<{ success: boolean; message: string }>('/mooket/auth', { method: 'DELETE' })
}

export interface MooketQrcodeStatus {
  running: boolean
  status: string | null
  message: string
  uuid?: string
  updated_at?: string
  qrcode_image?: string
}

export interface MooketQrcodeImage {
  success: boolean
  qrcode_image: string
  uuid: string
  message: string
}

export async function getMooketQrcodeImage(): Promise<MooketQrcodeImage> {
  return fetchJSON<MooketQrcodeImage>('/mooket/qrcode-image')
}

export async function getMooketQrcodeStatus(): Promise<MooketQrcodeStatus> {
  return fetchJSON<MooketQrcodeStatus>('/mooket/qrcode-status')
}

export interface MooketSmsResponse extends ApiResponse<{
  success: boolean
  session_id: string
  expires_at?: number | null
  ttl_seconds?: number
}> {}

export async function requestMooketSms(phone: string): Promise<MooketSmsResponse> {
  return fetchJSON<MooketSmsResponse>('/mooket/request-sms', {
    method: 'POST',
    body: JSON.stringify({ phone })
  })
}

export async function startMooketManualLogin(
  phone?: string,
  login_mode: 'sms' | 'qrcode' = 'sms'
): Promise<{ success: boolean; message: string }> {
  return fetchJSON<{ success: boolean; message: string }>('/mooket/manual-login', {
    method: 'POST',
    body: JSON.stringify({ phone: phone || '', login_mode })
  })
}

/**
 * 牧集登录验证接口 — 仅验证登录并保存认证数据，不触发爬取。
 * 成功：返回 { success: true }
 * 失败（验证码错误/失效）：抛出 401 错误，前端需提示重新登录
 */
export async function verifyMooketLogin(
  session_id: string,
  sms_code: string
): Promise<{ success: boolean; message: string }> {
  return fetchJSON<{ success: boolean; message: string }>('/mooket/login-verify', {
    method: 'POST',
    body: JSON.stringify({ session_id, sms_code })
  })
}

export async function confirmMooketQrcodeLogin(): Promise<{
  success: boolean
  message: string
  captured_at?: string
}> {
  return fetchJSON<{ success: boolean; message: string; captured_at?: string }>(
    '/mooket/login-confirm',
    {
      method: 'POST',
      body: JSON.stringify({})
    }
  )
}

// 用系统浏览器打开扫码页面
export async function openMooketQrcodeBrowser(): Promise<{
  success: boolean
  uuid: string
  url: string
  message: string
}> {
  return fetchJSON<{ success: boolean; uuid: string; url: string; message: string }>(
    '/mooket/open-browser',
    {
      method: 'POST',
      body: JSON.stringify({})
    }
  )
}

// 启动扫码登录（DOM 监听版：前端展示二维码，浏览器监听 DOM 变化检测登录）
export async function startMooketQrcodeLogin(): Promise<{ success: boolean; message: string }> {
  return fetchJSON<{ success: boolean; message: string }>('/mooket/qrcode-login', {
    method: 'POST',
    body: JSON.stringify({})
  })
}

// 扫码确认后，触发后端捕获认证数据
export async function captureMooketAuthAfterScan(): Promise<{ success: boolean; message: string }> {
  return fetchJSON<{ success: boolean; message: string }>('/mooket/capture-after-scan', {
    method: 'POST',
    body: JSON.stringify({})
  })
}
