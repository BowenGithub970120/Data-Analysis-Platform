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
import type { CountryAggregatedData } from '@/types/cattle-global/country'
import { TAB_KEYS } from '../../constants'
import { aggregateBrazilData } from '@/utils/cattle-global/country-aggregator'
import { loadArgentinaDataViaAggregator } from '@/utils/cattle-global/argentina-data'
import { loadAustraliaDashboardData } from '@/utils/cattle-global/australia-data'
import {
  aggregateCountryData,
  aggregateClimateData,
  aggregateUSAData
} from '@/utils/cattle-global/country-aggregator'
import { aggregateGlobalData } from '@/utils/cattle-global/global-aggregator'
import { getShippingSectionData } from '@/api/market/shipping'
import type { ShippingDashboardDataV2, ShippingSectionKey } from '@/types/shipping'

// ── 7 个国家 + climate + global ──

registerDashboardLoader(TAB_KEYS.BRAZIL, aggregateBrazilData)
registerDashboardLoader(TAB_KEYS.ARGENTINA, loadArgentinaDataViaAggregator)

const countryIds = [
  TAB_KEYS.URUGUAY,
  TAB_KEYS.USA,
  TAB_KEYS.CANADA,
  TAB_KEYS.AUSTRALIA,
  TAB_KEYS.NEW_ZEALAND,
  TAB_KEYS.EUROPE,
  TAB_KEYS.MEXICO,
  TAB_KEYS.PARAGUAY,
  TAB_KEYS.INDIA,
  TAB_KEYS.JAPAN,
  TAB_KEYS.KOREA,
  TAB_KEYS.SOUTH_AFRICA,
  TAB_KEYS.UK
] as const

for (const cid of countryIds) {
  if (cid === TAB_KEYS.USA) {
    // USA 额外拉取 CFTC/NASS 扩展数据 + 谷物期货 + 干旱监测
    registerDashboardLoader(cid, async (s, e) => {
      const [countryData, usaExtended, climateData] = await Promise.all([
        aggregateCountryData(cid, s, e),
        aggregateUSAData(s, e).catch(() => null),
        aggregateClimateData(s && e ? { start: s, end: e } : undefined).catch(() => null)
      ])
      const data = countryData as CountryAggregatedData
      if (usaExtended) {
        data.usaExtended = usaExtended
        // 将 droughtMonitor 映射到 usaExtended.drought，供 USAFeedComposite 消费
        if (usaExtended.droughtMonitor?.length) {
          data.usaExtended.drought = usaExtended.droughtMonitor
        }
      }
      // 将谷物期货数据挂到 usaExtended 上，供 USAFeedComposite 中的 GrainFuturesSection 使用
      if (climateData?.grainFutures?.length) {
        if (!data.usaExtended) {
          data.usaExtended = {} as NonNullable<CountryAggregatedData['usaExtended']>
        }
        data.usaExtended.grainFutures = climateData.grainFutures
      }
      return data
    })
  } else if (cid === TAB_KEYS.AUSTRALIA) {
    // Australia: 通用聚合 + MLA 专属数据
    registerDashboardLoader(cid, async (s, e) => {
      const [countryData, mlaData] = await Promise.all([
        aggregateCountryData(cid, s, e),
        loadAustraliaDashboardData(s, e).catch(() => null)
      ])
      const data = countryData as CountryAggregatedData
      if (mlaData) {
        data.mlaData = mlaData as unknown as Record<string, unknown>
      }
      return data
    })
  } else {
    registerDashboardLoader(cid, (s, e) => aggregateCountryData(cid, s, e))
  }
}

registerDashboardLoader(TAB_KEYS.CLIMATE, async (s, e) => {
  // aggregateClimateData 期望 { start, end } | undefined，转换 null → undefined
  const range = s && e ? { start: s, end: e } : undefined
  return aggregateClimateData(range)
})

// 全球供需平衡表 (2026-07-11 新增)
registerDashboardLoader(TAB_KEYS.GLOBAL, (s, e) => aggregateGlobalData(s, e))

// 牧区分析 Tab（从气候 Tab 独立，复用 aggregateClimateData）
registerDashboardLoader(TAB_KEYS.PASTURE, async (s, e) => {
  const range = s && e ? { start: s, end: e } : undefined
  return aggregateClimateData(range)
})

// 海运运价 Tab (2026-07-18 新增, V2 Section-based 重构)
registerDashboardLoader(TAB_KEYS.SHIPPING, async (s, e): Promise<ShippingDashboardDataV2> => {
  const sectionKeys: ShippingSectionKey[] = [
    'global-dry-bulk',
    'china-europe',
    'china-us',
    'other-routes'
  ]

  // 将 YYYY-MM-DD 转为 YYYY-MM-DD 格式（已经是，直接透传；s/e 为 null 时传 undefined）
  const dateStart = s ?? undefined
  const dateEnd = e ?? undefined

  const results = await Promise.all(
    sectionKeys.map((key) => getShippingSectionData(key, dateStart, dateEnd))
  )

  const sections = {} as Record<
    ShippingSectionKey,
    ShippingDashboardDataV2['sections'][ShippingSectionKey]
  >
  results.forEach((data, i) => {
    sections[sectionKeys[i]] = data
  })

  return {
    sections,
    lastUpdate: new Date().toISOString()
  }
})

/** 调试用：列出所有已注册 loader */
export function getRegisteredLoaders(): OuterTabName[] {
  return [
    TAB_KEYS.BRAZIL,
    TAB_KEYS.ARGENTINA,
    TAB_KEYS.URUGUAY,
    TAB_KEYS.USA,
    TAB_KEYS.CANADA,
    TAB_KEYS.AUSTRALIA,
    TAB_KEYS.NEW_ZEALAND,
    TAB_KEYS.EUROPE,
    TAB_KEYS.MEXICO,
    TAB_KEYS.PARAGUAY,
    TAB_KEYS.INDIA,
    TAB_KEYS.JAPAN,
    TAB_KEYS.KOREA,
    TAB_KEYS.SOUTH_AFRICA,
    TAB_KEYS.UK,
    TAB_KEYS.CLIMATE,
    TAB_KEYS.GLOBAL,
    TAB_KEYS.PASTURE,
    TAB_KEYS.SHIPPING
  ]
}
