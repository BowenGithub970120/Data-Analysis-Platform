/**
 * 风控管理 API
 *
 * Phase 2 (2026-07) — 交易风控规则 CRUD 与状态查询
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

// ── 枚举 ──────────────────────────────────────────────────────────────────────

export type RiskRuleType =
  | 'max_drawdown'
  | 'single_position_limit'
  | 'daily_trade_limit'
  | 'volatility_circuit_breaker'

export type RiskRuleStatus = 'active' | 'paused' | 'triggered' | 'disabled'

export type RiskRuleSeverity = 'warn' | 'block' | 'liquidate'

// ── 类型定义 ──────────────────────────────────────────────────────────────────

export interface RiskRule {
  id: string
  name: string
  rule_type: RiskRuleType
  description: string
  threshold_value: number
  severity: RiskRuleSeverity
  status: RiskRuleStatus
  scope: string
  cooldown_seconds: number
  metadata: Record<string, unknown>
  trigger_count: number
  last_triggered_at: string | null
  created_at: string
  updated_at: string
}

export interface RiskOverview {
  total_rules: number
  active_rules: number
  triggered_rules: number
  rules: RiskRule[]
}

export interface RiskRuleCreate {
  name: string
  rule_type: RiskRuleType
  description?: string
  threshold_value: number
  severity?: RiskRuleSeverity
  scope?: string
  cooldown_seconds?: number
  metadata?: Record<string, unknown>
}

export interface RiskRuleUpdate {
  name?: string
  description?: string
  threshold_value?: number
  severity?: RiskRuleSeverity
  status?: RiskRuleStatus
  scope?: string
  cooldown_seconds?: number
  metadata?: Record<string, unknown>
}

// ── 标签映射（前端展示用）────────────────────────────────────────────────────

export const RISK_RULE_TYPE_LABELS: Record<RiskRuleType, string> = {
  max_drawdown: '最大回撤限制',
  single_position_limit: '单标的持仓上限',
  daily_trade_limit: '每日交易次数限制',
  volatility_circuit_breaker: '异常波动熔断',
}

export const RISK_RULE_TYPE_ICONS: Record<RiskRuleType, string> = {
  max_drawdown: 'ri-arrow-down-line',
  single_position_limit: 'ri-stack-line',
  daily_trade_limit: 'ri-calendar-check-line',
  volatility_circuit_breaker: 'ri-flashlight-line',
}

export const RISK_SEVERITY_LABELS: Record<RiskRuleSeverity, string> = {
  warn: '仅告警',
  block: '阻止交易',
  liquidate: '强制平仓',
}

export const RISK_SEVERITY_COLORS: Record<RiskRuleSeverity, string> = {
  warn: 'warning',
  block: 'danger',
  liquidate: 'danger',
}

export const RISK_STATUS_LABELS: Record<RiskRuleStatus, string> = {
  active: '运行中',
  paused: '已暂停',
  triggered: '已触发',
  disabled: '已禁用',
}

// ── API ───────────────────────────────────────────────────────────────────────

const RISK_PREFIX = '/api/v1/risk'

const { get, post, put, del } = createApi(RISK_PREFIX)

export const riskManagerApi = {
  /** 获取风控总览 */
  getOverview() {
    return get<RiskOverview>('/overview')
  },

  /** 列出所有风控规则 */
  getRules() {
    return get<RiskRule[]>('/rules')
  },

  /** 获取单条风控规则 */
  getRule(ruleId: string) {
    return get<RiskRule>(`/rules/${encodeURIComponent(ruleId)}`)
  },

  /** 创建风控规则 */
  createRule(data: RiskRuleCreate) {
    return post<RiskRule>('/rules', data)
  },

  /** 更新风控规则 */
  updateRule(ruleId: string, data: RiskRuleUpdate) {
    return put<RiskRule>(`/rules/${encodeURIComponent(ruleId)}`, data)
  },

  /** 删除风控规则 */
  deleteRule(ruleId: string) {
    return del(`/rules/${encodeURIComponent(ruleId)}`)
  },

  /** 重置已触发的风控规则 */
  resetRule(ruleId: string) {
    return post<{ message: string; rule: RiskRule }>(`/rules/${encodeURIComponent(ruleId)}/reset`)
  },
}
