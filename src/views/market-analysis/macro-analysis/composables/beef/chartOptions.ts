/**
 * ECharts 图表配置生成器（主题、空图、基座）
 * 完全继承 CPI 折线图的样式基准。
 */
import type { EChartsCoreOption } from 'echarts'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'

// ==================== Theme helpers ====================

export function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

// ==================== 类型定义 ====================

export interface ImportTimeSeries {
  name: string
  dates: string[]
  values: (number | null)[]
}

export interface SeriesConfig {
  name: string
  data: (number | null)[]
  color?: string
  lineStyle?: 'solid' | 'dashed'
  yAxisIndex?: number
  lineWidth?: number
  stack?: string
  areaStyle?: boolean
}

/** createBaseOption 的覆写项（仅声明实际使用到的字段） */
export interface BaseOptionOverrides {
  subtitle?: string
  yAxisName?: string
  /** 双 Y 轴配置（内部扩展，暂无调用方） */
  _dualYAxis?: { names: string[] }
}

// ==================== 数据辅助 ====================

export function extractSeries(
  pivotRows: Record<string, unknown>[],
  fieldName: string
): ImportTimeSeries {
  const dates: string[] = []
  const values: (number | null)[] = []
  for (const row of pivotRows) {
    const month = (row.month ??
      row.date ??
      row.period ??
      row.time ??
      (Object.keys(row).find(
        (k) =>
          k.toLowerCase().includes('month') ||
          k.toLowerCase().includes('date') ||
          k.toLowerCase().includes('period')
      )
        ? row[
            Object.keys(row).find(
              (k) =>
                k.toLowerCase().includes('month') ||
                k.toLowerCase().includes('date') ||
                k.toLowerCase().includes('period')
            )!
          ]
        : '')) as string
    const val = row[fieldName]
    dates.push(String(month ?? ''))
    values.push(val != null && val !== '' && !isNaN(Number(val)) ? Number(val) : null)
  }
  return { name: fieldName, dates, values }
}

/** 提取所有非元数据字段为时间序列 */
export function extractAllSeries(pivotRows: Record<string, unknown>[]): ImportTimeSeries[] {
  if (!pivotRows.length) return []

  const allKeys = new Set<string>()
  for (const row of pivotRows) {
    Object.keys(row).forEach((k) => allKeys.add(k))
  }

  const metaKeys = new Set([
    'month',
    'date',
    'period',
    'time',
    'sheet_name',
    'id',
    '_id',
    'frequency',
    'unit',
    'index',
    '__v',
    '_row_id'
  ])

  const dataKeys = Array.from(allKeys).filter((k) => {
    if (metaKeys.has(k)) return false
    const lk = k.toLowerCase()
    if (lk.includes('_id') || lk === 'id') return false
    return true
  })

  return dataKeys
    .map((k) => extractSeries(pivotRows, k))
    .filter((s) => s.values.some((v) => v !== null))
}

export function getUnifiedDates(seriesList: ImportTimeSeries[]): string[] {
  const dateSet = new Set<string>()
  for (const s of seriesList)
    s.dates.forEach((d) => {
      if (d) dateSet.add(d)
    })
  const arr = Array.from(dateSet).sort()
  return arr.length ? arr : ['']
}

export function alignToDates(series: ImportTimeSeries, dates: string[]): (number | null)[] {
  const map = new Map<string, number | null>()
  series.dates.forEach((d, i) => map.set(d, series.values[i] ?? null))
  return dates.map((d) => map.get(d) ?? null)
}

// ==================== ECharts 配置生成 ====================

