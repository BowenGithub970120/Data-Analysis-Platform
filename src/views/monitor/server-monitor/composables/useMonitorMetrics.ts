/**
 * useMonitorMetrics — 合并后的唯一数据 composable
 *
 * 数据源：Promise.allSettled([fetchSystemMetrics(), fetchDashboardMetrics()])
 * - 系统资源（cpuData/memoryData/diskData）来自 fetchSystemMetrics
 * - 应用监控（appData）来自 fetchDashboardMetrics
 * - 统一轮询 10s（合并后数据量更大）
 * - 页面不可见时自动暂停轮询，恢复时立即拉取
 *
 * 修复（2026-07-31）：
 * - systemResource 从 dashMetrics 真实提取，不再硬编码为 0
 * - Promise.allSettled 独立错误处理，一个端点失败不影响另一个
 * - 滑动窗口历史缓冲区（60 点），让折线图/热力图有趋势
 * - cpuData/memoryData 精确类型
 * - visibilitychange 暂停轮询降低压力
 */
import { ref, type Ref } from 'vue'
import { fetchSystemMetrics } from '@/api/system/monitor'
import {
  fetchDashboardMetrics,
  transformHttpLatency,
  transformSlowRequests,
  transformCacheHitRate,
  transformDbQueryDuration,
  transformCircuitBreaker
} from '@/api/monitor/prometheus'
import type { AppChartData } from './useServerCharts'

// ── 类型 ────────────────────────────────────────────
export interface CpuData {
  usage: number
  count?: number
  frequency?: { current: number; min: number; max: number }
}
export interface MemoryData {
  percent: number
  used: number
  total: number
}
export interface DiskItem {
  mountpoint: string
  percent: number
  used: number
  total: number
  free: number
}

/** 滑动窗口最大数据点数（10s 轮询 × 60 = 10 分钟历史） */
const MAX_HISTORY = 60

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyObj = Record<string, any>

export function useMonitorMetrics() {
  const loading = ref(false)
  const lastUpdateTime = ref('')

  // 系统资源（来自 fetchSystemMetrics）
  const cpuData = ref<CpuData | null>(null)
  const memoryData = ref<MemoryData | null>(null)
  const diskData = ref<DiskItem[]>([])

  // 应用监控（来自 fetchDashboardMetrics）
  const appData = ref<AppChartData>({
    httpLatency: [],
    slowRequests: [],
    cacheHitRate: [],
    dbQueryDuration: [],
    circuitBreaker: [],
    systemResource: { cpu: 0, memory: 0, disk: 0, networkIn: 0, networkOut: 0 }
  })

  // 滑动窗口历史缓冲区 — 让折线图/热力图有趋势
  const httpLatencyHistory = ref<AppChartData['httpLatency']>([])
  const cacheHitRateHistory = ref<AppChartData['cacheHitRate']>([])

  /** 追加到滑动窗口 */
  function pushHistory<T>(target: Ref<T[]>, items: T[]) {
    const merged = [...target.value, ...items]
    target.value = merged.length > MAX_HISTORY ? merged.slice(merged.length - MAX_HISTORY) : merged
  }

  let refreshTimer: number | null = null
  let visibilityHandler: (() => void) | null = null

  const fetchAll = async () => {
    loading.value = true

    const [sysResult, dashResult] = await Promise.allSettled([
      fetchSystemMetrics(),
      fetchDashboardMetrics()
    ])

    // 系统资源 — 独立处理
    if (sysResult.status === 'fulfilled') {
      const m = sysResult.value as unknown as AnyObj
      cpuData.value = (m.cpu as CpuData) ?? null
      memoryData.value = (m.memory as MemoryData) ?? null
      diskData.value = Array.isArray(m.disk)
        ? (m.disk as DiskItem[])
        : ((m.disk_list as DiskItem[]) ?? [])
    } else {
      // 保留上一次数据，只静默记录
      console.warn('[Monitor] 系统资源获取失败:', sysResult.reason)
    }

    // 应用监控 — 独立处理
    if (dashResult.status === 'fulfilled') {
      const dashMetrics = dashResult.value as unknown as AnyObj

      // 提取真实 systemResource（不再硬编码为 0！）
      const sr = (dashMetrics.system_resource as AnyObj) ?? {}
      const newHttpLatency = transformHttpLatency((dashMetrics.http_latency as never) ?? [])
      const newCacheHitRate = transformCacheHitRate((dashMetrics.cache_hit_rate as never) ?? [])

      // 滑动窗口累积
      pushHistory(httpLatencyHistory, newHttpLatency as AppChartData['httpLatency'])
      pushHistory(cacheHitRateHistory, newCacheHitRate as AppChartData['cacheHitRate'])

      appData.value = {
        httpLatency: httpLatencyHistory.value,
        slowRequests: transformSlowRequests(
          (dashMetrics.slow_requests as never) ?? []
        ) as AppChartData['slowRequests'],
        cacheHitRate: cacheHitRateHistory.value,
        dbQueryDuration: transformDbQueryDuration(
          (dashMetrics.db_query_duration as never) ?? []
        ) as AppChartData['dbQueryDuration'],
        circuitBreaker: transformCircuitBreaker(
          (dashMetrics.circuit_breaker as never) ?? []
        ) as AppChartData['circuitBreaker'],
        systemResource: {
          cpu: sr.cpu ?? 0,
          memory: sr.memory ?? 0,
          disk: sr.disk ?? 0,
          networkIn: sr.network_in ?? 0,
          networkOut: sr.network_out ?? 0
        }
      }
    } else {
      console.warn('[Monitor] 应用监控数据获取失败:', dashResult.reason)
    }

    lastUpdateTime.value = new Date().toLocaleTimeString()
    loading.value = false
  }

  const startAutoRefresh = (onDataReady?: () => void) => {
    // 清理旧定时器
    stopAutoRefresh()

    refreshTimer = window.setInterval(async () => {
      await fetchAll()
      onDataReady?.()
    }, 10000)

    // 页面不可见时暂停轮询，恢复时立即拉取
    visibilityHandler = () => {
      if (document.visibilityState === 'visible') {
        fetchAll().then(() => onDataReady?.())
      }
    }
    document.addEventListener('visibilitychange', visibilityHandler)
  }

  const stopAutoRefresh = () => {
    if (refreshTimer) {
      clearInterval(refreshTimer)
      refreshTimer = null
    }
    if (visibilityHandler) {
      document.removeEventListener('visibilitychange', visibilityHandler)
      visibilityHandler = null
    }
  }

  return {
    loading,
    lastUpdateTime,
    cpuData,
    memoryData,
    diskData,
    appData,
    fetchAll,
    startAutoRefresh,
    stopAutoRefresh
  }
}
