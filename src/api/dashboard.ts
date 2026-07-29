/**
 * Dashboard 仪表盘 API 聚合层
 * ============================
 * 集中管理仪表盘首页所需的所有数据接口，
 * 提供统一的数据格式和错误降级处理。
 *
 * 数据来源：
 *  - 系统监控: src/api/system/monitor.ts (fetchServerMetrics, fetchOnlineUsers)
 *  - Prometheus 监控: src/api/monitor/prometheus.ts (fetchDashboardMetrics)
 *  - 后端 DDD 路由: /api/v1/monitor/*, /api/v1/scheduler/*, /api/v1/strategies/*
 *
 * 所有查询函数均内置降级策略：API 不可用时返回合理的默认值，
 * 确保仪表盘不会因为部分后端服务不可用而整体白屏。
 */
import { fetchServerMetrics, type ServerMetrics } from '@/api/system/monitor'
import {
  fetchDashboardMetrics,
  type DashboardMetricsResponse,
  type SystemResourceData,
  type CircuitBreakerState
} from '@/api/monitor/prometheus'
import { createApi, createRawApi } from '@/utils/http/api-base'

// ─── 类型定义 ───────────────────────────────────────────────────────────────

/** 仪表盘顶部 4 张状态卡片数据 */
export interface DashboardStatusCards {
  /** 系统健康状态: ok | degraded | error */
  healthStatus: 'ok' | 'degraded' | 'error'
  cpuUsage: number
  memoryUsage: number
  diskUsage: number
}

/** 系统资源概览 */
export interface SystemResourceOverview {
  cpu: number
  memory: number
  disk: number
  network_in: number
  network_out: number
  uptime: number
  /** 运行时长 human-readable */
  uptimeDisplay: string
}

/** 核心业务统计 */
export interface CoreBusinessStats {
  strategyCount: number
  backtestCount: number
  factorCount: number
  activeDataSources: number
}

/** 最近事件 */
export interface RecentEvent {
  id: string
  time: string
  type: 'alert' | 'backtest' | 'crawler' | 'system'
  level: 'info' | 'warning' | 'error'
  message: string
  detail?: string
}

