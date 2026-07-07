/**
 * useDataSourceConfig — 数据源配置 composable
 *
 * 封装数据源列表获取与同步触发逻辑。
 * 使用 dataCenterApi 统一 API 客户端。
 */
import { ref } from 'vue'
import { dataCenterApi } from '@/api/quant/data-center'
import type { DataSourceSummary, SyncTaskResponse } from '../types'

export function useDataSourceConfig() {
  const sources = ref<DataSourceSummary[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  /** 获取所有数据源状态 */
  async function fetchSources(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const data = await dataCenterApi.getSources()
      sources.value = data as unknown as DataSourceSummary[]
    } catch (err: unknown) {
      error.value = err instanceof Error ? err.message : '获取数据源列表失败'
    } finally {
      loading.value = false
    }
  }

  /** 触发数据源同步 */
  async function syncSource(sourceId: string): Promise<string> {
    const result = await dataCenterApi.syncSource(sourceId)
    // 同步后立即刷新列表
    await fetchSources()
    return result.task_id
  }

  return {
    sources,
    loading,
    error,
    fetchSources,
    syncSource
  }
}
