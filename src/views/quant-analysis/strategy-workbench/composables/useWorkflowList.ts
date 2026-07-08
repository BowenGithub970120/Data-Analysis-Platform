/**
 * useWorkflowList — 工作流列表数据获取
 * ====================================
 * 提供 items / loading / error / refresh 四要素
 * 自动在 onMounted 时拉取一次
 */

import { onMounted, ref } from 'vue'
import { listWorkflows } from '@/api/quant/workflow'
import type { Workflow } from '@/views/quant-analysis/workflow/types'

export function useWorkflowList() {
  const items = ref<Workflow[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  const refresh = async (): Promise<void> => {
    loading.value = true
    error.value = null
    try {
      const data = await listWorkflows()
      items.value = Array.isArray(data) ? data : []
    } catch (e) {
      error.value = e instanceof Error ? e.message : '加载工作流失败'
    } finally {
      loading.value = false
    }
  }

  onMounted(refresh)

  return { items, loading, error, refresh }
}