/** 仪表盘完整数据 */
export interface DashboardData {
  statusCards: DashboardStatusCards
  systemResources: SystemResourceOverview
  businessStats: CoreBusinessStats
  circuitBreakers: CircuitBreakerState[]
  recentEvents: RecentEvent[]
  monitorMetrics: SystemResourceData | null
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

const schedulerApi = createApi('/api/v1/scheduler')
const strategyApi = createApi('/api/v1/strategies')
const backtestApi = createApi('/api/v1/backtest')
const datacenterApi = createApi('/api/v1/datacenter')
const factorRaw = createRawApi('/api/v1/factor')
const alertsRaw = createRawApi('/api/v1/alerts')

/** 调度器状态 */
interface SchedulerStatus {
  status?: string
  task_count?: number
  running_tasks?: number
  pending_tasks?: number
}

// ─── 数据获取函数 ───────────────────────────────────────────────────────────

/** 系统资源指标（已有成熟 API） */
async function getServerMetrics(): Promise<ServerMetrics> {
  return await fetchServerMetrics()
}

/** 监控大盘指标（已有成熟 API） */
async function getDashboardMetrics(): Promise<DashboardMetricsResponse | null> {
  try {
    return await fetchDashboardMetrics()
  } catch (error) {
    return null
  }
}

/** 调度器状态 */
async function getSchedulerStatus(): Promise<SchedulerStatus | null> {
  try {
    return await schedulerApi.get<SchedulerStatus>('/status')
  } catch {
    return null
  }
}

/** 策略总数 */
async function getStrategyCount(): Promise<number> {
  try {
    const res = await strategyApi.get<{ total?: number }>('/', { page: '1', page_size: '1' })
    return res?.total ?? 0
  } catch {
    return 0
  }
}

/** 回测总数 */
async function getBacktestCount(): Promise<number> {
  try {
    const res = await backtestApi.get<{ total?: number }>('/', { page: '1', page_size: '1' })
    return res?.total ?? 0
  } catch {
    return 0
  }
}

/**
 * 因子总数（通过统一因子注册表统计端点）
 * 后端路由: GET /api/v1/factor/registry-stats
 */
async function getFactorCount(): Promise<number> {
  try {
    // 后端返回格式: { data: { total_count, source_breakdown: {...} }, ... }
    const json = await factorRaw.get<{ data?: { total_count?: number }; total_count?: number }>(
      '/registry-stats'
    )
    return json?.data?.total_count ?? json?.total_count ?? 0
  } catch {
    return 0
  }
}

/** 数据源统计 */
async function getDataSourceStats(): Promise<{ total: number; active: number }> {
  try {
    const res = await datacenterApi.get<{ total?: number }>('/sources', {
      page: '1',
      page_size: '1'
    })
    return { total: res?.total ?? 0, active: res?.total ?? 0 }
  } catch {
    return { total: 0, active: 0 }
  }
}

/** 最近告警 */
async function getRecentAlerts(): Promise<RecentEvent[]> {
  try {
    const json = await alertsRaw.get<{
      data?: { records?: Array<Record<string, unknown>> }
      records?: Array<Record<string, unknown>>
    }>('/history?page=1&size=8')
    const records = json?.data?.records ?? json?.records ?? []
    return records.map((item: Record<string, unknown>) => ({
      id: String(item.id ?? ''),
      time: String(item.created_at ?? item.triggered_at ?? ''),
      type: 'alert' as const,
      level: (item.level as RecentEvent['level']) ?? 'warning',
      message: String(item.alert_name ?? item.rule_name ?? '系统告警'),
      detail: String(item.description ?? item.message ?? '')
    }))
  } catch {
    return []
  }
}

/** 最近回测 */
async function getRecentBacktests(): Promise<RecentEvent[]> {
  try {
    const res = await backtestApi.get<{ items?: Array<Record<string, unknown>> }>('/', {
      page: '1',
      page_size: '5'
    })
    const items = res?.items ?? []
    return items.map((item: Record<string, unknown>) => ({
      id: String(item.id ?? ''),
      time: String(item.created_at ?? item.started_at ?? ''),
      type: 'backtest' as const,
      level: (item.status === 'completed'
        ? 'info'
        : item.status === 'failed'
          ? 'error'
          : 'warning') as RecentEvent['level'],
      message: `回测: ${String(item.strategy_name ?? item.name ?? '未知策略')}`,
      detail: `状态: ${String(item.status ?? 'unknown')}`
    }))
  } catch {
    return []
  }
}

// ─── 聚合查询 ───────────────────────────────────────────────────────────────

/**
 * 获取仪表盘完整数据
 * 并发请求所有数据源，任一失败不影响其他
 */
export async function fetchDashboardData(): Promise<DashboardData> {
  const [
    metrics,
    dashMetrics,
    scheduler,
    strategyCount,
    backtestCount,
    factorCount,
    dataSourceStats,
    alerts,
    backtests
  ] = await Promise.allSettled([
    getServerMetrics(),
    getDashboardMetrics(),
    getSchedulerStatus(),
    getStrategyCount(),
    getBacktestCount(),
    getFactorCount(),
    getDataSourceStats(),
    getRecentAlerts(),
    getRecentBacktests()
  ])

  // 系统指标
  const m =
    metrics.status === 'fulfilled'
      ? metrics.value
      : {
          cpu: { usage: 0, cores: 1 },
          memory: { total: 0, used: 0, free: 0, usage: 0 },
          disk: { total: 0, used: 0, free: 0, usage: 0 },
          uptime: 0,
          loadAverage: [0, 0, 0]
        }

  // 监控大盘指标
  const dm = dashMetrics.status === 'fulfilled' ? dashMetrics.value : null

  // 状态卡片
  const statusCards: DashboardStatusCards = {
    healthStatus: m.cpu.usage > 0 ? 'ok' : 'degraded',
    cpuUsage: m.cpu.usage,
    memoryUsage: m.memory.usage,
    diskUsage: m.disk.usage
  }

  // 系统资源
  const systemResources: SystemResourceOverview = {
    cpu: m.cpu.usage,
    memory: m.memory.usage,
    disk: m.disk.usage,
    network_in: dm?.system_resource?.network_in ?? 0,
    network_out: dm?.system_resource?.network_out ?? 0,
    uptime: m.uptime,
    uptimeDisplay: formatUptime(m.uptime)
  }

  // 业务统计
  const businessStats: CoreBusinessStats = {
    strategyCount: strategyCount.status === 'fulfilled' ? strategyCount.value : 0,
    backtestCount: backtestCount.status === 'fulfilled' ? backtestCount.value : 0,
    factorCount: factorCount.status === 'fulfilled' ? factorCount.value : 0,
    activeDataSources: dataSourceStats.status === 'fulfilled' ? dataSourceStats.value.active : 0
  }

  // 最近事件（合并告警和回测，按时间排序）
  const events = [
    ...(alerts.status === 'fulfilled' ? alerts.value : []),
    ...(backtests.status === 'fulfilled' ? backtests.value : [])
  ]
    .sort((a, b) => new Date(b.time).getTime() - new Date(a.time).getTime())
    .slice(0, 10)

  return {
    statusCards,
    systemResources,
    businessStats,
    circuitBreakers: dm?.circuit_breaker ?? [],
    recentEvents: events,
    monitorMetrics: dm?.system_resource ?? null
  }
}

// ─── 工具函数 ───────────────────────────────────────────────────────────────

/** 格式化运行时长 */
function formatUptime(seconds: number): string {
  if (seconds <= 0) return '--'
  const d = Math.floor(seconds / 86400)
  const h = Math.floor((seconds % 86400) / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  if (d > 0) return `${d}天 ${h}小时`
  if (h > 0) return `${h}小时 ${m}分`
  return `${m}分钟`
}

// ─── Console 大屏摘要 API ─────────────────────────────────────────────────

import type { ConsoleSummary } from '@/views/dashboard/console/types'
import { emptySummary } from '@/views/dashboard/console/types'

const consoleApi = createRawApi('/api/v1/dashboard')

/**
 * 获取 Console 大屏摘要数据
 * 聚合 KPI 指标 + 地图气泡数据
 * 失败时返回空结构，确保前端不白屏
 */
export async function fetchConsoleSummary(): Promise<ConsoleSummary> {
  try {
    const json = await consoleApi.get<{ data?: ConsoleSummary; code?: number }>(
      '/console-summary'
    )
    if (json?.data) {
      return json.data
    }
    // 兼容直接返回的情况
    if (json && 'kpi' in json) {
      return json as unknown as ConsoleSummary
    }
    return emptySummary()
  } catch {
    return emptySummary()
  }
}

// ─── 便捷导出 ───────────────────────────────────────────────────────────────

/** 获取熔断器状态列表 */
export async function fetchCircuitBreakers(): Promise<CircuitBreakerState[]> {
  try {
    const metrics = await getDashboardMetrics()
    return metrics?.circuit_breaker ?? []
  } catch {
    return []
  }
}

/** 获取调度器简要状态 */
export { getSchedulerStatus }
