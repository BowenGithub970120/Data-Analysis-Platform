/**
 * ECharts Option 构造器（纯函数）
 * ================================
 * 输入 SchemaAnalysis + 数据行，输出 EChartsCoreOption。
 * 不依赖 Vue 响应式，不依赖 DOM，所有函数均为纯函数。
 *
 * 用途：将 Cattle Global 数据表渲染为 ECharts 图表配置。
 *
 * v2.3 更新：
 *   - D1: 双轴图刻度对齐 (alignTicks) + 单位标注
 *   - D7: 新增 buildMonthlyHeatmap（月度热力图，替代日历热力图）
 *   - D9: buildGlobalBarOption 从 index.vue 归位至此
 *   - 所有 builder 函数支持可选 meta 参数，通过 title.subtext 显示频率/数据源/单位
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { SchemaAnalysis, ColumnDef } from './schema-analyzer'
import type {
  ChartMeta,
  PricePoint,
  PriceSeries,
  OHLCPoint,
  CalendarHeatmapPoint,
  ProductionStackItem,
  TradePartnerItem,
  NetTradeItem,
} from '@/types/cattle-global'

// ── 类型定义 ────────────────────────────────────────────────────────────────────

/** ECharts 构造器输入 */
export interface EChartsBuilderInput {
  /** Schema 分析结果 */
  analysis: SchemaAnalysis
  /** 二维数据数组（每行是一个数组，顺序与 columns 一致） */
  rows: any[][]
  /** 列定义（列顺序与 rows 列索引对应） */
  columns: ColumnDef[]
  /** 图表标题（可选） */
  title?: string
  /** 图表类型，默认 'line' */
  chartType?: 'line' | 'bar'
}

// ── 常量 ────────────────────────────────────────────────────────────────────────

/** 列名前缀剥离列表（大小写不敏感），使系列名称更简洁 */
const STRIP_PREFIXES: string[] = ['brl_', 'usd_', 'magyp_', 'eur_', 'cny_', 'jpy_', 'aud_', 'nzd_']

/** 默认 Grid 配置（不含 dataZoom 时用） */
const DEFAULT_GRID = { top: 40, right: 20, bottom: 30, left: 50, containLabel: true } as const

/** 含 dataZoom 的 Grid 配置（bottom 80px + containLabel 确保 x轴标签/legend/dataZoom 不重叠） */
const ZOOM_GRID = { top: 40, right: 20, bottom: 80, left: 50, containLabel: true } as const

/** 迷你图 Grid 配置 */
const MINI_GRID = { top: 10, right: 10, bottom: 10, left: 10 } as const

/** 标准 dataZoom 配置（slider + inside）
 *  - slider bottom: 30 → 在 legend(bottom:0) 上方留间距
 *  - inside: 滚轮/触控板缩放
 */
