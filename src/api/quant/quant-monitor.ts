import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const { get } = createApi(API_PREFIX.MONITOR)

export interface QuantMonitorGatewayItem {
  gateway_key: string
  exchange: string
  state: string
  is_healthy: boolean
  heartbeat_age_sec: number | null
  tick_count: number
  order_count: number
}

export interface QuantMonitorSummary {
  system: {
    health: Record<string, unknown>
    metrics: Record<string, unknown>
  }
  gateway: {
    total: number
    healthy: number
    items: QuantMonitorGatewayItem[]
  }
  alerts: {
    rule_total: number
    enabled_rule_total: number
    today_alert_total: number
  }
  monitor: {
    scope: 'system_only' | 'quant_runtime'
    trading_enabled: boolean
    message: string
  }
}

// ── 熔断器相关类型 (P4 新增) ──

export type CircuitBreakerState = 'CLOSED' | 'OPEN' | 'HALF_OPEN'

export interface CircuitBreakerInfo {
  name: string
  state: CircuitBreakerState
  failure_count: number
  success_count: number
  last_failure_time: string | null
  last_success_time: string | null
  trip_count: number
  reject_count: number
  is_open: boolean
}

export interface CircuitBreakerListResponse {
  breakers: CircuitBreakerInfo[]
  total: number
  open_count: number
}

export interface MonitorHistoryItem {
  timestamp: string
  value: number
}

export interface MonitorHistoryResponse {
  data: MonitorHistoryItem[]
  metric: string
  hours: number
  total: number
}

export const quantMonitorApi = {
  summary() {
    return get<QuantMonitorSummary>('/quant-summary')
  },
  history(metric: string, hours = 6) {
    return get<MonitorHistoryResponse>(`/history?metric=${metric}&hours=${hours}`)
  },
  /** 获取熔断器状态列表 (P4 新增) */
  circuitBreakers() {
    return get<CircuitBreakerListResponse>('/circuit-breaker')
  }
}

export default quantMonitorApi
