/**
 * useDataSourceConfig — 数据源配置 composable
 *
 * 封装数据源列表获取与同步触发逻辑。
 * 使用 dataCenterApi 统一 API 客户端。
 * 同步为后台任务：触发后轮询 GET /sync-tasks/{task_id} 直至 completed / failed。
 */
import { ref } from 'vue'
import { dataCenterApi } from '@/api/quant/data-center'
import type { DataSourceSummary } from '../types'

/** 轮询间隔（毫秒） */
const POLL_INTERVAL_MS = 1500
/** 轮询上限（大库 COUNT(*) 可能较慢） */
const POLL_MAX_ATTEMPTS = 60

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

  /** 等待同步任务完成；返回最终状态描述 */
  async function waitForSyncTask(taskId: string): Promise<'completed' | 'failed' | 'timeout'> {
    for (let i = 0; i < POLL_MAX_ATTEMPTS; i++) {
      await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS))
      try {
        const task = await dataCenterApi.getSyncTask(taskId)
        if (task.status === 'completed') return 'completed'
        if (task.status === 'failed') return 'failed'
      } catch {
        // 单次轮询失败不中断，继续重试
      }
    }
    return 'timeout'
  }

  /**
   * 触发数据源同步，并等待后台任务结束（或超时）后刷新列表。
   * 返回 { taskId, outcome }。
   */
  async function syncSource(
    sourceId: string
  ): Promise<{ taskId: string; outcome: 'completed' | 'failed' | 'timeout' }> {
    const result = await dataCenterApi.syncSource(sourceId)
    const taskId = result.task_id
    try {
      const outcome = await waitForSyncTask(taskId)
      return { taskId, outcome }
    } finally {
      // 无论轮询结果如何都刷新列表（同步会更新元数据）
      await fetchSources()
    }
  }

  return {
    sources,
    loading,
    error,
    fetchSources,
    syncSource
  }
}
