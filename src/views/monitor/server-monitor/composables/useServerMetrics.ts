/**
 * useServerMetrics — 系统资源数据获取 + 轮询
 *
 * 职责：
 * - 封装 fetchSystemMetrics / fetchHealthCheck API 调用
 * - 管理 loadingSystem, 各指标响应式状态
 * - 提供 5s 自动轮询（startAutoRefresh / stopAutoRefresh）
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { fetchSystemMetrics, fetchHealthCheck, type HealthCheck } from '@/api/system/monitor'

const getErrorMessage = (error: unknown): string => {
  if (error instanceof Error) return error.message
  return String(error)
}

export function useServerMetrics() {
  const loadingSystem = ref(false)
  const healthData = ref<HealthCheck | null>(null)
  const cpuData = ref<any>(null)
  const memoryData = ref<any>(null)
  const diskData = ref<any[]>([])
  const networkData = ref<any>(null)
  const processData = ref<any>(null)
  const systemData = ref<any>(null)

  let refreshTimer: number | null = null

  const fetchData = async () => {
    try {
      loadingSystem.value = true
      const [metrics, health] = await Promise.all([fetchSystemMetrics(), fetchHealthCheck()])
      const m = metrics as any
      cpuData.value = m.cpu
      memoryData.value = m.memory
      diskData.value = Array.isArray(m.disk) ? m.disk : (m.disk_list ?? [])
      networkData.value = m.network
      processData.value = m.process
      systemData.value = m.system
      healthData.value = health
    } catch (error: unknown) {
      ElMessage.error(getErrorMessage(error) || '获取监控数据失败')
    } finally {
      loadingSystem.value = false
    }
  }

  const startAutoRefresh = (onDataReady?: () => void) => {
    refreshTimer = window.setInterval(async () => {
      await fetchData()
      onDataReady?.()
    }, 5000)
  }

  const stopAutoRefresh = () => {
    if (refreshTimer) {
      clearInterval(refreshTimer)
      refreshTimer = null
    }
  }

  return {
    // 状态
    loadingSystem,
    healthData,
    cpuData,
    memoryData,
    diskData,
    networkData,
    processData,
    systemData,
    // 方法
    fetchData,
    startAutoRefresh,
    stopAutoRefresh
  }
}