export function createBaseOption(
  title: string,
  dates: string[],
  seriesList: SeriesConfig[],
  overrides: BaseOptionOverrides = {}
): EChartsCoreOption {
  const cpiStore = useMacroAnalysisStore()
  // 按 cpiStore 的数据周期裁剪
  const dateStart = cpiStore.displayDateStart || ''
  const dateEnd = cpiStore.displayDateEnd || ''
  const keptIndices: number[] = dates
    .map((d, i) => ({ d, i }))
    .filter(({ d }) => (!dateStart || d >= dateStart) && (!dateEnd || d <= dateEnd))
    .map(({ i }) => i)
  if (!keptIndices.length) {
    return getEmptyChartOption(title)
  }
  dates = keptIndices.map((i) => dates[i])
  seriesList = seriesList.map((s) => ({
    ...s,
    data: keptIndices.map((i) => s.data[i] ?? null)
  }))

  const dualYAxis = overrides._dualYAxis as { names: string[] } | undefined
  const hasDualY = !!dualYAxis
  const yAxisConfig: Record<string, unknown>[] = hasDualY
    ? [
        {
          type: 'value',
          name: dualYAxis!.names[0] || '',
          axisLabel: { formatter: (val: number) => val.toFixed(2) }
        },
        {
          type: 'value',
          name: dualYAxis!.names[1] || '',
          axisLabel: { formatter: (val: number) => val.toFixed(2) }
        }
      ]
    : [
        {
          type: 'value',
          name: overrides.yAxisName || '',
          axisLabel: { formatter: (val: number) => val.toFixed(2) }
        }
      ]

  const subtitle = overrides.subtitle as string | undefined
  const headers: EChartsCoreOption['title'] = subtitle
    ? [
        {
          text: title,
          left: 'center',
          top: 4,
          textStyle: {
            fontSize: 14,
            fontWeight: 600,
            color: cssVar('--el-text-color-primary', '#303133')
          }
        },
        {
          text: subtitle,
          left: 'center',
          top: 24,
          textStyle: {
            fontSize: 11,
            fontWeight: 400,
            color: cssVar('--el-text-color-secondary', '#909399')
          }
        }
      ]
    : {
        text: title,
        left: 'center',
        top: 8,
        textStyle: {
          fontSize: 14,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        }
      }

  const gridTop = subtitle ? 48 : 36

  const isStacked = seriesList.some((s) => s.stack)

  const baseOption: EChartsCoreOption = {
    title: headers,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: Record<string, unknown>) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        let total = 0
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          const v = Number(p.value)
          total += v
          lines.push(`${p.marker} ${p.seriesName}: <strong>${v.toFixed(2)}</strong>`)
        }
        if (isStacked && params.some((p: Record<string, unknown>) => p.value != null)) {
          lines.push('<hr style="margin:4px 0; border-color:#dcdfe6"/>')
          lines.push(`<span style="font-weight:600">累计值: ${total.toFixed(2)}</span>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      data: seriesList.map((s) => s.name),
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11 }
    },
    grid: { left: '3%', right: '4%', bottom: 70, top: gridTop, containLabel: true },
    xAxis: { type: 'category', data: dates, boundaryGap: false },
    yAxis: yAxisConfig,
    dataZoom: [
      { type: 'slider', start: 0, end: 100, bottom: 36, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ],
    series: seriesList.map((s) => ({
      name: s.name,
      type: 'line',
      data: s.data,
      smooth: true,
      connectNulls: true,
      yAxisIndex: s.yAxisIndex ?? 0,
      stack: s.stack,
      areaStyle: s.areaStyle ? {} : undefined,
      lineStyle: {
        color: s.color,
        width: s.lineWidth ?? 1.5,
        type: s.lineStyle === 'dashed' ? 'dashed' : 'solid'
      },
      itemStyle: { color: s.color },
      symbol: 'none'
    }))
  }
  return baseOption
}

export function getEmptyChartOption(title: string): EChartsCoreOption {
  return {
    title: {
      text: title,
      left: 'center',
      top: 8,
      textStyle: {
        fontSize: 14,
        fontWeight: 600,
        color: cssVar('--el-text-color-primary', '#303133')
      }
    },
    xAxis: { type: 'category', data: [] },
    yAxis: { type: 'value' },
    series: [],
    graphic: {
      type: 'text',
      left: 'center',
      top: 'middle',
      style: { text: '暂无数据', fontSize: 14, fill: '#c0c4cc' }
    }
  } as EChartsCoreOption
}
