/**
 * Dashboard Loader 注册表
 *
 * 把每个 tab 的数据加载函数注册到 Pinia store。
 * index.vue / DashboardForTab 通过 store.loadTabData(tab) 触发。
 *
 * 添加新 tab：实现 loader + 在本文件 registerDashboardLoader(...) 注册。
 */
import { registerDashboardLoader } from '@/store/modules/cattle-global'
import type { OuterTabName } from '@/types/cattle-global'
import { aggregateBrazilData } from '@/utils/cattle-global/country-aggregator'
import { loadArgentinaDataViaAggregator } from '@/utils/cattle-global/argentina-data'
import {
  aggregateCountryData,
  aggregateClimateData
} from '@/utils/cattle-global/country-aggregator'

// ── 8 个国家 + climate ──

registerDashboardLoader('brazil', aggregateBrazilData)
registerDashboardLoader(
  'argentina',
  loadArgentinaDataViaAggregator as (s: string | null, e: string | null) => Promise<any>
)

const countryIds = ['uruguay', 'usa', 'canada', 'australia', 'new_zealand', 'europe'] as const

for (const cid of countryIds) {
  registerDashboardLoader(cid, (s, e) => aggregateCountryData(cid, s, e))
}

registerDashboardLoader('climate', async (s, e) => {
  // aggregateClimateData 期望 { start, end } | undefined，转换 null → undefined
  const range = s && e ? { start: s, end: e } : undefined
  return aggregateClimateData(range)
})

// 'global' tab 已删除，不注册（loadTabData 内部检测后置 error 即可）

/** 调试用：列出所有已注册 loader */
export function getRegisteredLoaders(): OuterTabName[] {
  // 通过 import * 间接获取；这里直接列出
  return ['brazil', 'argentina', ...countryIds, 'climate']
}
