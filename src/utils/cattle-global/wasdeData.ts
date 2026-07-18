/**
 * WASDE 数据工具函数
 *
 * 品种/指标标签映射、ECharts 颜色、数值格式化、图表 series 构建。
 */

import type { WasdeDataPoint, WasdeStockToUsePoint } from '@/types/cattle-global/wasde'
import type { EChartsCoreOption } from 'echarts/core'

// ── 品种标签 ────────────────────────────────────────────────────────────────

export const WASDE_COMMODITY_LABELS: Record<string, string> = {
  Corn: '玉米',
  Soybeans: '大豆',
  'Soybean Meal': '豆粕',
  Wheat: '小麦'
}

export const WASDE_COMMODITY_ORDER = ['Corn', 'Soybeans', 'Soybean Meal', 'Wheat'] as const

// ── 指标标签与单位 ──────────────────────────────────────────────────────────

export const WASDE_METRIC_LABELS: Record<string, string> = {
  'Area Planted': '种植面积',
  'Area Harvested': '收获面积',
  Yield: '单产',
  'Beginning Stocks': '期初库存',
  Production: '产量',
  Imports: '进口量',
  'Total Supply': '总供给',
  'Feed and Residual': '饲料与残差',
  'Food Seed & Industrial': '食品种子工业',
  'Ethanol & by-products': '乙醇与副产品',
  'Domestic Consumption': '国内消费',
  Exports: '出口量',
  'Total Use': '总使用量',
  'Ending Stocks': '期末库存',
  'Stocks to Use Ratio': '库存消费比'
}

export const WASDE_METRIC_UNITS: Record<string, string> = {
  'Area Planted': '百万英亩',
  'Area Harvested': '百万英亩',
  Yield: '蒲式耳/英亩',
  'Beginning Stocks': '百万蒲式耳',
  Production: '百万蒲式耳',
  Imports: '百万蒲式耳',
  'Total Supply': '百万蒲式耳',
  'Feed and Residual': '百万蒲式耳',
  'Food Seed & Industrial': '百万蒲式耳',
  'Ethanol & by-products': '百万蒲式耳',
  'Domestic Consumption': '百万蒲式耳',
  Exports: '百万蒲式耳',
  'Total Use': '百万蒲式耳',
  'Ending Stocks': '百万蒲式耳',
  'Stocks to Use Ratio': '%'
}

// ── ECharts 颜色 ─────────────────────────────────────────────────────────────

export const WASDE_COLORS: Record<string, string> = {
  Corn: '#f59e0b',
  Soybeans: '#10b981',
  'Soybean Meal': '#6366f1',
  Wheat: '#ef4444'
}

/** 指标默认色盘（按顺序循环） */
const METRIC_COLOR_PALETTE = [
  '#3b82f6', '#f59e0b', '#10b981', '#ef4444',
  '#8b5cf6', '#ec4899', '#06b6d4', '#84cc16',
  '#f97316', '#14b8a6', '#a855f7', '#e11d48'
]

// ── 格式化 ───────────────────────────────────────────────────────────────────

/** 格式化 WASDE 数值（百万→B, 千→K, 百分比保留1位） */
export function formatWasdeValue(value: number, metric: string): string {
  if (metric === 'Stocks to Use Ratio') return `${value.toFixed(1)}%`
  if (Math.abs(value) >= 1000) return `${(value / 1000).toFixed(1)}B`
  return value.toFixed(0)
}

// ── 图表 Option 构建 ─────────────────────────────────────────────────────────

/**
 * 构建 WASDE 供需数据多指标折线图 option
 *
 * 每个 metric 一条折线，按品种着色。
 */
