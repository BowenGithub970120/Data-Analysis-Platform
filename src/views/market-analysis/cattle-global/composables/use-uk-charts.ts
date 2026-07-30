/**
 * use-uk-charts.ts — UK 专属图表构建 composable
 *
 * 封装 UK 三个 Section（S2 养殖 / S3 屠宰 / S4 消费）共用的 ECharts option 构建逻辑。
 * 每个 hook 接收 data Ref<CountryAggregatedData | null>，返回 computed option 和 chartCount。
 */

import { ref, computed, type Ref } from 'vue'
import type { CountryAggregatedData } from '@/types/cattle-global/country'
import type { PriceSeries, PricePoint } from '@/types/cattle-global'
import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'

/** 从 PricePoint[] 构建单系列 PriceSeries（用于 overall 模式下的加权均价折线） */
function wrapAsSeries(data: PricePoint[], name: string, unit: string): PriceSeries[] {
  if (!data.length) return []
  return [{ name, data, unit, frequency: '月度', source: 'AHDB' }]
}

// ── S2 养殖：useUKUpstreamCharts ──

export function useUKUpstreamCharts(data: Ref<CountryAggregatedData | null>) {
  /** 加权均价趋势（单线） */
  const weightedPriceOption = computed(() => {
    const d = data.value
    if (!d) return null
    const series = wrapAsSeries(d.overview.priceTrend, '加权均价', 'GBP/kg')
    if (!series.length) return null
    return buildMultiLineChart(series, '', { frequency: '月度', source: 'AHDB', unit: 'GBP/kg' })
  })

  /** 维度切换模式 */
  const dimensionMode = ref<'overall' | 'europGrade' | 'region'>('overall')

  /** 维度对比多线 */
  const dimensionOption = computed(() => {
    const d = data.value
    if (!d) return null

    let series: PriceSeries[] = []
    if (dimensionMode.value === 'overall') {
      series = wrapAsSeries(d.overview.priceTrend, '加权均价', 'GBP/kg')
    } else if (dimensionMode.value === 'europGrade') {
      series = d.extended.ukDeadweightByEurop ?? []
    } else if (dimensionMode.value === 'region') {
      series = d.extended.ukDeadweightByRegion ?? []
    }

    if (!series.length) return null
    return buildMultiLineChart(series, '', { frequency: '月度', source: 'AHDB', unit: 'GBP/kg' })
  })

  const chartCount = computed(() => {
    let n = 0
    if (weightedPriceOption.value) n++
    if (dimensionOption.value) n++
    return n
  })

  return { weightedPriceOption, dimensionMode, dimensionOption, chartCount }
}

// ── S3 屠宰：useUKMidstreamCharts ──

export function useUKMidstreamCharts(data: Ref<CountryAggregatedData | null>) {
  const dimensionMode = ref<'overall' | 'category' | 'region'>('overall')

  const dimensionOption = computed(() => {
    const d = data.value
    if (!d) return null

    let series: PriceSeries[] = []
    if (dimensionMode.value === 'overall') {
      // 用 slaughterProduction 的 slaughter 字段
      const pts: PricePoint[] = d.overview.slaughterProduction.map((p) => ({
        date: p.date,
        value: p.slaughter
      }))
      series = wrapAsSeries(pts, '屠宰量', '头')
    } else if (dimensionMode.value === 'category') {
      series = d.extended.ukSlaughterByCategory ?? []
    } else if (dimensionMode.value === 'region') {
      series = d.extended.ukSlaughterByRegion ?? []
    }

    if (!series.length) return null
    return buildMultiLineChart(series, '', { frequency: '月度', source: 'Defra/AHDB', unit: '头' })
  })

  const chartCount = computed(() => {
    return dimensionOption.value ? 1 : 0
  })

  return { dimensionMode, dimensionOption, chartCount }
}

// ── S4 消费：useUKDownstreamCharts ──

export function useUKDownstreamCharts(data: Ref<CountryAggregatedData | null>) {
  /** 零售价格多线（8 种部位） */
  const retailPriceOption = computed(() => {
    const d = data.value
    if (!d) return null
    const series = d.extended.ukRetailPrices ?? []
    if (!series.length) return null
    return buildMultiLineChart(series, '', {
      frequency: '月度',
      source: 'AHDB/ONS',
      unit: 'GBP/kg'
    })
  })

  const chartCount = computed(() => {
    return retailPriceOption.value ? 1 : 0
  })

  return { retailPriceOption, chartCount }
}
