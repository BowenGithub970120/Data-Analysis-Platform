/**
 * useBeefMarketAnalysis 拆分模块 — 模块级共享状态
 *
 * P0 优化：useBeefMarketAnalysis 被 index.vue (CPI Tab) 和 BeefMarketTab.vue
 * (海外市场 Tab) 各实例化一次，原本各自独立拉取相同宏观数据（2,749 条 / 6 页）。
 * 现将数据状态提升为模块级单例，两个实例共享同一份数据，init() 只执行一次。
 */
import { ref } from 'vue'
import type { MacroTimeSeries } from './types'

export const beefMarketSharedState = {
  loading: ref(false),
  error: ref<string | null>(null),
  allData: ref<Record<string, MacroTimeSeries>>({}),
  exportReady: ref(false),
  importedBeef8pc: ref<{ dates: string[]; values: (number | null)[] }>({
    dates: [],
    values: []
  }),
  brazilExportData: ref<{
    dates: string[]
    quantity: (number | null)[]
    price: (number | null)[]
    unit_quantity: string
    unit_price: string
  } | null>(null),
  initialized: false,
  _fetchMacroPromise: null as Promise<void> | null,
  _fetch8pcPromise: null as Promise<void> | null,
  _fetchBrazilPromise: null as Promise<void> | null,
  _cachedStart: '' as string,
  _cachedEnd: '' as string
}

export type BeefMarketSharedState = typeof beefMarketSharedState