export function buildWasdeChartOption(
  data: WasdeDataPoint[],
  commodity: string,
  selectedMetrics: string[]
): EChartsCoreOption | null {
  if (!data.length || !selectedMetrics.length) return null

  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const dates = [...new Set(sorted.map((d) => d.date))]

  const series = selectedMetrics.map((metric, idx) => {
    const color = METRIC_COLOR_PALETTE[idx % METRIC_COLOR_PALETTE.length]
    const values = dates.map((date) => {
      const pt = sorted.find((d) => d.date === date && d.metric === metric)
      return pt?.value ?? null
    })

    return {
      name: WASDE_METRIC_LABELS[metric] ?? metric,
      type: 'line' as const,
      data: values,
      smooth: true,
      symbol: 'none' as const,
      lineStyle: { width: 2, color },
      itemStyle: { color },
      emphasis: { focus: 'series' as const }
    }
  })

  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'var(--default-box-color, #fff)',
      borderColor: 'var(--art-gray-300, #e6eaeb)',
      textStyle: { color: 'var(--text-primary, #323251)', fontSize: 12 },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const raw = params[0].axisValue
        const parts = (raw || '').split('-')
        const label = parts.length === 3 ? `${parts[0]}年${parts[1]}月` : raw
        let html = `<strong>${label}</strong><br/>`
        for (const item of params) {
          html += `<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${item.color};margin-right:4px;"></span>`
          html += `${item.seriesName}: ${item.value != null ? item.value.toLocaleString() : '-'}<br/>`
        }
        return html
      }
    },
    legend: {
      bottom: 34,
      type: 'scroll',
      icon: 'roundRect',
      itemWidth: 12,
      itemHeight: 8,
      itemGap: 12,
      textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
    },
    grid: { left: 60, right: 24, top: 32, bottom: 72 },
    xAxis: {
      type: 'category',
      data: dates,
      boundaryGap: false,
      axisLabel: {
        fontSize: 10,
        color: 'var(--text-secondary, #7987a1)',
        rotate: dates.length > 30 ? 45 : 0,
        interval: Math.max(1, Math.floor(dates.length / 16)),
        formatter: (value: string) => {
          const parts = value.split('-')
          return parts.length === 3 ? `${parts[0].slice(2)}-${parts[1]}` : value
        }
      },
      axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
      splitLine: { show: false }
    },
    yAxis: {
      type: 'value',
      name: WASDE_METRIC_UNITS[selectedMetrics[0]] ?? '',
      nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
      axisLabel: {
        fontSize: 11,
        color: 'var(--text-secondary, #7987a1)',
        formatter: (value: number) => formatWasdeValue(value, selectedMetrics[0])
      },
      axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
      splitLine: { lineStyle: { color: 'var(--art-gray-100, #f0f2f5)', type: 'dashed' } }
    },
    dataZoom: [
      { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ],
    series
  } as EChartsCoreOption
}

/**
 * 构建库存消费比 chart option
 *
 * 折线图 + 10% 警戒线。
 */
export function buildStockToUseOption(
  data: WasdeStockToUsePoint[],
  commodity: string
): EChartsCoreOption | null {
  if (!data.length) return null

  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const dates = sorted.map((d) => d.date)
  const ratios = sorted.map((d) => d.ratio)
  const color = WASDE_COLORS[commodity] ?? '#3b82f6'

  return {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'var(--default-box-color, #fff)',
      borderColor: 'var(--art-gray-300, #e6eaeb)',
      textStyle: { color: 'var(--text-primary, #323251)', fontSize: 12 },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const raw = params[0].axisValue
        const parts = (raw || '').split('-')
        const label = parts.length === 3 ? `${parts[0]}年${parts[1]}月` : raw
        const ratio = params[0].value
        const ratioStr = ratio != null ? `${ratio.toFixed(1)}%` : '-'
        const status = ratio != null && ratio < 10 ? '⚠️ 供应紧张' : ratio != null && ratio < 15 ? '⚡ 偏紧' : '✅ 宽松'
        return `<strong>${label}</strong><br/>库存消费比: ${ratioStr} ${status}`
      }
    },
    legend: { bottom: 34, icon: 'roundRect', itemWidth: 12, itemHeight: 8, textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' } },
    grid: { left: 60, right: 24, top: 32, bottom: 72 },
    xAxis: {
      type: 'category',
      data: dates,
      boundaryGap: false,
      axisLabel: {
        fontSize: 10,
        color: 'var(--text-secondary, #7987a1)',
        rotate: dates.length > 30 ? 45 : 0,
        interval: Math.max(1, Math.floor(dates.length / 16)),
        formatter: (value: string) => {
          const parts = value.split('-')
          return parts.length === 3 ? `${parts[0].slice(2)}-${parts[1]}` : value
        }
      },
      axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
      splitLine: { show: false }
    },
    yAxis: {
      type: 'value',
      name: '%',
      nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
      axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)', formatter: '{value}%' },
      axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
      splitLine: { lineStyle: { color: 'var(--art-gray-100, #f0f2f5)', type: 'dashed' } }
    },
    dataZoom: [
      { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ],
    series: [
      {
        name: '库存消费比',
        type: 'line',
        data: ratios,
        smooth: true,
        symbol: 'circle',
        symbolSize: 4,
        lineStyle: { width: 2, color },
        itemStyle: { color },
        areaStyle: {
          color: {
            type: 'linear',
            x: 0, y: 0, x2: 0, y2: 1,
            colorStops: [
              { offset: 0, color: `${color}33` },
              { offset: 1, color: `${color}05` }
            ]
          }
        },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { type: 'dashed', color: '#ef4444', width: 1 },
          label: { formatter: '10% 警戒线', fontSize: 10, color: '#ef4444' },
          data: [{ yAxis: 10 }]
        }
      }
    ]
  } as EChartsCoreOption
}