const STD_DATAZOOM: Array<Record<string, unknown>> = [
  { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
  { type: 'inside', start: 0, end: 100 }
]

/** 涨跌色令牌（通过 CSS 变量支持主题切换） */
function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

/** 低饱和度多系列调色板（对齐 macro-analysis beef/chartColors.ts） */
const PALETTE = [
  '#5B8FF9', '#85A5FF', '#B4C6FF',  // 蓝色系
  '#5AD8A6', '#87E8DE', '#B5F5EC',  // 青色系
  '#F6903D', '#FFBA7C', '#FFE0C7',  // 橙色系
  '#9270CA', '#B49FDF', '#D8C5F4',  // 紫色系
  '#6DC284', '#95DEA3', '#C6EBD3',  // 绿色系
  '#F66C6C', '#FF9F9F', '#FFD8D8',  // 红/粉系
  '#F6BD16', '#FAD870', '#FFF1C4'   // 黄/棕系
] as const

/** 数值格式化（千分位，自适应精度） */
function formatAxisValue(v: number): string {
  if (v == null || isNaN(v)) return ''
  if (Math.abs(v) >= 1_000_000) return (v / 1_000_000).toFixed(2).replace(/\.?0+$/, '') + 'M'
  if (Math.abs(v) >= 10_000) return (v / 1_000).toFixed(1).replace(/\.?0+$/, '') + 'K'
  return v.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

// ── Meta 辅助函数 ──────────────────────────────────────────────────────────────

/**
 * 将 ChartMeta 转换为 title.subtext 文本
 * 格式：频率: 月度 | 数据源: CEPEA | 单位: BRL/arroba
 */
function metaToSubtext(meta?: ChartMeta): string | undefined {
  if (!meta) return undefined
  return `频率: ${meta.frequency} | 数据源: ${meta.source} | 单位: ${meta.unit}`
}

/**
 * 构建 title 对象（支持 text + subtext from meta）
 * 当 title 或 subtext 至少有一个存在时返回 title 对象
 */
function buildTitle(title?: string, meta?: ChartMeta): EChartsCoreOption['title'] {
  const subtext = metaToSubtext(meta)
  if (!title && !subtext) return undefined
  return {
    text: title || '',
    subtext: subtext || '',
    left: 'center',
    textStyle: { fontSize: 14, color: cssVar('--el-text-color-primary', '#303133') },
    subtextStyle: { fontSize: 11, color: cssVar('--el-text-color-secondary', '#909399') },
  }
}

// ── 辅助函数 ────────────────────────────────────────────────────────────────────

/**
 * 剥离列名前缀，生成更友好的系列名称
 * 例如 "usd_export_value" → "Export Value"
 */
function formatSeriesName(rawName: string): string {
  let name = rawName

  // 剥离已知前缀
  for (const prefix of STRIP_PREFIXES) {
    if (name.toLowerCase().startsWith(prefix)) {
      name = name.slice(prefix.length)
      break
    }
  }

  // 将下划线替换为空格，首字母大写
  return name
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(' ')
}

/**
 * 安全解析日期值
 * 支持: Date 对象, ISO 字符串, "YYYY-MM-DD", "YYYY", "YYYYMM"
 */
function parseDateValue(value: unknown): Date | null {
  if (value === null || value === undefined) return null

  if (value instanceof Date) {
    return isNaN(value.getTime()) ? null : value
  }

  const str = String(value).trim()
  if (!str) return null

  // 尝试直接解析 ISO 格式
  const isoDate = new Date(str)
  if (!isNaN(isoDate.getTime())) {
    return isoDate
  }

  // 尝试 "YYYY" 年份格式
  if (/^\d{4}$/.test(str)) {
    return new Date(Number(str), 0, 1)
  }

  // 尝试 "YYYYMM" 或 "YYYY-MM" 格式
  const monthMatch = str.match(/^(\d{4})-?(\d{2})$/)
  if (monthMatch) {
    return new Date(Number(monthMatch[1]), Number(monthMatch[2]) - 1, 1)
  }

  return null
}

/**
 * 从二维数组中提取指定列索引的数据，同时记录原始行索引用于排序
 */
function extractColumnData(
  rows: any[][],
  colIndex: number
): Array<{ value: unknown; rowIndex: number }> {
  return rows.map((row, rowIndex) => ({
    value: row[colIndex] ?? null,
    rowIndex
  }))
}

/**
 * 按时间列排序行数据
 * 返回排序后的行索引顺序
 */
function sortByTime(
  timeData: Array<{ value: unknown; rowIndex: number }>
): number[] {
  return timeData
    .map((item, idx) => ({ item, idx }))
    .sort((a, b) => {
      const dateA = parseDateValue(a.item.value)
      const dateB = parseDateValue(b.item.value)
      if (dateA && dateB) return dateA.getTime() - dateB.getTime()
      if (dateA) return -1
      if (dateB) return 1
      return 0
    })
    .map((entry) => entry.item.rowIndex)
}

// ── 公共导出函数 ────────────────────────────────────────────────────────────────

/**
 * 构建标准 ECharts Option
 *
 * @param input - 构造器输入（analysis, rows, columns, title, chartType）
 * @returns EChartsCoreOption
 */
export function buildEChartsOption(input: EChartsBuilderInput): EChartsCoreOption {
  const { analysis, rows, columns, title, chartType = 'line' } = input

  // 防御：无数据或无时间列
  if (!analysis.timeColumn || !rows || rows.length === 0) {
    return {
      title: title ? { text: title, left: 'center' } : undefined,
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: []
    }
  }

  const timeColIndex = columns.findIndex((col) => col.name === analysis.timeColumn)
  if (timeColIndex === -1) {
    return {
      title: title ? { text: title, left: 'center' } : undefined,
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: []
    }
  }

  // 提取时间列数据
  const timeData = extractColumnData(rows, timeColIndex)

  // 按时间排序
  const sortedIndices = sortByTime(timeData)

  // 构建 X 轴数据（已排序）
  const xAxisData: string[] = sortedIndices.map((ri) => {
    const val = rows[ri][timeColIndex]
    return val !== null && val !== undefined ? String(val) : ''
  })

  // 构建系列数据
  const series: EChartsCoreOption['series'] = analysis.numericColumns.map(
    (numColName, seriesIndex) => {
      const numColIndex = columns.findIndex((col) => col.name === numColName)
      if (numColIndex === -1) {
        return {
          name: formatSeriesName(numColName),
          type: chartType,
          data: [] as (number | null)[]
        }
      }

      const data: (number | null)[] = sortedIndices.map((ri) => {
        const val = rows[ri][numColIndex]
        if (val === null || val === undefined) return null
        const num = Number(val)
        return isNaN(num) ? null : num
      })

      return {
        name: formatSeriesName(numColName),
        type: chartType,
        data,
        itemStyle: {
          color: PALETTE[seriesIndex % PALETTE.length]
        },
        lineStyle: chartType === 'line' ? {
          color: PALETTE[seriesIndex % PALETTE.length]
        } : undefined
      }
    }
  )

  return {
    title: title ? { text: title, left: 'center' } : undefined,
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      show: analysis.numericColumns.length > 1,
      bottom: 0
    },
    grid: { ...DEFAULT_GRID },
    xAxis: {
      type: 'time',
      data: xAxisData,
      axisLabel: {
        rotate: xAxisData.length > 20 ? 45 : 0
      }
    },
    yAxis: {
      type: 'value'
    },
    series
  }
}

/**
 * 构建迷你图 ECharts Option（隐藏坐标轴标签，适合小尺寸展示）
 *
 * @param input - 构造器输入
 * @returns EChartsCoreOption
 */
export function buildMiniChartOption(input: EChartsBuilderInput): EChartsCoreOption {
  const { analysis, rows, columns, chartType = 'line' } = input

  // 防御：无数据或无时间列
  if (!analysis.timeColumn || !rows || rows.length === 0) {
    return {
      xAxis: { type: 'category', data: [], show: false },
      yAxis: { type: 'value', show: false },
      series: []
    }
  }

  const timeColIndex = columns.findIndex((col) => col.name === analysis.timeColumn)
  if (timeColIndex === -1) {
    return {
      xAxis: { type: 'category', data: [], show: false },
      yAxis: { type: 'value', show: false },
      series: []
    }
  }

  // 提取时间列数据
  const timeData = extractColumnData(rows, timeColIndex)

  // 按时间排序
  const sortedIndices = sortByTime(timeData)

  // 构建 X 轴数据
  const xAxisData: string[] = sortedIndices.map((ri) => {
    const val = rows[ri][timeColIndex]
    return val !== null && val !== undefined ? String(val) : ''
  })

  // 构建单色系列（迷你图不需要多彩色）
  const singleColor = PALETTE[0]

  const series: EChartsCoreOption['series'] = analysis.numericColumns.map(
    (numColName) => {
      const numColIndex = columns.findIndex((col) => col.name === numColName)
      if (numColIndex === -1) {
        return {
          type: chartType,
          data: [] as (number | null)[]
        }
      }

      const data: (number | null)[] = sortedIndices.map((ri) => {
        const val = rows[ri][numColIndex]
        if (val === null || val === undefined) return null
        const num = Number(val)
        return isNaN(num) ? null : num
      })

      return {
        type: chartType,
        data,
        itemStyle: { color: singleColor },
        lineStyle: chartType === 'line' ? { color: singleColor } : undefined,
        symbol: 'none' // 迷你图不显示数据点标记
      }
    }
  )

  return {
    tooltip: {
      trigger: 'axis',
      confine: true
    },
    legend: { show: false },
    grid: { ...MINI_GRID },
    xAxis: {
      type: 'time',
      data: xAxisData,
      show: true,
      axisLabel: { show: false },
      axisTick: { show: false },
      splitLine: { show: false }
    },
    yAxis: {
      type: 'value',
      show: true,
      axisLabel: { show: false },
      axisTick: { show: false },
      splitLine: { show: false }
    },
    series
  }
}

/**
 * 从 EChartsBuilderInput 提取表格数据
 * 与 buildEChartsOption 使用相同的排序逻辑，确保图表与表格数据一致。
 *
 * @param input - 构造器输入
 * @returns 表格列名和数据行（已按时间排序）
 */
export function extractTableData(
  input: EChartsBuilderInput
): { columns: string[]; rows: any[][] } {
  const { analysis, rows, columns } = input

  if (!analysis.timeColumn || !rows || rows.length === 0) {
    return { columns: [], rows: [] }
  }

  const timeColIndex = columns.findIndex((col) => col.name === analysis.timeColumn)
  if (timeColIndex === -1) {
    return { columns: [], rows: [] }
  }

  // 表格列: [timeColumn, ...numericColumns]
  const tableColumns = [analysis.timeColumn, ...analysis.numericColumns]

  // 获取每个输出列的原始列索引
  const outputColIndices = tableColumns.map((colName) =>
    columns.findIndex((col) => col.name === colName)
  )

  // 提取时间列数据用于排序
  const timeData = extractColumnData(rows, timeColIndex)
  const sortedIndices = sortByTime(timeData)

  // 按排序后的索引提取数据
  const tableRows: any[][] = sortedIndices.map((ri) =>
    outputColIndices.map((ci) => (ci !== -1 ? rows[ri][ci] : null))
  )

  return { columns: tableColumns, rows: tableRows }
}

// ═══════════════════════════════════════════════════════════════
// v2 扩展 — 行情研究图表类型
// ═══════════════════════════════════════════════════════════════

// ── 1. 面积折线图（概览-价格趋势） ──

export function buildAreaChart(
  data: PricePoint[],
  title?: string,
  color?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const clr = color || cssVar('--art-primary', '#5B8DEF')
  const isMultiYear = sorted.length > 24 // 超过2年数据启用 dataZoom
  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        if (!p) return ''
        return `<strong>${p.axisValue}</strong><br/>${p.marker} ${p.seriesName || ''}: <strong>${p.value != null ? Number(p.value).toFixed(2) : '--'}</strong>`
      }
    },
    xAxis: { type: 'category', data: sorted.map(d => d.date), axisLabel: { rotate: sorted.length > 30 ? 45 : 0 } },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: [{
      name: title || '',
      type: 'line',
      data: sorted.map(d => d.value),
      areaStyle: { opacity: 0.15 },
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { width: 2, color: clr },
      itemStyle: { color: clr },
    }],
    grid: isMultiYear ? { ...ZOOM_GRID } : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {}),
  }
}

