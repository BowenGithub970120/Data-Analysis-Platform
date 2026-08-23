/**
 * ECharts 折线图 / 面积图构造器
 * ==============================
 * buildAreaChart / buildMultiLineChart / buildDualLineChart /
 * buildStackedLineChart / buildCumulativeLineChart / buildSimpleLineChart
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

// ── 1. 面积折线图 ──

export function buildAreaChart(
  data: PricePoint[],
  title?: string,
  color?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const clr = color || cssVar('--art-primary', '#5B8DEF')
  const isMultiYear = sorted.length > 24
  const xLabels = formatXAxisLabels(sorted.map((d) => d.date))
  const allDates = sorted.map((d) => d.date)
  return {
    title: buildTitle(title, meta),
    // 日度序列可达数千点，入场/高亮动画每帧重绘极重，hover 时 emphasis 过渡会在
    // 每次 mousemove 重启 → 表现为"隐藏→显示→又隐藏"的循环闪烁。高密度下动画无观感价值，关闭之。
    animation: false,
    tooltip: {
      trigger: 'axis',
      // 单系列面积图只需垂直 snap 线；cross 会额外画一条跟随鼠标 Y 的水平游标线，
      // 交互时凭空出现，造成"隐藏折线"观感，故改为 'line'（仅垂直）
      axisPointer: { type: 'line' },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        if (!p) return ''
        const rawDate = p.axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        return `<strong>${tooltipDate}</strong><br/>${p.marker} ${p.seriesName || ''}: <strong>${formatTooltipValue(p.value)}</strong>`
      }
    },
    xAxis: {
      type: 'category',
      data: xLabels,
      axisLabel: {
        rotate: xLabels.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: [
      {
        name: title || '',
        type: 'line',
        data: sorted.map((d) => d.value),
        areaStyle: { opacity: 0.15 },
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        emphasis: {
          // 高密度日度序列（6588 点）：ECharts emphasis 是独立样式层，hover 时
          // 完全替换 normal 状态。不显式设 areaStyle/lineStyle/itemStyle 会导致
          // 折线/面积回退到默认值（透明/0宽）→ "tooltip 出现时折线消失"。
          // 这里锁定 emphasis 全部样式与 normal 一致，hover 只画 tooltip + axisPointer。
          focus: 'none',
          scale: false,
          lineStyle: { width: 2, color: clr },
          areaStyle: { opacity: 0.15 },
          itemStyle: { color: clr }
        },
        lineStyle: { width: 2, color: clr },
        itemStyle: { color: clr },
        // 日度序列可达数千点，超过 ECharts 默认 progressive 阈值后会走分块渐进渲染，
        // 首帧整条线不绘制、仅 hover 局部重绘，表现为"看不到线、只有 tooltip 有值"。
        // sampling 降采样绘制（tooltip 仍按原始索引取精确值），progressive:0 强制一次性整段渲染。
        sampling: 'lttb',
        progressive: 0
      }
    ],
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 2. 多系列折线图 ──

export function buildMultiLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const allDatesRaw = Array.from(new Set(series.flatMap((s) => s.data.map((d) => d.date))))
  const allDates = allDatesRaw.sort()
  const isMultiYear = allDates.length > 24

  const seriesWithFullData = series.map((s) => {
    const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
    return {
      name: s.name,
      data: allDates.map((d) => valueMap.get(d) ?? null),
      unit: s.unit || '',
      frequency: s.frequency || ''
    }
  })

  const seriesMax = seriesWithFullData.map((s) => {
    let m = 0
    for (const v of s.data) if (typeof v === 'number' && v > m) m = v
    return m
  })
  const globalMax = Math.max(0, ...seriesMax)
  const useDualAxis =
    series.length >= 2 && globalMax > 0 && seriesMax.some((m) => m > 0 && m < globalMax / 5)
  const seriesYAxisIndex: number[] = series.map((s, i) => {
    if (s.yAxisIndex != null) return s.yAxisIndex
    if (useDualAxis && seriesMax[i] > 0 && seriesMax[i] < globalMax / 5) return 1
    return 0
  })

  function getAxisUnit(axisIndex: number): string {
    const units = new Set(
      seriesWithFullData
        .filter((_, i) => seriesYAxisIndex[i] === axisIndex)
        .map((s) => s.unit)
        .filter(Boolean)
    )
    if (units.size === 0) return ''
    if (units.size === 1) return [...units][0]
    return ''
  }

  const leftAxisUnit = getAxisUnit(0)
  const rightAxisUnit = getAxisUnit(1)

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function buildYAxis(_axisUnit: string): any {
    return {
      type: 'value',
      scale: true,
      name: undefined,
      nameTextStyle: { fontSize: 11, color: '#888' },
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    }
  }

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
        const tooltipDate = formatTooltipDate(rawDate, allDatesRaw)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: seriesWithFullData.map((s) => s.name),
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11 }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(allDates) || [],
      axisLabel: {
        rotate: allDates.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: useDualAxis
      ? [buildYAxis(leftAxisUnit), buildYAxis(rightAxisUnit)]
      : buildYAxis(leftAxisUnit),
    series: injectEmphasis(
      seriesWithFullData.map((s, i) => ({
        name: s.name,
        type: 'line' as const,
        yAxisIndex: seriesYAxisIndex[i],
        data: s.data,
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        sampling: 'lttb',
        // 显式清除 stack/areaStyle，防止从堆积图切换时 ECharts 增量合并残留
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        stack: undefined as any,
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        areaStyle: undefined as any,
        lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
        itemStyle: { color: PALETTE[i % PALETTE.length] }
      }))
    ),
    grid: isMultiYear
      ? useDualAxis
        ? { ...ZOOM_GRID, right: 60 }
        : { ...ZOOM_GRID }
      : useDualAxis
        ? { left: 60, right: 60, top: 40, bottom: 60, containLabel: true }
        : { right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDatesRaw) } : {})
  }
}

// ── 3. 双折线对比图 ──

export function buildDualLineChart(
  line1: { name: string; data: PricePoint[] },
  line2: { name: string; data: PricePoint[] },
  color1?: string,
  color2?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const isMultiYear = line1.data.length > 24
  const allDates = Array.from(
    new Set([...line1.data.map((d) => d.date), ...line2.data.map((d) => d.date)])
  )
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
    legend: { data: [line1.name, line2.name], bottom: 0, textStyle: { fontSize: 11 } },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(line1.data.map((d) => d.date)),
      axisLabel: {
        rotate: line1.data.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: injectEmphasis([
      {
        name: line1.name,
        type: 'line',
        data: line1.data.map((d) => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        sampling: 'lttb',
        lineStyle: { width: 2, color: color1 || PALETTE[0] },
        itemStyle: { color: color1 || PALETTE[0] }
      },
      {
        name: line2.name,
        type: 'line',
        data: line2.data.map((d) => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        sampling: 'lttb',
        lineStyle: { width: 2, color: color2 || PALETTE[3] },
        itemStyle: { color: color2 || PALETTE[3] }
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 4. 堆叠折线图 ──

export function buildStackedLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta,
  yMin?: number,
  yMax?: number
): EChartsCoreOption {
  const firstData = series[0]?.data || []
  const isMultiYear = firstData.length > 24
  // 占比模式：yMin 和 yMax 均传入时（如 0, 100），启用堆叠面积图
  const isPercentMode = yMin !== undefined && yMax !== undefined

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
        const tooltipDate = formatTooltipDate(
          rawDate,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          firstData.map((d: any) => d.date)
        )
        const lines = [`<strong>${tooltipDate}</strong>`]
        let total = 0
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          const v = Number(p.value)
          total += v
          lines.push(`${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(v)}</strong>`)
        }
        // 显示合计行
        lines.push('<hr style="margin:4px 0; border-color:var(--default-border)"/>')
        lines.push(
          `<span style="font-weight:600">合计: ${formatTooltipValue(total)}${isPercentMode ? '%' : ''}</span>`
        )
        return lines.join('<br/>')
      }
    },
    legend: {
      data: series.map((s) => s.name),
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11 }
    },
    xAxis: {
      type: 'category',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      data: formatXAxisLabels(firstData.map((d: any) => d.date)),
      axisLabel: {
        rotate: firstData.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: isPercentMode
      ? {
          type: 'value',
          min: yMin,
          max: yMax,
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        }
      : {
          type: 'value',
          scale: true,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          min: undefined as any,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          max: undefined as any,
          axisLabel: { formatter: (v: number) => formatAxisValue(v) }
        },
    series: injectEmphasis(
      series.map((s, i) => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const base: any = {
          name: s.name,
          type: 'line' as const,
          smooth: true,
          connectNulls: true,
          symbol: 'none',
          sampling: 'lttb',
          lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
          itemStyle: { color: PALETTE[i % PALETTE.length] },
          data: s.data.map((d) => d.value)
        }
        // 堆叠：所有模式共用 stack，面积填充根据模式调整透明度
        base.stack = 'total'
        base.areaStyle = { opacity: isPercentMode ? 0.3 : 0.5, color: PALETTE[i % PALETTE.length] }
        return base
      })
    ),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(firstData.map((d) => d.date)) } : {})
  }
}

// ── 5. 累计折线图 ──

export function buildCumulativeLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!series.length) {
    return {
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: []
    }
  }

  const allDatesSet = new Set<string>()
  for (const s of series) {
    for (const d of s.data) allDatesSet.add(d.date)
  }
  const allDates = Array.from(allDatesSet).sort()
  const isMultiYear = allDates.length > 24

  const seriesData: Array<{ name: string; cumulativeValues: number[] }> = series.map((s) => {
    const valueMap = new Map<string, number>()
    for (const d of s.data) valueMap.set(d.date, d.value)

    let runningTotal = 0
    const cumulativeValues: number[] = []
    for (const date of allDates) {
      const v = valueMap.get(date) || 0
      runningTotal += v
      cumulativeValues.push(runningTotal)
    }
    return { name: s.name, cumulativeValues }
  })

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
          lines.push(
            `${p.marker} ${p.seriesName}: <strong>${formatAxisValue(Number(p.value))}</strong>`
          )
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: seriesData.map((s) => s.name),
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
    yAxis: {
      type: 'value',
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: injectEmphasis(
      seriesData.map((s, i) => ({
        name: s.name,
        type: 'line' as const,
        data: s.cumulativeValues,
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        sampling: 'lttb',
        areaStyle: { opacity: 0.1 },
        lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
        itemStyle: { color: PALETTE[i % PALETTE.length] }
      }))
    ),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 6. 简单单系列折线图 ──

export function buildSimpleLineChart(
  data: { date: string; value: number }[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  if (!data.length)
    return { xAxis: { type: 'category', data: [] }, yAxis: { type: 'value' }, series: [] }

  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const dates = sorted.map((d) => d.date)
  const values = sorted.map((d) => d.value)
  const isMultiYear = dates.length > 24

  return {
    title: buildTitle(title, meta),
    animation: false,
    tooltip: {
      trigger: 'axis',
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const p = params[0]
        const rawDate = p.axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, dates)
        return `<strong>${tooltipDate}</strong><br/>${p.marker} <strong>${formatAxisValue(Number(p.value))}</strong>`
      }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(dates),
      axisLabel: {
        rotate: dates.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: injectEmphasis([
      {
        type: 'line',
        data: values,
        smooth: true,
        symbol: 'none',
        sampling: 'lttb',
        areaStyle: { opacity: 0.15, color: PALETTE[0] },
        lineStyle: { width: 2, color: PALETTE[0] },
        itemStyle: { color: PALETTE[0] }
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {})
  }
}
