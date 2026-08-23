/**
 * ECharts 柱状图构造器
 * =====================
 * buildStackedBarChart / buildDivergingBarChart / buildGlobalBarOption /
 * buildSignedBarChart / buildBarChart / buildGroupedBarChart
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, ProductionStackItem, NetTradeItem } from '@/types/cattle-global'
import {
  PALETTE,
  ZOOM_GRID,
  injectEmphasis,
  createDataZoom,
  cssVar,
  formatAxisValue,
  formatTooltipValue,
  formatXAxisLabels,
  formatTooltipDate,
  buildTitle,
  climateXAxisFormatter
} from './common'

// ── 1. 堆叠柱状图 ──

export function buildStackedBarChart(
  data: ProductionStackItem[],
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const categorySet = new Set<string>()
  sorted.forEach((d) => Object.keys(d.categories).forEach((k) => categorySet.add(k)))
  const categories = Array.from(categorySet)
  const isMultiYear = sorted.length > 24
  const allDates = sorted.map((d) => d.date)

  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        const lines = [`<strong>${tooltipDate}</strong>`]
        let total = 0
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          const v = Number(p.value)
          total += v
          lines.push(`${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(v)}</strong>`)
        }
        lines.push('<hr style="margin:4px 0; border-color:var(--default-border)"/>')
        lines.push(`<span style="font-weight:600">累计值: ${formatTooltipValue(total)}</span>`)
        return lines.join('<br/>')
      }
    },
    legend: { data: categories, bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(sorted.map((d) => d.date)),
      axisLabel: { rotate: sorted.length > 30 ? 45 : 0 }
    },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: injectEmphasis(
      categories.map((cat, i) => ({
        name: cat,
        type: 'bar' as const,
        stack: 'total',
        data: sorted.map((d) => d.categories[cat] || 0),
        itemStyle: { color: PALETTE[i % PALETTE.length] }
      }))
    ),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 2. 正负柱状图（贸易-进出口平衡） ──

export function buildDivergingBarChart(data: NetTradeItem[], meta?: ChartMeta): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const allDates = sorted.map((d) => d.date)
  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        if (!p) return ''
        const rawDate = p.name ?? p.axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        return `<strong>${tooltipDate}</strong><br/><strong>${formatTooltipValue(p.value)}</strong>`
      }
    },
    xAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    yAxis: { type: 'category', data: formatXAxisLabels(allDates), inverse: true },
    series: injectEmphasis([
      {
        type: 'bar',
        data: sorted.map((d) => ({
          value: d.netExport,
          itemStyle: {
            color:
              d.netExport >= 0
                ? cssVar('--art-error', '#ef4444')
                : cssVar('--art-success', '#22c55e')
          }
        })),
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        label: { show: true, position: 'right', formatter: (p: any) => formatAxisValue(p.value) }
      }
    ]),
    grid: { left: 80, right: 40, top: 20, bottom: 20 }
  }
}

// ── 3. 全球对比柱状图（横向条形图） ──

export function buildGlobalBarOption(
  data: { country: string; value: number }[],
  highlightKey?: string | null,
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.value - b.value)

  let highlightName: string | null = null
  if (highlightKey) {
    if (highlightKey === 'max') {
      const maxItem = [...data].sort((a, b) => b.value - a.value)[0]
      if (maxItem) highlightName = maxItem.country
    } else if (highlightKey === 'total' || highlightKey === 'countries') {
      highlightName = null
    } else {
      highlightName = data.find((d) => d.country === highlightKey)?.country ?? null
    }
  }

  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        return `${p.name}<br/>${p.marker} ${formatAxisValue(p.value)}`
      }
    },
    grid: { left: '3%', right: '8%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    yAxis: {
      type: 'category',
      data: sorted.map((d) => d.country),
      axisLabel: {
        fontWeight: (name: string) => {
          if (highlightName && name === highlightName) return 'bold'
          return 'normal'
        }
      }
    },
    series: injectEmphasis([
      {
        type: 'bar',
        data: sorted.map((d) => ({
          value: d.value,
          itemStyle: {
            color:
              highlightName && d.country === highlightName
                ? cssVar('--art-primary', '#5B8DEF')
                : cssVar('--art-primary-light', '#8db3f0'),
            borderRadius: [0, 4, 4, 0]
          }
        })),
        label: {
          show: true,
          position: 'right',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
          formatter: (p: any) => formatAxisValue(p.value)
        }
      }
    ])
  }
}

// ── 4. 正负分色柱状图（气候用） ──

export function buildSignedBarChart(
  data: { date: string; value: number }[],
  options?: {
    title?: string
    meta?: ChartMeta
    positiveColor?: string
    negativeColor?: string
    threshold?: number
    yAxisLabel?: string
  }
): EChartsCoreOption {
  const {
    title,
    meta,
    positiveColor = cssVar('--art-error', '#ef4444'),
    negativeColor = cssVar('--art-success', '#22c55e'),
    threshold,
    yAxisLabel
  } = options ?? {}
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const isMultiYear = sorted.length > 24
  const allDates = sorted.map((d) => d.date)
  const markLines: Record<string, unknown>[] = []
  if (threshold != null && threshold > 0) {
    markLines.push({
      yAxis: threshold,
      lineStyle: { color: positiveColor, type: 'dashed', opacity: 0.5 },
      label: { formatter: `+${threshold}` }
    })
    markLines.push({
      yAxis: -threshold,
      lineStyle: { color: negativeColor, type: 'dashed', opacity: 0.5 },
      label: { formatter: `-${threshold}` }
    })
  }
  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        if (!p) return ''
        return `<strong>${formatTooltipDate(p.axisValue ?? '', allDates)}</strong><br/>${p.marker} 数值: <strong>${formatTooltipValue(p.value)}</strong>`
      }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(allDates),
      axisLabel: {
        rotate: sorted.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: {
      type: 'value',
      name: yAxisLabel,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: injectEmphasis([
      {
        type: 'bar',
        data: sorted.map((d) => ({
          value: d.value,
          itemStyle: {
            color: d.value >= 0 ? positiveColor : negativeColor,
            borderRadius: d.value >= 0 ? [2, 2, 0, 0] : [0, 0, 2, 2]
          }
        })),
        markLine: markLines.length ? { symbol: 'none', data: markLines, silent: true } : undefined
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 50, bottom: 40, containLabel: true },
    ...(isMultiYear
      ? { dataZoom: createDataZoom(sorted.map((d: { date: string }) => d.date)) }
      : {})
  }
}

// ── 5. 横向柱状图 (Bar chart) ──

export function buildBarChart(
  categories: string[],
  values: number[],
  title?: string,
  unit?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!categories.length)
    return { xAxis: { type: 'category', data: [] }, yAxis: { type: 'value' }, series: [] }

  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const p = params[0]
        return `<strong>${p.name}</strong><br/>${p.marker} <strong>${formatAxisValue(Number(p.value))}</strong> ${unit || ''}`
      }
    },
    xAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    yAxis: {
      type: 'category',
      data: categories,
      inverse: true,
      axisLabel: { width: 120, overflow: 'truncate' }
    },
    series: injectEmphasis([
      {
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: { color: PALETTE[i % PALETTE.length] }
        })),
        barMaxWidth: 24
      }
    ]),
    grid: { left: 130, right: 30, top: 20, bottom: 20, containLabel: true }
  }
}

// ── 6. 分组柱状图 (Grouped Bar chart) ──

export function buildGroupedBarChart(
  categories: string[],
  groups: { name: string; data: number[] }[],
  title?: string,
  unit?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!categories.length || !groups.length)
    return { xAxis: { type: 'category', data: [] }, yAxis: { type: 'value' }, series: [] }

  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    legend: {
      data: groups.map((g) => g.name),
      bottom: 0,
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: categories,
      axisLabel: { rotate: 30, width: 100, overflow: 'truncate' }
    },
    yAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: injectEmphasis(
      groups.map((g, i) => ({
        name: g.name,
        type: 'bar' as const,
        data: g.data,
        itemStyle: { color: PALETTE[i % PALETTE.length] },
        barMaxWidth: 32
      }))
    ),
    grid: { left: 60, right: 20, top: 20, bottom: 60, containLabel: true }
  }
}