// ── 2. 双Y轴混合图（概览-屠宰量柱状+产量折线） ──
// D1 修复：alignTicks: true + yAxis name 标注单位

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
  const isMultiYear = sortedBar.length > 24

  // D1: yAxis name 标注单位
  const barAxisName = barUnit ? `${barName}（${barUnit}）` : barName
  const lineAxisName = lineUnit ? `${lineName}（${lineUnit}）` : lineName

  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: { data: [barName, lineName], bottom: 0, type: 'scroll', textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') } },
    xAxis: { type: 'category', data: sortedBar.map(d => d.date), axisLabel: { rotate: sortedBar.length > 30 ? 45 : 0 } },
    yAxis: [
      // D1: alignTicks: true 使两个Y轴刻度网格线对齐
      { type: 'value', name: barAxisName, alignTicks: true, axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
      { type: 'value', name: lineAxisName, alignTicks: true, axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    ],
    series: [
      {
        name: barName,
        type: 'bar',
        data: sortedBar.map(d => d.value),
        itemStyle: { color: barColor || cssVar('--art-primary-light', '#93c5fd') },
      },
      {
        name: lineName,
        type: 'line',
        yAxisIndex: 1,
        data: sortedLine.map(d => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: lineColor || cssVar('--art-error', '#ef4444') },
        itemStyle: { color: lineColor || cssVar('--art-error', '#ef4444') },
      },
    ],
    grid: isMultiYear ? { ...ZOOM_GRID } : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {}),
  }
}

