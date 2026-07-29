/**
 * Console 大屏数据获取 composable
 *
 * 首屏：调用 console-summary API 获取 KPI + 地图数据
 * 图表详情：各图表组件内部自行调用现有 API（懒加载）
 */

import { ref, onMounted } from 'vue'
import { fetchConsoleSummary } from '@/api/dashboard'
import type { ConsoleSummary } from '../types'
import { emptySummary } from '../types'

export function useConsoleData() {
  const summary = ref<ConsoleSummary>(emptySummary())
  const loading = ref(true)
  const error = ref<string | null>(null)

  async function loadSummary() {
    loading.value = true
    error.value = null
    try {
      summary.value = await fetchConsoleSummary()
    } catch (e) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
      summary.value = emptySummary()
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadSummary()
  })

  return {
    summary,
    loading,
    error,
    refresh: loadSummary,
  }
}
