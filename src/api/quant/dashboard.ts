/**
 * 仪表盘 API 客户端
 * 对接后端 /api/v1/quant/dashboard/*
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { req } = createApi(API_PREFIX.DASHBOARD)

/** 与 useDashboard types/index.ts 一致 */
/**
 * 仪表盘 API 客户端类型（与 views/quant-analysis/dashboard/types 一致）
 *
 * ⚠️ Q-P0.8：测量值允许为 null（分区不可用时后端返回 null 而非 0）
 *
 * ⚠️ Q-P0.8：测量值允许为 null —— 后端某个分区查询失败时会返回
 * available=false + error，并把测量值置为 null（**不是 0**）。
 * 0 意味着"测得 0"，null 意味着"没有测量值"，两者不可混用。
 */
export interface StrategySummary {
  id: string
  name: string
  status: string
  asset_type: string
  total_return?: number
  sharpe_ratio?: number
  max_drawdown?: number
}

export interface RecentAlert {
  id: string
  rule_name: string
  message: string
  triggered_at: string
  channel: string
}

export interface DashboardOverview {
  /** 策略统计 */
  strategies: {
    total: number | null
    active: number | null
    paused: number | null
    draft: number | null
    /** 策略列表摘要 */
    items: StrategySummary[]
    /** 该分区是否有有效测量值 */
    available: boolean
    /** 失败原因（available=false 时给出） */
    error: string | null
  }
  /** 模拟交易统计 */
  paper_trading: {
    account_count: number | null
    total_pnl: number | null
    total_pnl_percent: number | null
    active_accounts: number | null
    available: boolean
    error: string | null
  }
  /** 回测统计 */
  backtest: {
    total_runs: number | null
    recent_runs: number | null
    avg_sharpe: number | null
    avg_win_rate: number | null
    best_strategy: string
    available: boolean
    error: string | null
  }
  /** 通知告警统计 */
  alerts: {
    total_rules: number | null
    enabled_rules: number | null
    today_alerts: number | null
    active_breakers: number | null
    available: boolean
    error: string | null
  }
  /** 最近告警列表 */
  recent_alerts: RecentAlert[]
  /** 系统健康状态 */
  system_health: {
    cpu_percent: number | null
    memory_percent: number | null
    disk_percent: number | null
    backend_uptime_seconds: number | null
    available: boolean
    error: string | null
  }
}

export const dashboardApi = {
  /** 获取仪表盘概览 */
  overview: () => req<DashboardOverview>('/overview', { method: 'GET' })
}
