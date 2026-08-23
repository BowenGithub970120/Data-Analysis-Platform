/**
 * useFeedPrice — 饲料原料价格 Composable
 *
 * 管理玉米期货 + 豆粕期货走势图。
 */

import { ref, computed, shallowRef } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { getTableData } from '@/api/market/industry-data'

/** 饲料价格数据行 */
export interface FeedPriceRow {
  date?: string
  close?: number
  open?: number
  high?: number
  low?: number
  volume?: number
  price?: number
  [key: string]: unknown
}

export interface FeedPriceData {
  corn: FeedPriceRow[]
  soybean: FeedPriceRow[]
}

const COLORS = {
  corn: '#f59e0b', // 橙 — 玉米
  soybean: '#8b5cf6' // 紫 — 豆粕
}

export function useFeedPrice() {
  // ── 状态 ──
  const loading = ref(false)
  const error = ref<string>()
  const rawData = shallowRef<FeedPriceData>({ corn: [], soybean: [] })

  // ── 玉米期货走势图 ──

  const cornChartOption = computed<EChartsCoreOption>(() => {
    const data = rawData.value.corn
    if (!data.length) return {}

    const sorted = [...data].sort((a, b) => (a.date ?? '').localeCompare(b.date ?? ''))
    const xData = sorted.map((r) => r.date ?? '')
    const closeData = sorted.map((r) => r.close ?? r.price ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' }
      },
      legend: {
        data: ['玉米期货收盘价'],
        textStyle: { color: 'var(--text-secondary, #666)' }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: {
        type: 'category',
        data: xData,
        axisLabel: {
          color: 'var(--text-muted, #999)',
          rotate: xData.length > 30 ? 45 : 0
        }
      },
      yAxis: {
        type: 'value',
        name: '元/吨',
        axisLabel: { color: 'var(--text-muted, #999)' }
      },
      series: [
        {
          name: '玉米期货收盘价',
          type: 'line',
          data: closeData,
          itemStyle: { color: COLORS.corn },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(245, 158, 11, 0.25)' },
                { offset: 1, color: 'rgba(245, 158, 11, 0.02)' }
              ]
            }
          },
          smooth: true,
          symbol: 'none'
        }
      ]
    }
  })

  // ── 豆粕期货走势图 ──

  const soybeanChartOption = computed<EChartsCoreOption>(() => {
    const data = rawData.value.soybean
    if (!data.length) return {}

    const sorted = [...data].sort((a, b) => (a.date ?? '').localeCompare(b.date ?? ''))
    const xData = sorted.map((r) => r.date ?? '')
    const closeData = sorted.map((r) => r.close ?? r.price ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' }
      },
      legend: {
        data: ['豆粕期货收盘价'],
        textStyle: { color: 'var(--text-secondary, #666)' }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: {
        type: 'category',
        data: xData,
        axisLabel: {
          color: 'var(--text-muted, #999)',
          rotate: xData.length > 30 ? 45 : 0
        }
      },
      yAxis: {
        type: 'value',
        name: '元/吨',
        axisLabel: { color: 'var(--text-muted, #999)' }
      },
      series: [
        {
          name: '豆粕期货收盘价',
          type: 'line',
          data: closeData,
          itemStyle: { color: COLORS.soybean },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(139, 92, 246, 0.25)' },
                { offset: 1, color: 'rgba(139, 92, 246, 0.02)' }
              ]
            }
          },
          smooth: true,
          symbol: 'none'
        }
      ]
    }
  })

  // ── 数据获取 ──

  async function fetchAll(): Promise<void> {
    loading.value = true
    error.value = undefined

    try {
      const [cornRes, soybeanRes] = await Promise.all([
        getTableData('feed_prices', 'corn_futures', { page_size: 500 }),
        getTableData('feed_prices', 'soybean_meal_futures', { page_size: 500 })
      ])

      rawData.value = {
        corn: cornRes.rows as FeedPriceRow[],
        soybean: soybeanRes.rows as FeedPriceRow[]
      }
    } catch (err: unknown) {
      error.value = (err instanceof Error ? err.message : '数据加载失败') as string
    } finally {
      loading.value = false
    }
  }

  return {
    cornData: computed(() => rawData.value.corn),
    soybeanData: computed(() => rawData.value.soybean),
    loading,
    error,
    cornChartOption,
    soybeanChartOption,
    fetchAll
  }
}