// ── 3. K线图（价格-期货OHLC + 持仓量） ──
// D1 修复：alignTicks: true + yAxis name 标注单位

export function buildCandlestickChart(
  ohlcData: OHLCPoint[],
  oiData?: PricePoint[],
  meta?: ChartMeta,
  priceUnit?: string,
  oiUnit?: string
): EChartsCoreOption {
  const sorted = [...ohlcData].sort((a, b) => a.date.localeCompare(b.date))
  const isMultiYear = sorted.length > 24

  // D1: yAxis name 标注单位
  const priceAxisName = priceUnit ? `价格（${priceUnit}）` : '价格'
  const oiAxisName = oiUnit ? `持仓量（${oiUnit}）` : '持仓量'

  const seriesArr: any[] = [
    {
      name: 'K线',
      type: 'candlestick',
      data: sorted.map(d => [d.open, d.close, d.low, d.high]),
      itemStyle: {
        color: cssVar('--art-error', '#ef4444'),
        color0: cssVar('--art-success', '#22c55e'),
        borderColor: cssVar('--art-error', '#ef4444'),
        borderColor0: cssVar('--art-success', '#22c55e'),
      },
    },
  ]
  const yAxisArr: any[] = [
    // D1: alignTicks: true
    { type: 'value', name: priceAxisName, alignTicks: true, axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
  ]
  if (oiData && oiData.length > 0) {
    yAxisArr.push({ type: 'value', name: oiAxisName, alignTicks: true, axisLabel: { formatter: (v: number) => formatAxisValue(v) } })
    seriesArr.push({
      name: '持仓量',
      type: 'line',
      yAxisIndex: 1,
      data: oiData.map(d => d.value),
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { width: 1, color: cssVar('--art-warning', '#f59e0b') },
      itemStyle: { color: cssVar('--art-warning', '#f59e0b') },
    })
  }
  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.seriesType === 'candlestick') {
            const d = p.data
            lines.push(`开盘: ${d[1] ?? '--'} | 收盘: ${d[2] ?? '--'}`)
            lines.push(`最低: ${d[3] ?? '--'} | 最高: ${d[4] ?? '--'}`)
          } else {
            lines.push(`${p.marker} ${p.seriesName}: <strong>${p.value != null ? Number(p.value).toFixed(2) : '--'}</strong>`)
          }
        }
        return lines.join('<br/>')
      }
    },
    xAxis: { type: 'category', data: sorted.map(d => d.date), axisLabel: { rotate: sorted.length > 30 ? 45 : 0 } },
    yAxis: yAxisArr,
    series: seriesArr,
    grid: isMultiYear ? { ...ZOOM_GRID } : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {}),
  }
}

