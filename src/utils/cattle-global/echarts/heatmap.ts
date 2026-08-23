/**
 * ECharts 热力图构造器
 * ======================
 * buildCalendarHeatmap / buildMonthlyHeatmap / buildLongitudeTimeHeatmap
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, CalendarHeatmapPoint } from '@/types/cattle-global'
import { formatTooltipValue, buildTitle, climateXAxisFormatter } from './common'
import { formatTooltipDate as formatTooltipDateZh } from '../date-format'

// ── 1. 日历热力图 ──

export function buildCalendarHeatmap(
  data: CalendarHeatmapPoint[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const years = [...new Set(data.map((d) => d.date.substring(0, 4)))].sort()
  const heatData = data.map((d) => [d.date, d.value])
  const unit = meta?.unit || ''

  return {
    title: buildTitle(title, meta),
    tooltip: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!params || !params.data) return ''
        const [date, value] = params.data
        return `<strong>${formatTooltipDateZh(String(date))}</strong><br/>价格: <strong>${formatTooltipValue(value)}${unit ? ' ' + unit : ''}</strong>`
      }
    },
    visualMap: {
      min: Math.min(...data.map((d) => d.value)),
      max: Math.max(...data.map((d) => d.value)),
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      calculable: true,
      inRange: { color: ['#93c5fd', '#fbbf24', '#ef4444'] }
    },
    calendar: {
      range: years.length > 0 ? [years[0], years[years.length - 1]] : ['2000', '2030'],
      cellSize: ['auto', 16],
      yearLabel: { show: true },
      dayLabel: { show: true, firstDay: 1 },
      monthLabel: { show: true }
    },
    series: [
      {
        type: 'heatmap',
        coordinateSystem: 'calendar',
        data: heatData
      }
    ]
  }
}

// ── 2. 月度热力图 ──

export function buildMonthlyHeatmap(
  data: CalendarHeatmapPoint[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const yearMonthMap = new Map<string, number>()
  for (const d of data) {
    const year = d.date.substring(0, 4)
    const month = d.date.substring(5, 7)
    if (year && month) {
      yearMonthMap.set(`${year}-${month}`, d.value)
    }
  }

  const years = [...new Set(data.map((d) => d.date.substring(0, 4)))].sort()
  const months = [
    '1月',
    '2月',
    '3月',
    '4月',
    '5月',
    '6月',
    '7月',
    '8月',
    '9月',
    '10月',
    '11月',
    '12月'
  ]

  const heatData: [number, number, number][] = []
  for (let yi = 0; yi < years.length; yi++) {
    for (let mi = 0; mi < 12; mi++) {
      const monthStr = String(mi + 1).padStart(2, '0')
      const key = `${years[yi]}-${monthStr}`
      const val = yearMonthMap.get(key)
      if (val != null) {
        heatData.push([yi, mi, val])
      }
    }
  }

  const values = heatData.map((d) => d[2])
  const minVal = values.length ? Math.min(...values) : 0
  const maxVal = values.length ? Math.max(...values) : 1

  return {
    title: buildTitle(title, meta),
    tooltip: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!params || !params.data) return ''
        const [yi, mi, val] = params.data
        return `${years[yi]}年 ${months[mi]}<br/>值: <strong>${formatTooltipValue(val)}</strong>`
      }
    },
    grid: { top: 50, right: 20, bottom: 80, left: 60, containLabel: true },
    xAxis: {
      type: 'category',
      data: years,
      axisLabel: { rotate: years.length > 10 ? 45 : 0 },
      splitArea: { show: true }
    },
    yAxis: {
      type: 'category',
      data: months,
      splitArea: { show: true }
    },
    visualMap: {
      min: minVal,
      max: maxVal,
      orient: 'horizontal',
      left: 'center',
      bottom: 10,
      calculable: true
    },
    series: [
      {
        type: 'heatmap',
        data: heatData,
        label: { show: false },
        emphasis: {
          itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' }
        }
      }
    ]
  }
}

// ── 3. 经度×时间热力图 ──

export function buildLongitudeTimeHeatmap(
  data: { date: string; axis: string; value: number }[],
  options?: { title?: string; meta?: ChartMeta }
): EChartsCoreOption {
  const { title, meta } = options ?? {}
  if (!data.length) {
    return { title: buildTitle(title, meta) }
  }
  const dateSet = new Set<string>()
  const axisSet = new Set<string>()
  for (const d of data) {
    dateSet.add(d.date)
    axisSet.add(d.axis)
  }
  const dates = [...dateSet].sort()
  const axes = [...axisSet].sort((a, b) => {
    const na = parseFloat(a)
    const nb = parseFloat(b)
    return na - nb
  })
  const dateIdx = new Map(dates.map((d, i) => [d, i]))
  const axisIdx = new Map(axes.map((a, i) => [a, i]))
  const heatData: [number, number, number][] = []
  let min = Infinity
  let max = -Infinity
  for (const d of data) {
    const xi = dateIdx.get(d.date)
    const yi = axisIdx.get(d.axis)
    if (xi == null || yi == null || d.value == null) continue
    heatData.push([xi, yi, d.value])
    if (d.value < min) min = d.value
    if (d.value > max) max = d.value
  }
  if (!isFinite(min)) min = 0
  if (!isFinite(max)) max = 1
  return {
    title: buildTitle(title, meta),
    tooltip: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!params || !params.data) return ''
        const [xi, yi, v] = params.data
        return `<strong>${formatTooltipDateZh(dates[xi])} · ${axes[yi]}</strong><br/>速度势: <strong>${formatTooltipValue(v)}</strong>`
      }
    },
    grid: { top: 50, right: 20, bottom: 80, left: 70, containLabel: true },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        rotate: dates.length > 30 ? 45 : 0,
        interval: Math.max(0, Math.floor(dates.length / 12) - 1),
        formatter: climateXAxisFormatter
      },
      splitArea: { show: true }
    },
    yAxis: {
      type: 'category',
      data: axes,
      splitArea: { show: true }
    },
    visualMap: {
      min,
      max,
      orient: 'horizontal',
      left: 'center',
      bottom: 10,
      calculable: true,
      inRange: { color: ['#1e3a8a', '#3b82f6', '#fbbf24', '#ef4444'] }
    },
    series: [
      {
        type: 'heatmap',
        data: heatData,
        emphasis: { itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' } }
      }
    ],
    ...(dates.length > 36
      ? { dataZoom: [{ type: 'slider', xAxisIndex: 0, start: 0, end: 100 }] }
      : {})
  }
}
