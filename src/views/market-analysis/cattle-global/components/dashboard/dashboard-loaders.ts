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
  aggregateClimateData,
  aggregateUSAData
} from '@/utils/cattle-global/country-aggregator'
import { aggregateGlobalData } from '@/utils/cattle-global/global-aggregator'

// ── 8 个国家 + climate + global ──

registerDashboardLoader('brazil', aggregateBrazilData)
registerDashboardLoader(
  'argentina',
  loadArgentinaDataViaAggregator as (s: string | null, e: string | null) => Promise<any>
)

const countryIds = ['uruguay', 'usa', 'canada', 'australia', 'new_zealand', 'europe', 'uk'] as const

for (const cid of countryIds) {
  if (cid === 'usa') {
    // USA 额外拉取 CFTC/NASS 扩展数据
    registerDashboardLoader(cid, async (s, e) => {
      const [countryData, usaExtended] = await Promise.all([
        aggregateCountryData(cid, s, e),
        aggregateUSAData(s, e).catch(() => null)
      ])
      if (usaExtended) {
        ;(countryData as any).usaExtended = usaExtended
      }
      return countryData
    })
  } else {
    registerDashboardLoader(cid, (s, e) => aggregateCountryData(cid, s, e))
  }
}

registerDashboardLoader('climate', async (s, e) => {
  // aggregateClimateData 期望 { start, end } | undefined，转换 null → undefined
  const range = s && e ? { start: s, end: e } : undefined
  return aggregateClimateData(range)
})

// 全球供需平衡表 (2026-07-11 新增)
//   - USDA PS&D 部分为骨架，USDA PSD Online API 适配器待接入
//   - 中国 4 段公式表实际数据已就绪
registerDashboardLoader('global', (s, e) => aggregateGlobalData(s, e))

// 中国 Tab (Phase 1 新增) — 复用 global aggregator
registerDashboardLoader('china', (s, e) => aggregateGlobalData(s, e))

/** 调试用：列出所有已注册 loader */
export function getRegisteredLoaders(): OuterTabName[] {
  // 通过 import * 间接获取；这里直接列出
  return ['brazil', 'argentina', ...countryIds, 'climate', 'global', 'china']
}