// ── 4. 堆叠柱状图（生产-分类屠宰） ──

export function buildStackedBarChart(
  data: ProductionStackItem[],
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const categorySet = new Set<string>()
  sorted.forEach(d => Object.keys(d.categories).forEach(k => categorySet.add(k)))
  const categories = Array.from(categorySet)
  const isMultiYear = sorted.length > 24

  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params: any) => {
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
        lines.push('<hr style="margin:4px 0; border-color:var(--default-border)"/>')
        lines.push(`<span style="font-weight:600">累计值: ${total.toFixed(2)}</span>`)
        return lines.join('<br/>')
      }
    },
    legend: { data: categories, bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    xAxis: { type: 'category', data: sorted.map(d => d.date), axisLabel: { rotate: sorted.length > 30 ? 45 : 0 } },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: categories.map((cat, i) => ({
      name: cat,
      type: 'bar' as const,
      stack: 'total',
      data: sorted.map(d => d.categories[cat] || 0),
      itemStyle: { color: PALETTE[i % PALETTE.length] },
    })),
    grid: isMultiYear ? { ...ZOOM_GRID } : { left: 60, right: 20, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {}),
  }
}

// ── 5. 矩形树图（贸易-出口目的地分布） ──

export function buildTreemapChart(
  data: TradePartnerItem[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  // 如果有 parent 字段，构建层级结构；否则全部作为顶层
  const hasParent = data.some(d => d.parent)
  const treeData = hasParent
    ? buildTreemapHierarchy(data)
    : data.map(d => ({ name: d.name, value: d.value }))

  return {
    title: buildTitle(title, meta),
    tooltip: { formatter: '{b}: {c}' },
    series: [{
      type: 'treemap',
      data: treeData,
      label: { show: true, formatter: '{b}' },
      itemStyle: { borderColor: '#fff', borderWidth: 1 },
    }],
  }
}

function buildTreemapHierarchy(data: TradePartnerItem[]): any[] {
  // 简单层级构建：按 parent 分组
  const rootMap = new Map<string, any[]>()
  data.forEach(d => {
    const key = d.parent || '__root__'
    if (!rootMap.has(key)) rootMap.set(key, [])
    rootMap.get(key)!.push({ name: d.name, value: d.value })
  })
  return Array.from(rootMap.entries()).map(([parent, children]) => ({
    name: parent === '__root__' ? '全部' : parent,
    children,
  }))
}

// ── 6. 正负柱状图（贸易-进出口平衡） ──

export function buildDivergingBarChart(
  data: NetTradeItem[],
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  return {
    title: buildTitle(undefined, meta),
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' }, formatter: (params: any) => {
      const p = Array.isArray(params) ? params[0] : params
      return `${p.name}: <strong>${p.value != null ? Number(p.value).toFixed(2) : '--'}</strong>`
    }},
    xAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    yAxis: { type: 'category', data: sorted.map(d => d.date), inverse: true },
    series: [{
      type: 'bar',
      data: sorted.map(d => ({
        value: d.netExport,
        itemStyle: {
          color: d.netExport >= 0
            ? cssVar('--art-error', '#ef4444')
            : cssVar('--art-success', '#22c55e'),
        },
      })),
      label: { show: true, position: 'right', formatter: (p: any) => formatAxisValue(p.value) },
    }],
    grid: { left: 80, right: 40, top: 20, bottom: 20 },
  }
}

