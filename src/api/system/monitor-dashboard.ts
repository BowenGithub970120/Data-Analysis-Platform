/**
 * 监控大盘 API
 * 对接后端 /api/v1/monitor/* 路由
 */
import { createApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

const { req, get } = createApi('/api/v1/monitor')

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export interface HttpLatencyData {
  endpoint: string
  method: string
  timestamp: number
  latency: number
  status_code: number
}

export interface SlowRequestData {
  endpoint: string
  method: string
  duration: number
  count: number
  severity: 'warn' | 'error' | 'critical'
}

export interface CacheHitRateData {
  timestamp: number
  memory: number
  redis: number
}

export interface DbQueryDurationData {
  bucket: string
  count: number
  avg_duration: number
}

export interface CircuitBreakerState {
  name: string
  state: 'closed' | 'open' | 'half-open'
  failure_count: number
  success_count: number
  last_failure_time?: number
  total_requests: number
}

export interface SystemResourceData {
  cpu: number
  memory: number
  disk: number
  network_in: number
  network_out: number
}

export interface DashboardMetricsResponse {
  http_latency: HttpLatencyData[]
  slow_requests: SlowRequestData[]
  cache_hit_rate: CacheHitRateData[]
  db_query_duration: DbQueryDurationData[]
  circuit_breaker: CircuitBreakerState[]
  system_resource: SystemResourceData
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

export const monitorDashboardApi = {
  /** 获取监控大盘所有指标 */
  getMetrics() {
    return get<DashboardMetricsResponse>('/metrics')
  },

  /** 获取慢请求 Top N */
  getSlowRequests(limit?: number) {
    return get<SlowRequestData[]>('/slow-requests', limit ? { limit } : undefined)
  },

  /** 获取熔断器状态 */
  getCircuitBreaker() {
    return get<CircuitBreakerState[]>('/circuit-breaker')
  },

  /** 获取系统资源 */
  getSystemResources() {
    return get<SystemResourceData>('/system-resources')
  }
}

// Named exports
export const { getMetrics, getSlowRequests, getCircuitBreaker, getSystemResources } =
  monitorDashboardApi

export default monitorDashboardApi
