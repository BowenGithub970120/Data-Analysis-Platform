/**
 * useExperimentList — 实验列表数据获取
 * ======================================
 * 提供 items / loading / error / refresh 四要素
 * 自动在 onMounted 时拉取一次
 */

import { onMounted, ref } from 'vue'
import { listExperiments, type ExperimentItem } from '@/api/quant/experiment'
import type { Experiment, ExperimentStatus } from '@/views/quant-analysis/experiment/types'

/** API 状态 → 视图层状态的穷举映射（避免强转） */
const STATUS_MAP: Record<ExperimentItem['status'], ExperimentStatus> = {
  pending: 'pending',
  running: 'running',
  completed: 'completed',
  failed: 'failed'
}

/**
 * 将 API 层的 ExperimentItem 映射为视图层的 Experiment 形态
 * 仅做字段补全，类型对齐由 Experiment 接口兜底
 */
function toExperiment(item: ExperimentItem): Experiment {
  return {
    id: item.id,
    name: item.name,
    strategy_id: '',
    strategy_name: item.strategy_name,
    status: STATUS_MAP[item.status] ?? 'pending',
    created_at: item.created_at,
    updated_at: item.updated_at,
    progress: item.progress
  }
}

export function useExperimentList() {
  const items = ref<Experiment[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)

  const refresh = async (): Promise<void> => {
    loading.value = true
    error.value = null
    try {
      const res = await listExperiments()
      const list = res?.data ?? []
      items.value = list.map(toExperiment)
    } catch (e) {
      error.value = e instanceof Error ? e.message : '加载实验失败'
    } finally {
      loading.value = false
    }
  }

  onMounted(refresh)

  return { items, loading, error, refresh }
}