// ── 7. 日历热力图（价格-季节性） ──
// 保留原函数以向后兼容

export function buildCalendarHeatmap(
  data: CalendarHeatmapPoint[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const years = [...new Set(data.map(d => d.date.substring(0, 4)))].sort()
  // 转换为 [date_str, value] 格式
  const heatData = data.map(d => [d.date, d.value])

  return {
    title: buildTitle(title, meta),
    tooltip: { formatter: '{b}: {c}' },
    visualMap: {
      min: Math.min(...data.map(d => d.value)),
      max: Math.max(...data.map(d => d.value)),
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      calculable: true,
    },
    calendar: {
      range: years.length > 0 ? [years[0], years[years.length - 1]] : ['2000', '2030'],
      cellSize: ['auto', 16],
      yearLabel: { show: true },
      dayLabel: { show: true, firstDay: 1 },
      monthLabel: { show: true },
    },
    series: [{
      type: 'heatmap',
      coordinateSystem: 'calendar',
      data: heatData,
    }],
  }
}

// ── 7b. 月度热力图（D7 修复：替代日历热力图，避免月度数据空洞） ──
// xAxis=年份, yAxis=月份1-12, heatmap着色

export function buildMonthlyHeatmap(
  data: CalendarHeatmapPoint[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  // 从数据中提取 year-month → value 映射
  const yearMonthMap = new Map<string, number>()
  for (const d of data) {
    const year = d.date.substring(0, 4)
    const month = d.date.substring(5, 7)
    if (year && month) {
      yearMonthMap.set(`${year}-${month}`, d.value)
    }
  }

  const years = [...new Set(data.map(d => d.date.substring(0, 4)))].sort()
  const months = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月']

  // 构建热力图数据 [xIndex, yIndex, value]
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

  const values = heatData.map(d => d[2])
  const minVal = values.length ? Math.min(...values) : 0
  const maxVal = values.length ? Math.max(...values) : 1

  return {
    title: buildTitle(title, meta),
    tooltip: {
      formatter: (params: any) => {
        if (!params || !params.data) return ''
        const [yi, mi, val] = params.data
        return `${years[yi]}年 ${months[mi]}<br/>值: <strong>${Number(val).toFixed(2)}</strong>`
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
      calculable: true,
    },
    series: [{
      type: 'heatmap',
      data: heatData,
      label: { show: false },
      emphasis: {
        itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0, 0, 0, 0.5)' }
      }
    }],
  }
}

// ── 8. 多系列折线图（价格-分类价格对比） ──

export function buildMultiLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const firstData = series[0]?.data || []
  const isMultiYear = firstData.length > 24
  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: { data: series.map(s => s.name), bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    xAxis: { type: 'category', data: firstData.map(d => d.date) || [], axisLabel: { rotate: firstData.length > 30 ? 45 : 0 } },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: series.map((s, i) => ({
      name: s.name,
      type: 'line' as const,
      data: s.data.map(d => d.value),
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
      itemStyle: { color: PALETTE[i % PALETTE.length] },
    })),
    grid: isMultiYear ? { ...ZOOM_GRID } : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {}),
  }
}

