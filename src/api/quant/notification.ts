/**
 * 通知管理 API（前端客户端）
 * 对接后端 /api/v1/notification/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { post, get, req } = createApi(API_PREFIX.NOTIFICATION)

// ── 类型定义 ──

export interface NotificationConfig {
  id: string
  name: string
  channel: 'webhook' | 'email' | 'telegram' | 'wechat'
  enabled: boolean
  config: Record<string, unknown>
  created_at?: string
  updated_at?: string
  [key: string]: unknown
}

export interface NotificationConfigPayload {
  name: string
  channel: 'webhook' | 'email' | 'telegram' | 'wechat'
  enabled?: boolean
  config: Record<string, unknown>
  [key: string]: unknown
}

export interface BindNotificationPayload {
  strategy_id: string
  config_id: string
}

export interface NotificationSignal {
  id: string
  strategy_id: string
  signal_type: string
  direction: 'buy' | 'sell' | 'hold'
  symbol: string
  price?: number
  triggered_at: string
  [key: string]: unknown
}

export interface TestNotificationResult {
  success: boolean
  message: string
  latency_ms?: number
  [key: string]: unknown
}

// ── API 端点 ──

export const createConfig = (data: NotificationConfigPayload) =>
  post<NotificationConfig>('/configs', data)
export const listConfigs = () => get<NotificationConfig[]>('/configs')
export const getConfig = (id: string) => get<NotificationConfig>(`/configs/${id}`)
export const updateConfig = (id: string, data: Partial<NotificationConfigPayload>) =>
  req<NotificationConfig>(`/configs/${id}`, { method: 'PUT', body: data })
export const deleteConfig = (id: string) =>
  req<{ deleted: boolean }>(`/configs/${id}`, { method: 'DELETE' })
export const bindNotification = (data: BindNotificationPayload) =>
  post<{ bound: boolean }>('/bind', data)
export const unbindNotification = (data: BindNotificationPayload) =>
  post<{ unbound: boolean }>('/unbind', data)
export const listSignals = (params?: Record<string, unknown>) =>
  get<NotificationSignal[]>('/signals', params)
export const testNotification = (id: string) => post<TestNotificationResult>(`/test/${id}`)
export const testNotificationDirect = (data: NotificationConfigPayload) =>
  post<TestNotificationResult>('/test', data)
