/**
 * useWholesalePrice — 批发市场价格 Composable
 *
 * 管理国内批发市场牛肉价格周度走势。
 */

import { ref, computed, shallowRef } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { getTableData } from '@/api/market/industry-data'

/** 批发市场价格行 */
export interface WholesalePriceRow {
  date?: string
  market?: string
  product?: string
  price?: number
  unit?: string
  week?: string
  avg_price?: number
  [key: string]: unknown
}

/** 筛选选项 */
export interface WholesaleFilterOption {
  label: string
  value: string
}

const CHART_COLORS = ['#378add', '#1d9e75', '#f59e0b', '#8b5cf6', '#ef4444', '#06b6d4']

export function useWholesalePrice() {
  // ── 状态 ──
  const loading = ref(false)
  const error = ref<string>()
  const rawData = shallowRef<WholesalePriceRow[]>([])

  // 筛选器状态
  const selectedMarket = ref<string>('')
  const selectedProduct = ref<string>('')

  // ── 派生数据 ──

  /** 市场筛选选项 */
  const marketOptions = computed<WholesaleFilterOption[]>(() => {
    const markets = new Set(rawData.value.map((r) => r.market).filter(Boolean) as string[])
    return Array.from(markets).map((m) => ({ label: m, value: m }))
  })

  /** 产品筛选选项 */
  const productOptions = computed<WholesaleFilterOption[]>(() => {
    const products = new Set(rawData.value.map((r) => r.product).filter(Boolean) as string[])
    return Array.from(products).map((p) => ({ label: p, value: p }))
  })

  /** 过滤后的数据 */
  const filteredData = computed<WholesalePriceRow[]>(() => {
    let data = rawData.value
    if (selectedMarket.value) {
      data = data.filter((r) => r.market === selectedMarket.value)
    }
    if (selectedProduct.value) {
      data = data.filter((r) => r.product === selectedProduct.value)
    }
    return data
  })

  /** 图表配置 */
  const chartOption = computed<EChartsCoreOption>(() => {
    const data = filteredData.value
    if (!data.length) return {}

    // 按市场分组
    const marketGroups = new Map<string, WholesalePriceRow[]>()
    for (const row of data) {
      const key = row.market ?? '未知市场'
      if (!marketGroups.has(key)) marketGroups.set(key, [])
      marketGroups.get(key)!.push(row)
    }

    // 构建 series（每个市场一条线）
    const series: Array<Record<string, unknown>> = []
    let colorIdx = 0
    const allDates = new Set<string>()

    for (const [market, rows] of marketGroups) {
      const sorted = [...rows].sort((a, b) => {
        const aDate = a.week ?? a.date ?? ''
        const bDate = b.week ?? b.date ?? ''
        return aDate.localeCompare(bDate)
      })

      const dates = sorted.map((r) => r.week ?? r.date ?? '')
      dates.forEach((d) => allDates.add(d))
      const prices = sorted.map((r) => r.price ?? r.avg_price ?? null)

      series.push({
        name: market,
        type: 'line',
        data: prices,
        itemStyle: { color: CHART_COLORS[colorIdx % CHART_COLORS.length] },
        smooth: true,
        symbol: 'circle',
        symbolSize: 3
      })
      colorIdx++
    }

    // 如果有多个市场但数据日期不一致，用统一的日期轴
    // 简化处理：取第一个市场的日期轴
    const firstGroup = marketGroups.values().next().value as WholesalePriceRow[] | undefined
    const xData = firstGroup
      ? [...firstGroup]
          .sort((a, b) => (a.week ?? a.date ?? '').localeCompare(b.week ?? b.date ?? ''))
          .map((r) => r.week ?? r.date ?? '')
      : []

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' }
      },
      legend: {
        type: 'scroll',
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: {
        type: 'category',
        data: xData,
        axisLabel: {
          color: 'var(--text-muted, #999)',
          rotate: xData.length > 24 ? 45 : 0
        }
      },
      yAxis: {
        type: 'value',
        name: '价格(元/公斤)',
        axisLabel: { color: 'var(--text-muted, #999)' }
      },
      series: series as EChartsCoreOption['series']
    }
  })

  // ── 数据获取 ──

  async function fetchData(): Promise<void> {
    loading.value = true
    error.value = undefined

    try {
      const res = await getTableData('china_wholesale', 'weekly_beef_price', { page_size: 2000 })
      rawData.value = res.rows as WholesalePriceRow[]
    } catch (err: unknown) {
      error.value = (err instanceof Error ? err.message : '数据加载失败') as string
    } finally {
      loading.value = false
    }
  }

  return {
    data: rawData,
    loading,
    error,
    chartOption,
    marketOptions,
    productOptions,
    selectedMarket,
    selectedProduct,
    filteredData,
    fetchData
  }
}
