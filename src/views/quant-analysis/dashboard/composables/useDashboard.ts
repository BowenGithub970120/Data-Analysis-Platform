/**
 * Dashboard 数据获取 composable
 */
import { ref, onMounted } from 'vue'
import { dashboardApi } from '@/api/quant/dashboard'
import type { DashboardOverview } from '../types'

export function useDashboard() {
  const overview = ref<DashboardOverview | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  async function fetchOverview() {
    loading.value = true
    error.value = null
    try {
      const res = await dashboardApi.overview()
      overview.value = res
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : '获取总览数据失败'
      console.error('[Dashboard] fetchOverview failed:', err)
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    fetchOverview()
  })

  return {
    overview,
    loading,
    error,
    fetchOverview
  }
}
