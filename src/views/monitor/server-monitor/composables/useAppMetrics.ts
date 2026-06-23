/**
 * useAppMetrics — 应用监控 Tab 数据获取
 *
 * 职责：
 * - 封装 fetchDashboardMetrics + transform 系列 API 调用
 * - 管理 loadingApp, appData, appLastUpdateTime 响应式状态
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import {
  fetchDashboardMetrics,
  transformHttpLatency,
  transformSlowRequests,
  transformCacheHitRate,
  transformDbQueryDuration,
  transformCircuitBreaker,
  transformSystemResource,
  type SlowRequestPoint,
  type CacheHitRatePoint
} from '@/api/monitor/prometheus'
import type { AppChartData } from './useServerCharts'

const getErrorMessage = (error: unknown): string => {
  if (error instanceof Error) return error.message
  return String(error)
}

export function useAppMetrics() {
  const loadingApp = ref(false)
  const appLastUpdateTime = ref(new Date().toLocaleTimeString())
  const appData = ref<AppChartData>({
    httpLatency: [],
    slowRequests: [],
    cacheHitRate: [],
    dbQueryDuration: [],
    circuitBreaker: [],
    systemResource: { cpu: 0, memory: 0, disk: 0, networkIn: 0, networkOut: 0 }
  })

  const fetchAppData = async () => {
    try {
      loadingApp.value = true
      const data = await fetchDashboardMetrics()
      appData.value = {
        httpLatency: transformHttpLatency(data.http_latency),
        slowRequests: transformSlowRequests(data.slow_requests),
        cacheHitRate: transformCacheHitRate(data.cache_hit_rate),
        dbQueryDuration: transformDbQueryDuration(data.db_query_duration),
        circuitBreaker: transformCircuitBreaker(data.circuit_breaker),
        systemResource: transformSystemResource(data.system_resource)
      }
      appLastUpdateTime.value = new Date().toLocaleTimeString()
    } catch (error: unknown) {
      ElMessage.error(getErrorMessage(error) || '获取应用监控数据失败')
    } finally {
      loadingApp.value = false
    }
  }

  return {
    loadingApp,
    appLastUpdateTime,
    appData,
    fetchAppData
  }
}