// ── 9. 双折线对比图（生产-存栏 vs 出栏） ──

export function buildDualLineChart(
  line1: { name: string; data: PricePoint[] },
  line2: { name: string; data: PricePoint[] },
  color1?: string,
  color2?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const isMultiYear = line1.data.length > 24
  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const date = params[0].axisValue ?? ''
        const lines = [`<strong>${date}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          lines.push(`${p.marker} ${p.seriesName}: <strong>${Number(p.value).toFixed(2)}</strong>`)
        }
        return lines.join('<br/>')
      }
    },
    legend: { data: [line1.name, line2.name], bottom: 0, textStyle: { fontSize: 11 } },
    xAxis: { type: 'category', data: line1.data.map(d => d.date), axisLabel: { rotate: line1.data.length > 30 ? 45 : 0 } },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => formatAxisValue(v) } },
    series: [
      {
        name: line1.name,
        type: 'line',
        data: line1.data.map(d => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: color1 || PALETTE[0] },
        itemStyle: { color: color1 || PALETTE[0] },
      },
      {
        name: line2.name,
        type: 'line',
        data: line2.data.map(d => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: color2 || PALETTE[3] },
        itemStyle: { color: color2 || PALETTE[3] },
      },
    ],
    grid: isMultiYear ? { ...ZOOM_GRID } : { left: 60, right: 20, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: STD_DATAZOOM } : {}),
  }
}

// ═══════════════════════════════════════════════════════════════
// D9: buildGlobalBarOption — 从 index.vue 归位至此
// D4: 高亮逻辑修复 — highlightKey='max' 时语义解析为最大值国家名
// ═══════════════════════════════════════════════════════════════

/**
 * 构建全球对比柱状图（横向条形图）
 *
 * D4 修复：highlightKey 语义解析
 *   - 'max' → 遍历数据找最大 value 项的 country，精确匹配高亮
 *   - 'total' / 'countries' → 不高亮任何国家
 *   - 其他 → 尝试精确匹配 country 名称
 *
 * @param data - 国家数据数组
 * @param highlightKey - 高亮键（语义解析）
 * @param meta - 图表元数据
 */
export function buildGlobalBarOption(
  data: { country: string; value: number }[],
  highlightKey?: string | null,
  meta?: ChartMeta
): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.value - b.value)

  // D4: 语义解析 highlightKey → 实际国家名
  let highlightName: string | null = null
  if (highlightKey) {
    if (highlightKey === 'max') {
      // 找最大 value 项的 country 名称
      const maxItem = [...data].sort((a, b) => b.value - a.value)[0]
      if (maxItem) highlightName = maxItem.country
    } else if (highlightKey === 'total' || highlightKey === 'countries') {
      // 特殊键：不高亮任何具体国家
      highlightName = null
    } else {
      // 尝试精确匹配
      highlightName = data.find(d => d.country === highlightKey)?.country ?? null
    }
  }

  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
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
      data: sorted.map(d => d.country),
      axisLabel: {
        // D4: 用精确值比较替代 includes
        fontWeight: (name: string) => {
          if (highlightName && name === highlightName) return 'bold'
          return 'normal'
        }
      }
    },
    series: [{
      type: 'bar',
      data: sorted.map(d => ({
        value: d.value,
        itemStyle: {
          // D4: 用精确值比较替代 includes
          color: highlightName && d.country === highlightName
            ? cssVar('--art-primary', '#5B8DEF')
            : cssVar('--art-primary-light', '#8db3f0'),
          borderRadius: [0, 4, 4, 0],
        }
      })),
      label: {
        show: true,
        position: 'right',
        formatter: (p: any) => formatAxisValue(p.value)
      },
    }],
  }
}
