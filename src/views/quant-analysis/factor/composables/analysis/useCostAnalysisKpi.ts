// ── useCostAnalysisKpi.ts ──────────────────────────────────────────────────
// CostAnalysisPanel KPI 计算属性
// 从 CostAnalysisPanel.vue 拆出：所有 computed 显示值
// =============================================================================

import { computed } from 'vue'
import type { Ref } from 'vue'
import type { factorApi } from '@/api/quant/factor'

type CostResult = Awaited<ReturnType<typeof factorApi.costAnalysis>>

export function useCostAnalysisKpi(
  result: Ref<CostResult | null>,
  capital: () => number,
  rebalanceFreq: () => string
) {
  const turnoverLabel = computed(() => {
    const t = result.value?.annualized_turnover
    return t != null ? `${(t * 100).toFixed(1)}%` : '-'
  })

  const netReturnLabel = computed(() => {
    const r = result.value?.net_return_annualized
    return r != null ? `${(r * 100).toFixed(2)}%` : '-'
  })

  const netReturnClass = computed(() => {
    const r = result.value?.net_return_annualized
    if (r == null) return 'cap-kpi-card--gray'
    return r >= 0 ? 'cap-kpi-card--green' : 'cap-kpi-card--red'
  })

  const grossReturnLabel = computed(() => {
    const r = result.value?.gross_return_annualized
    return r != null ? `${(r * 100).toFixed(2)}%` : '-'
  })

  const capacityLabel = computed(() => {
    const c = result.value?.capacity_rmb
    if (c == null) return '-'
    if (c >= 1e8) return `¥${(c / 1e8).toFixed(1)} 亿`
    if (c >= 1e4) return `¥${(c / 1e4).toFixed(0)} 万`
    return `¥${c.toLocaleString()}`
  })

  const capitalLabel = computed(() => {
    const c = capital()
    if (c >= 1e8) return `${c / 1e8} 亿`
    if (c >= 1e4) return `${c / 1e4} 万`
    return `${c}`
  })

  const costRatioLabel = computed(() => {
    const r = result.value?.cost_ratio
    return r != null ? `${(r * 100).toFixed(1)}%` : '-'
  })

  const rebalanceFreqLabel = computed(() => {
    const map: Record<string, string> = { daily: '日度', weekly: '周度', monthly: '月度' }
    return map[rebalanceFreq()] || '-'
  })

  return {
    turnoverLabel,
    netReturnLabel,
    netReturnClass,
    grossReturnLabel,
    capacityLabel,
    capitalLabel,
    costRatioLabel,
    rebalanceFreqLabel
  }
}
