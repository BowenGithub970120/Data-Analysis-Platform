/**
 * 量化总览 Dashboard 类型定义
 */
export interface DashboardOverview {
  /** 策略统计 */
  strategies: {
    total: number
    active: number
    paused: number
    draft: number
    /** 策略列表摘要 */
    items: StrategySummary[]
  }
  /** 模拟交易统计 */
  paper_trading: {
    account_count: number
    total_pnl: number
    total_pnl_percent: number
    active_accounts: number
  }
  /** 回测统计 */
  backtest: {
    total_runs: number
    recent_runs: number
    avg_sharpe: number
    avg_win_rate: number
    best_strategy: string
  }
  /** 通知告警统计 */
  alerts: {
    total_rules: number
    enabled_rules: number
    today_alerts: number
    active_breakers: number
  }
  /** 最近告警列表 */
  recent_alerts: RecentAlert[]
  /** 系统健康状态 */
  system_health: {
    cpu_percent: number
    memory_percent: number
    disk_percent: number
    backend_uptime_seconds: number
  }
}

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
