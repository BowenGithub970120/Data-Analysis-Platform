/**
 * 量化监控告警 API 客户端
 * ======================
 * 对应后端 /api/alerts/* 路由
 *
 * 重构说明：原实现自行拼接 Authorization header，现已统一使用 authFetch + createApi。
 */

import { createApi } from '@/utils/http/api-base'

const { req } = createApi('/api/v1/alerts')

// ── 类型定义 ────────────────────────────────────────────────────

export interface AlertChannelConfig {
  email?: string
  wechat?: string
  sms?: string
}

export interface AlertRule {
  id: string
  name: string
  metric: string
  operator: '<' | '<=' | '>' | '>=' | '==' | '!='
  threshold: number
  frequency: 'realtime' | 'daily' | 'weekly'
  channels: ('email' | 'wechat' | 'sms')[]
  channel_config?: AlertChannelConfig
  enabled: boolean
  description?: string
  created_at: string
  updated_at: string
  trigger_count: number
  last_triggered: string | null
}

export interface AlertRuleCreate extends Omit<
  AlertRule,
  'id' | 'created_at' | 'updated_at' | 'trigger_count' | 'last_triggered'
> {}

export interface AlertHistory {
  id: string
  rule_id: string
  rule_name: string
  metric: string
  current_value: number
  threshold: number
  operator: string
  triggered_at: string
  channels: string[]
  message: string
}

export interface SupportedMetric {
  key: string
  label: string
  unit: string
}

export interface ChannelSettings {
  id: number
  smtp_host: string
  smtp_port: number
  smtp_user: string
  smtp_pass_set: boolean
  smtp_from: string
  wechat_webhook: string
  sms_api_url: string
  updated_at: string
}

// ── API 方法 ────────────────────────────────────────────────────

export const alertsApi = {
  /** 获取所有告警规则 */
  listRules: () => req<AlertRule[]>('/rules'),

  /** 创建告警规则 */
  createRule: (body: AlertRuleCreate) =>
    req<AlertRule>('/rules', {
      method: 'POST',
      body
    }),

  /** 更新告警规则 */
  updateRule: (id: string, body: Partial<AlertRuleCreate>) =>
    req<AlertRule>(`/rules/${id}`, {
      method: 'PUT',
      body
    }),

  /** 删除告警规则 */
  deleteRule: (id: string) => req<{ deleted_id: string }>(`/rules/${id}`, { method: 'DELETE' }),

  /** 启用/禁用规则 */
  toggleRule: (id: string) =>
    req<{ ok: boolean; id: string; enabled: boolean }>(`/rules/${id}/toggle`, { method: 'PATCH' }),

  /** 测试告警规则 */
  testRule: (id: string, currentValue: number) =>
    req<{ ok: boolean; triggered: boolean; current_value: number; message: string | null }>(
      `/rules/${id}/test`,
      { method: 'POST', body: { current_value: currentValue } }
    ),

  /** 获取告警历史 */
  getHistory: (limit = 100, offset = 0) =>
    req<AlertHistory[]>(`/history?limit=${limit}&offset=${offset}`),

  /** 清空告警历史 */
  clearHistory: () => req<{ ok: boolean; message: string }>('/history', { method: 'DELETE' }),

  /** 获取所有支持的指标 */
  getSupportedMetrics: () => req<SupportedMetric[]>('/metrics/supported'),

  /** 获取通知渠道全局配置 */
  getChannelSettings: () => req<ChannelSettings>('/channel-settings'),

  /** 更新通知渠道全局配置 */
  updateChannelSettings: (
    body: Partial<
      Omit<ChannelSettings, 'id' | 'smtp_pass_set' | 'updated_at'> & { smtp_pass?: string }
    >
  ) =>
    req<ChannelSettings>('/channel-settings', {
      method: 'PUT',
      body
    }),

  /** 测试通知渠道连通性 */
  testChannel: (channel: 'email' | 'wechat' | 'sms') =>
    req<{ ok: boolean; channel: string; results: unknown[] }>('/channel-settings/test', {
      method: 'POST',
      body: { channel }
    })
}
