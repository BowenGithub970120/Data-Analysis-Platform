/**
 * useArgentinaLiveCattleCharts 拆分模块 — 图表交互状态（系列选择 / 视图模式）
 *
 * 承载 C2（屠钩价格）、C3（活体价格）、委托商、RUCA 的勾选态与视图模式，
 * 并在数据变化时同步"可用系列"列表。
 */
import { ref, watch } from 'vue'
import type { ArgentinaDashboardData } from '@/utils/cattle-global/argentina-data'

/** RUCA 大类前缀 → 中文名（大类聚合视图与子品类明细视图共用） */
export const RUCA_PREFIXES = [
  { prefix: 'NOVILLOS', label: '阉牛' },
  { prefix: 'VACAS', label: '母牛' },
  { prefix: 'TOROS', label: '公牛' },
  { prefix: 'TERNEROS', label: '犊牛(公)' },
  { prefix: 'TERNERAS', label: '犊牛(母)' },
  { prefix: 'VAQUILLONAS', label: '小母牛' },
  { prefix: 'NOVILLITOS', label: '小阉牛' },
  { prefix: 'MEJ', label: '肉用幼牛' }
]

/** 元数据列前缀，过滤字段时需排除 */
function isMetaKey(key: string): boolean {
  return (
    key !== 'date' && !key.startsWith('id') && !key.startsWith('row_') && !key.startsWith('crawled')
  )
}

export function useArgentinaChartControls(data: () => ArgentinaDashboardData) {
  const c2SelectedSeries = ref<string[]>([
    'novillo',
    'vaca',
    'vaquillona',
    'exportacion_manufactura_480kg',
    'consumo_420_440kg'
  ])
  const c2AvailableSeries = ref<string[]>([])
  const c2ViewMode = ref<'all' | 'top10' | 'custom'>('all')
  const c3Tab = ref<'weight' | 'origin' | 'intl'>('weight')
  const c3ViewMode = ref<'all' | 'top10' | 'custom'>('all')
  const c3SelectedSeries = ref<string[]>([])
  const c3AvailableSeries = ref<string[]>([])
  const consignatarioMode = ref<'absolute' | 'share'>('absolute')
  const rucaViewMode = ref<'grouped' | 'detail'>('grouped')

  // 同步可用系列列表
  watch(
    () => data(),
    (d) => {
      if (!d) return
      const gd = d.ipcvaGanchoData
      c2AvailableSeries.value = Object.keys(gd).filter(isMetaKey)
      const pd = d.ipcvaPieData
      c3AvailableSeries.value = Object.keys(pd).filter(isMetaKey)
    },
    { immediate: true }
  )

  return {
    c2SelectedSeries,
    c2AvailableSeries,
    c2ViewMode,
    c3Tab,
    c3ViewMode,
    c3SelectedSeries,
    c3AvailableSeries,
    consignatarioMode,
    rucaViewMode
  }
}

export type ArgentinaChartControls = ReturnType<typeof useArgentinaChartControls>

/** 根据 viewMode 过滤 keys */
export function filterKeysByViewMode(
  allKeys: string[],
  mode: 'all' | 'top10' | 'custom',
  selectedKeys: string[],
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  pd: Record<string, any[]>
): string[] {
  if (mode === 'custom') {
    return selectedKeys.filter((k) => allKeys.includes(k))
  }
  if (mode === 'top10') {
    const scored = allKeys.map((k) => {
      const arr = pd[k] || []
      let lastVal = NaN
      for (let i = arr.length - 1; i >= 0; i--) {
        if (!isNaN(arr[i])) {
          lastVal = arr[i]
          break
        }
      }
      return { key: k, value: lastVal }
    })
    scored.sort((a, b) => b.value - a.value)
    return scored.slice(0, 10).map((s) => s.key)
  }
  return allKeys
}
