/**
 * ECharts 双Y轴图表构造器
 * =========================
 * buildDualAxisChart / buildDualAxisLineChart / buildDualAxisMultiLineChart
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, PricePoint, PriceSeries } from '@/types/cattle-global'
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

// ── 1. 双Y轴混合图（柱状+折线） ──

export function buildDualAxisChart(
  barData: PricePoint[],
  lineData: PricePoint[],
  barName: string,
  lineName: string,
  barColor?: string,
  lineColor?: string,
  barUnit?: string,
  lineUnit?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const sortedBar = [...barData].sort((a, b) => a.date.localeCompare(b.date))
  const sortedLine = [...lineData].sort((a, b) => a.date.localeCompare(b.date))
  const allDates = Array.from(
    new Set([...sortedBar.map((d) => d.date), ...sortedLine.map((d) => d.date)])
  ).sort()

  // 用 Map 按日期查找值，缺失日期填 null，确保柱状和折线按日期正确对齐
  const barValueMap = new Map(sortedBar.map((d) => [d.date, d.value]))
  const lineValueMap = new Map(sortedLine.map((d) => [d.date, d.value]))
  const barValues = allDates.map((d) => barValueMap.get(d) ?? null)
  const lineValues = allDates.map((d) => lineValueMap.get(d) ?? null)

  const isMultiYear = allDates.length > 24

  const barAxisName = barUnit ? `${barName}（${barUnit}）` : barName
  const lineAxisName = lineUnit ? `${lineName}（${lineUnit}）` : lineName

  return {
    title: buildTitle(undefined, meta),
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: [barName, lineName],
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(allDates),
      axisLabel: {
        rotate: allDates.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: [
      {
        type: 'value',
        name: barAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      },
      {
        type: 'value',
        name: lineAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      }
    ],
    series: injectEmphasis([
      {
        name: barName,
        type: 'bar',
        data: barValues,
        itemStyle: { color: barColor || cssVar('--art-primary-light', '#93c5fd') }
      },
      {
        name: lineName,
        type: 'line',
        yAxisIndex: 1,
        data: lineValues,
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        sampling: 'lttb',
        lineStyle: { width: 2, color: lineColor || cssVar('--art-error', '#ef4444') },
        itemStyle: { color: lineColor || cssVar('--art-error', '#ef4444') }
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 2. 双Y轴双折线图（CEPEA+IPEA 双折线） ──

export function buildDualAxisLineChart(
  leftData: PricePoint[],
  rightData: PricePoint[],
  leftName: string,
  rightName: string,
  leftColor?: string,
  rightColor?: string,
  leftUnit?: string,
  rightUnit?: string,
  _meta?: ChartMeta
): EChartsCoreOption {
  const sortedLeft = [...leftData].sort((a, b) => a.date.localeCompare(b.date))
  const sortedRight = [...rightData].sort((a, b) => a.date.localeCompare(b.date))

  // 创建统一日期轴，确保左右系列按日期正确对齐（而非按索引错位）
  const allDatesSet = new Set<string>()
  for (const d of sortedLeft) allDatesSet.add(d.date)
  for (const d of sortedRight) allDatesSet.add(d.date)
  const allDates = [...allDatesSet].sort()

  // 用 Map 按日期查找值，缺失日期填 null
  const leftValueMap = new Map(sortedLeft.map((d) => [d.date, d.value]))
  const rightValueMap = new Map(sortedRight.map((d) => [d.date, d.value]))
  const leftValues = allDates.map((d) => leftValueMap.get(d) ?? null)
  const rightValues = allDates.map((d) => rightValueMap.get(d) ?? null)

  const isMultiYear = allDates.length > 24

  const leftAxisName = leftUnit ? `${leftName}（${leftUnit}）` : leftName
  const rightAxisName = rightUnit ? `${rightName}（${rightUnit}）` : rightName

  return {
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: [leftName, rightName],
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(allDates),
      axisLabel: {
        rotate: allDates.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: [
      {
        type: 'value',
        name: leftAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      },
      {
        type: 'value',
        name: rightAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      }
    ],
    series: injectEmphasis([
      {
        name: leftName,
        type: 'line',
        data: leftValues,
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        sampling: 'lttb',
        lineStyle: { width: 2, color: leftColor || cssVar('--art-primary', '#5B8DEF') },
        itemStyle: { color: leftColor || cssVar('--art-primary', '#5B8DEF') }
      },
      {
        name: rightName,
        type: 'line',
        yAxisIndex: 1,
        data: rightValues,
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        sampling: 'lttb',
        lineStyle: { width: 2, color: rightColor || cssVar('--art-error', '#ef4444') },
        itemStyle: { color: rightColor || cssVar('--art-error', '#ef4444') }
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 3. 双Y轴多系列折线图（左轴多系列BRL + 右轴多系列USD） ──

export function buildDualAxisMultiLineChart(
  leftSeries: PriceSeries[],
  rightSeries: PriceSeries[],
  title?: string,
  meta?: ChartMeta,
  leftUnit?: string,
  rightUnit?: string
): EChartsCoreOption {
  const allDatesSet = new Set<string>()
  for (const s of [...leftSeries, ...rightSeries]) {
    for (const d of s.data) allDatesSet.add(d.date)
  }
  const allDates = [...allDatesSet].sort()
  const isMultiYear = allDates.length > 24

  const leftChartSeries = leftSeries.map((s, i) => {
    const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
    return {
      name: s.name,
      type: 'line' as const,
      yAxisIndex: 0,
      data: allDates.map((d) => valueMap.get(d) ?? null),
      smooth: true,
      showSymbol: false,
      connectNulls: false,
      lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
      itemStyle: { color: PALETTE[i % PALETTE.length] }
    }
  })

  const rightChartSeries = rightSeries.map((s, i) => {
    const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
    return {
      name: `${s.name} (USD)`,
      type: 'line' as const,
      yAxisIndex: 1,
      data: allDates.map((d) => valueMap.get(d) ?? null),
      smooth: true,
      showSymbol: false,
      connectNulls: false,
      lineStyle: {
        width: 1.5,
        color: PALETTE[(leftSeries.length + i) % PALETTE.length],
        type: 'dashed' as const
      },
      itemStyle: { color: PALETTE[(leftSeries.length + i) % PALETTE.length] }
    }
  })

  const allLegendData = [
    ...leftChartSeries.map((s) => s.name),
    ...rightChartSeries.map((s) => s.name)
  ]

  const leftAxisName = leftUnit ? `BRL价格（${leftUnit}）` : 'BRL价格'
  const rightAxisName = rightUnit ? `USD价格（${rightUnit}）` : 'USD价格'

  return {
    title: buildTitle(title, meta),
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: allLegendData,
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(allDates),
      axisLabel: {
        rotate: allDates.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: [
      {
        type: 'value',
        name: leftAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      },
      {
        type: 'value',
        name: rightAxisName,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      }
    ],
    series: injectEmphasis(
      [...leftChartSeries, ...rightChartSeries].map((s) => ({
        ...s,
        sampling: 'lttb' as const
      }))
    ),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}
