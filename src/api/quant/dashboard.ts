/**
 * 仪表盘 API 客户端
 * 对接后端 /api/v1/quant/dashboard/*
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { req } = createApi(API_PREFIX.DASHBOARD)

/** 与 useDashboard types/index.ts 一致 */
export interface DashboardOverview {
  strategies: {
    total: number
    active: number
    paused: number
    draft: number
    items: Array<{
      id: string
      name: string
      status: string
      asset_type: string
      total_return?: number
      sharpe_ratio?: number
      max_drawdown?: number
    }>
  }
  paper_trading: {
    account_count: number
    total_pnl: number
    total_pnl_percent: number
    active_accounts: number
  }
  backtest: {
    total_runs: number
    recent_runs: number
    avg_sharpe: number
    avg_win_rate: number
    best_strategy: string
  }
  alerts: {
    total_rules: number
    enabled_rules: number
    today_alerts: number
    active_breakers: number
  }
  recent_alerts: Array<{
    id: string
    rule_name: string
    message: string
    triggered_at: string
    channel: string
  }>
  system_health: {
    cpu_percent: number
    memory_percent: number
    disk_percent: number
    backend_uptime_seconds: number
  }
}

export const dashboardApi = {
  /** 获取仪表盘概览 */
  overview: () => req<DashboardOverview>('/overview', { method: 'GET' }),
}
