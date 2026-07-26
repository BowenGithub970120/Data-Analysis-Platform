/**
 * Prometheus 监控数据 API - 连接后端 /api/v1/monitor/* 端点
 * 用于「应用监控」Tab 的 6 张图表
 */

import { createApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

// API 客户端 - 连接后端监控模块
const api = createApi('/api/v1/monitor')

// ==================== 类型定义 ====================

export interface HttpLatencyPoint {
  endpoint: string
  method: string
  timestamp: number
  latency: number
  status_code: number
}

export interface SlowRequestPoint {
  endpoint: string
  method: string
  duration: number
  count: number
  severity: 'warn' | 'error' | 'critical'
}

export interface CacheHitRatePoint {
  timestamp: number
  memory: number
  redis: number
}

export interface DbQueryDurationPoint {
  bucket: string
  count: number
  avg_duration: number
}

export interface CircuitBreakerState {
  name: string
  state: 'closed' | 'open' | 'half-open'
  failure_count: number
  success_count: number
  last_failure_time: number | null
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
  http_latency: HttpLatencyPoint[]
  slow_requests: SlowRequestPoint[]
  cache_hit_rate: CacheHitRatePoint[]
  db_query_duration: DbQueryDurationPoint[]
  circuit_breaker: CircuitBreakerState[]
  system_resource: SystemResourceData
}

// ==================== API 函数 ====================

/**
 * 获取完整监控大盘数据
 * 一次调用返回 6 类指标数据
 */
export async function fetchDashboardMetrics(): Promise<DashboardMetricsResponse> {
  return api.get<DashboardMetricsResponse>('/metrics')
}

/**
 * 获取慢请求 Top N
 */
export async function fetchSlowRequests(limit: number = 10): Promise<SlowRequestPoint[]> {
  return api.get<SlowRequestPoint[]>('/slow-requests', { limit } as Record<string, unknown>)
}

/**
 * 获取熔断器状态列表
 */
export async function fetchCircuitBreakerStatus(): Promise<CircuitBreakerState[]> {
  return api.get<CircuitBreakerState[]>('/circuit-breaker')
}

/**
 * 获取系统资源数据
 */
export async function fetchSystemResources(): Promise<SystemResourceData> {
  return api.get<SystemResourceData>('/system-resources')
}

// ==================== 数据转换 ====================
// 后端字段名转前端期望的 camelCase

export function transformHttpLatency(data: HttpLatencyPoint[]): Array<{
  endpoint: string
  method: string
  timestamp: number
  latency: number
  statusCode: number
}> {
  return data.map((item) => ({
    endpoint: item.endpoint,
    method: item.method,
    timestamp: item.timestamp,
    latency: item.latency,
    statusCode: item.status_code
  }))
}

export function transformSlowRequests(data: SlowRequestPoint[]): Array<{
  endpoint: string
  method: string
  duration: number
  count: number
  severity: 'warn' | 'error' | 'critical'
}> {
  return data
}

export function transformCacheHitRate(data: CacheHitRatePoint[]): Array<{
  timestamp: number
  memory: number
  redis: number
}> {
  return data
}

export function transformDbQueryDuration(data: DbQueryDurationPoint[]): Array<{
  bucket: string
  count: number
  avgDuration: number
}> {
  return data.map((item) => ({
    bucket: item.bucket,
    count: item.count,
    avgDuration: item.avg_duration
  }))
}

export function transformCircuitBreaker(data: CircuitBreakerState[]): Array<{
  name: string
  state: 'closed' | 'open' | 'half-open'
  failureCount: number
  successCount: number
  lastFailureTime?: number
  totalRequests: number
}> {
  return data.map((item) => ({
    name: item.name,
    state: item.state,
    failureCount: item.failure_count,
    successCount: item.success_count,
    lastFailureTime: item.last_failure_time ?? undefined,
    totalRequests: item.total_requests
  }))
}

export function transformSystemResource(data: SystemResourceData): {
  cpu: number
  memory: number
  disk: number
  networkIn: number
  networkOut: number
} {
  return {
    cpu: data.cpu,
    memory: data.memory,
    disk: data.disk,
    networkIn: data.network_in,
    networkOut: data.network_out
  }
}
