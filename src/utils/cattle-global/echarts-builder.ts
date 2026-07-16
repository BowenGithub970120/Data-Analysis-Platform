/**
 * ECharts Option 构造器（纯函数）
 * ================================
 * 输入 SchemaAnalysis + 数据行，输出 EChartsCoreOption。
 * 不依赖 Vue 响应式，不依赖 DOM，所有函数均为纯函数。
 *
 * 用途：将 Cattle Global 数据表渲染为 ECharts 图表配置。
 *
 * v2.4 更新（合并 echarts-builder-brazil.ts）：
 *   - 合并 8 个 Brazil Dashboard 专用函数（buildDualAxisLineChart / buildDualAxisMultiLineChart /
 *     buildB3ContinuousChart / buildStackedLineChart / buildCumulativeLineChart /
 *     buildSimpleLineChart / buildBarChart / buildGroupedBarChart）
 *   - 3 个重叠函数（buildAreaChart / buildCandlestickChart / buildMultiLineChart）统一使用主文件版本
 *   - buildCandlestickChart 合并 brazil 版本的 scale: true（K线图自适应缩放）
 *   - 新增 B3ContractGroup 接口导出
 *   - 删除 echarts-builder-brazil.ts，所有消费者统一从本文件导入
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
  NetTradeItem
} from '@/types/cattle-global'
import { detectFrequency, formatDateLabel } from './country-aggregator'

// ── Brazil 专用类型 ─────────────────────────────────────────────────────────────

/**
 * B3 连续合约组（PR-2 引入，用于 B3 期货 K 线 + 成交量右轴图）
 *
 * 完整定义应迁入 `@/types/cattle-global.ts`，暂时在此声明以保持编译独立。
 */
export interface B3ContractGroup {
  /** 合约标识 (e.g. "BGIK25") */
  monthCode: string
  /** 用户可读标签 (e.g. "5月2025") */
  label: string
  /** K线 OHLC 序列 */
  ohlc: OHLCPoint[]
  /** 成交量序列 */
  volume: PricePoint[]
  /** 每日对应的合约代码（用于 tooltip） */
  contractPoints: Array<{ date: string; symbol: string }>
}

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

/** ECharts series emphasis 默认配置：hover 时高亮当前 series，其他 series dim */
const SERIES_EMPHASIS = { focus: 'series' as const }

/** 给 series 数组统一注入 emphasis（防止 ECharts 5 默认 dim 导致单系列线消失） */
function injectEmphasis(series: any[] | undefined): any[] {
  if (!series) return []
  if (series.length <= 2) return series // 单/双系列不需要 emphasis，避免 hover 时视觉异常
  return series.map((s) => (s ? { ...s, emphasis: s.emphasis ?? SERIES_EMPHASIS } : s))
}

/** 默认 Grid 配置（不含 dataZoom 时用） */
const DEFAULT_GRID = { top: 40, right: 20, bottom: 30, left: 50, containLabel: true } as const

/** 含 dataZoom 的 Grid 配置（bottom 80px + containLabel 确保 x轴标签/legend/dataZoom 不重叠） */
const ZOOM_GRID = { top: 40, right: 20, bottom: 80, left: 50, containLabel: true } as const

/** 迷你图 Grid 配置 */
const MINI_GRID = { top: 10, right: 10, bottom: 10, left: 10 } as const

/** 根据数据日期范围创建近 10 年的 dataZoom 配置 */
function createDataZoom(dates: string[]): Array<Record<string, unknown>> {
  if (dates.length === 0) {
    return [
      { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ]
  }
  const parsed = dates.map((d) => new Date(d).getTime()).filter((t) => !isNaN(t))
  if (parsed.length === 0) {
    return [
      { type: 'slider', start: 0, end: 100, bottom: 30, height: 16 },
      { type: 'inside', start: 0, end: 100 }
    ]
  }
  const maxDate = Math.max(...parsed)
  const tenYearsAgo = maxDate - 10 * 365.25 * 24 * 60 * 60 * 1000
  let startIdx = 0
  for (let i = 0; i < parsed.length; i++) {
    if (parsed[i] >= tenYearsAgo) {
      startIdx = i
      break
    }
  }
  const startPercent = Math.round((startIdx / (parsed.length - 1)) * 100)
  return [
    { type: 'slider', start: Math.min(startPercent, 100), end: 100, bottom: 30, height: 16 },
    { type: 'inside', start: Math.min(startPercent, 100), end: 100 }
  ]
}

/** 涨跌色令牌（通过 CSS 变量支持主题切换） */
function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

/** 低饱和度多系列调色板（对齐 macro-analysis beef/chartColors.ts） */
const PALETTE = [
  '#5B8FF9',
  '#85A5FF',
  '#B4C6FF', // 蓝色系
  '#5AD8A6',
  '#87E8DE',
  '#B5F5EC', // 青色系
  '#F6903D',
  '#FFBA7C',
  '#FFE0C7', // 橙色系
  '#9270CA',
  '#B49FDF',
  '#D8C5F4', // 紫色系
  '#6DC284',
  '#95DEA3',
  '#C6EBD3', // 绿色系
  '#F66C6C',
  '#FF9F9F',
  '#FFD8D8', // 红/粉系
  '#F6BD16',
  '#FAD870',
  '#FFF1C4' // 黄/棕系
] as const

/** 数值格式化（千分位） */
function formatAxisValue(v: number): string {
  if (v == null || isNaN(v)) return ''
  return v.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

/** tooltip 数值格式化（千分位，null safe） */
function formatTooltipValue(v: unknown): string {
  if (v == null || v === '') return '--'
  const n = Number(v)
  if (isNaN(n)) return '--'
  return n.toLocaleString('en-US', { maximumFractionDigits: 2 })
}

// ── Meta 辅助函数（保留 metaToSubtext 供其他模块按需复用，buildTitle 内部不再调用） ──

/**
 * 根据数据频率格式化 xAxis label
 *  - monthly data + long period → 只显示 YYYY-MM
 *  - quarterly data → YYYY-QN
 *  - yearly data → YYYY
 *  - daily data → YYYY-MM-DD（完整）
 */
function formatXAxisLabels(dates: string[]): string[] {
  const freq = detectFrequency(dates)
  if (freq === 'day') return dates
  return dates.map((d) => formatDateLabel(d, freq))
}

/**
 * tooltip 显示的日期标签：按频率裁剪（不显示日）
 *   - year    → YYYY
 *   - quarter → YYYY-QN
 *   - month   → YYYY-MM
 *   - day     → YYYY-MM-DD（完整）
 *
 * 与 formatXAxisLabels 的区别：xAxis 标签当 freq=day 才返回原值；
 * tooltip 永远按频率裁剪，确保整张图不出现"日"级别展示。
 */
export function formatTooltipDate(d: string, dates: string[]): string {
  if (!d) return ''
  const freq = detectFrequency(dates)
  return formatDateLabel(d, freq)
}

/**
 * 将 ChartMeta 转换为 title.subtext 文本
 * 格式：频率: 月度 | 数据源: CEPEA | 单位: BRL/arroba
 */
function metaToSubtext(meta?: ChartMeta): string | undefined {
  if (!meta) return undefined
  return `频率: ${meta.frequency} | 数据源: ${meta.source} | 单位: ${meta.unit}`
}

/** 暴露 metaToSubtext 给其他模块复用 */
export { metaToSubtext }

/**
 * 不再在 ECharts option 中注入 title/subtext。
 * 标题由外层 ChartTableCard 的 mac-chart-card__title 渲染（避免双标题冗余）。
 * 各处传 `title`/`meta` 仅作为语义标签（不写入 option），保留向后兼容。
 */
function buildTitle(_title?: string, _meta?: ChartMeta): EChartsCoreOption['title'] {
  return undefined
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
 * 支持格式:
 *   - Date 对象
 *   - ISO 字符串: "2021-01-15"、"2021-01-15T00:00:00"、"2021-01-15 00:00:00"
 *   - "YYYY": 纯年份
 *   - "YYYYMM" / "YYYY-MM": 年月
 *   - "YYYYQn" / "YYYY-Qn": 季度（如 "2021Q1"、"2021-Q1"）
 *   - "X trimestre YYYY" / "Xº trimestre YYYY": 葡语季度
 *   - "As at <Month> <Day> YYYY": 英文文本日期
 *   - "Q1 2021" / "Q4 2025": 反序季度
 */
export function parseDateValue(value: unknown): Date | null {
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

  // 尝试 "YYYYQn" / "YYYY-Qn" / "YYYY Qn" 季度格式
  const quarterMatch = str.match(/^(\d{4})[-\s]?Q([1-4])$/i)
  if (quarterMatch) {
    const year = Number(quarterMatch[1])
    const q = Number(quarterMatch[2])
    return new Date(year, (q - 1) * 3, 1)
  }

  // 尝试 "Qn YYYY" 反序季度
  const qReverseMatch = str.match(/^Q([1-4])[-\s]?(\d{4})$/i)
  if (qReverseMatch) {
    const q = Number(qReverseMatch[1])
    const year = Number(qReverseMatch[2])
    return new Date(year, (q - 1) * 3, 1)
  }

  // 尝试 "X trimestre YYYY" 葡语季度（如 "1º trimestre 1997"、"1 trimestre 2025"）
  const ptQuarterMatch = str.match(/^(\d+)[ºª°]?\s*trimestre\s+(\d{4})$/i)
  if (ptQuarterMatch) {
    const q = Number(ptQuarterMatch[1])
    const year = Number(ptQuarterMatch[2])
    if (q >= 1 && q <= 4) {
      return new Date(year, (q - 1) * 3, 1)
    }
  }

  // 尝试 "As at <Month> <Day> YYYY" 英文文本日期（如 "As at June 30 1994"）
  const asAtMatch = str.match(/^as\s+at\s+(\w+)\s+(\d{1,2}),?\s+(\d{4})$/i)
  if (asAtMatch) {
    const monthName = asAtMatch[1].toLowerCase()
    const day = Number(asAtMatch[2])
    const year = Number(asAtMatch[3])
    const monthIdx = MONTH_NAME_TO_IDX[monthName]
    if (monthIdx !== undefined) {
      return new Date(year, monthIdx, day)
    }
  }

  return null
}

const MONTH_NAME_TO_IDX: Record<string, number> = {
  jan: 0,
  january: 0,
  feb: 1,
  february: 1,
  mar: 2,
  march: 2,
  apr: 3,
  april: 3,
  may: 4,
  jun: 5,
  june: 5,
  jul: 6,
  july: 6,
  aug: 7,
  august: 7,
  sep: 8,
  sept: 8,
  september: 8,
  oct: 9,
  october: 9,
  nov: 10,
  november: 10,
  dec: 11,
  december: 11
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
function sortByTime(timeData: Array<{ value: unknown; rowIndex: number }>): number[] {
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
        lineStyle:
          chartType === 'line'
            ? {
                color: PALETTE[seriesIndex % PALETTE.length]
              }
            : undefined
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
    series: injectEmphasis(series as any[])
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

  const series: EChartsCoreOption['series'] = analysis.numericColumns.map((numColName) => {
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
  })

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
    series: injectEmphasis(series as any[])
  }
}

/**
 * 从 EChartsBuilderInput 提取表格数据
 * 与 buildEChartsOption 使用相同的排序逻辑，确保图表与表格数据一致。
 *
 * @param input - 构造器输入
 * @returns 表格列名和数据行（已按时间排序）
 */
export function extractTableData(input: EChartsBuilderInput): { columns: string[]; rows: any[][] } {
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
  const xLabels = formatXAxisLabels(sorted.map((d) => d.date))
  const allDates = sorted.map((d) => d.date)
  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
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
    series: injectEmphasis([
      {
        name: title || '',
        type: 'line',
        data: sorted.map((d) => d.value),
        areaStyle: { opacity: 0.15 },
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: clr },
        itemStyle: { color: clr }
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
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
  const allDates = Array.from(
    new Set([...sortedBar.map((d) => d.date), ...sortedLine.map((d) => d.date)])
  )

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
      data: formatXAxisLabels(sortedBar.map((d) => d.date)),
      axisLabel: {
        rotate: sortedBar.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: [
      // D1: alignTicks: true 使两个Y轴刻度网格线对齐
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
        data: sortedBar.map((d) => d.value),
        itemStyle: { color: barColor || cssVar('--art-primary-light', '#93c5fd') }
      },
      {
        name: lineName,
        type: 'line',
        yAxisIndex: 1,
        data: sortedLine.map((d) => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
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
  const allDates = sorted.map((d) => d.date)

  // D1: yAxis name 标注单位
  const priceAxisName = priceUnit ? `价格（${priceUnit}）` : '价格'
  const oiAxisName = oiUnit ? `持仓量（${oiUnit}）` : '持仓量'

  const seriesArr: any[] = [
    {
      name: 'K线',
      type: 'candlestick',
      data: sorted.map((d) => [d.open, d.close, d.low, d.high]),
      itemStyle: {
        color: cssVar('--art-error', '#ef4444'),
        color0: cssVar('--art-success', '#22c55e'),
        borderColor: cssVar('--art-error', '#ef4444'),
        borderColor0: cssVar('--art-success', '#22c55e')
      }
    }
  ]
  const yAxisArr: any[] = [
    // D1: alignTicks: true + scale: true（K线图需要自适应缩放）
    {
      type: 'value',
      name: priceAxisName,
      alignTicks: true,
      scale: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    }
  ]
  if (oiData && oiData.length > 0) {
    yAxisArr.push({
      type: 'value',
      name: oiAxisName,
      alignTicks: true,
      scale: true,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    })
    seriesArr.push({
      name: '持仓量',
      type: 'line',
      yAxisIndex: 1,
      data: oiData.map((d) => d.value),
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { width: 1, color: cssVar('--art-warning', '#f59e0b') },
      itemStyle: { color: cssVar('--art-warning', '#f59e0b') }
    })
  }
  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDates)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          if (p.seriesType === 'candlestick') {
            const d = p.data
            lines.push(`开盘: ${d[1] ?? '--'} | 收盘: ${d[2] ?? '--'}`)
            lines.push(`最低: ${d[3] ?? '--'} | 最高: ${d[4] ?? '--'}`)
          } else {
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)}</strong>`
            )
          }
        }
        return lines.join('<br/>')
      }
    },
    xAxis: {
      type: 'category',
      data: formatXAxisLabels(sorted.map((d) => d.date)),
      axisLabel: { rotate: sorted.length > 30 ? 45 : 0 }
    },
    yAxis: yAxisArr,
    series: injectEmphasis(seriesArr),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── 4. 堆叠柱状图（生产-分类屠宰） ──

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

// ── 5. 矩形树图（贸易-出口目的地分布） ──

export function buildTreemapChart(
  data: TradePartnerItem[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  // 如果有 parent 字段，构建层级结构；否则全部作为顶层
  const hasParent = data.some((d) => d.parent)
  const treeData = hasParent
    ? buildTreemapHierarchy(data)
    : data.map((d) => ({ name: d.name, value: d.value }))

  return {
    title: buildTitle(title, meta),
    tooltip: { formatter: '{b}: {c}' },
    series: [
      {
        type: 'treemap',
        data: treeData,
        label: { show: true, formatter: '{b}' },
        itemStyle: { borderColor: '#fff', borderWidth: 1 }
      }
    ]
  }
}

function buildTreemapHierarchy(data: TradePartnerItem[]): any[] {
  // 简单层级构建：按 parent 分组
  const rootMap = new Map<string, any[]>()
  data.forEach((d) => {
    const key = d.parent || '__root__'
    if (!rootMap.has(key)) rootMap.set(key, [])
    rootMap.get(key)!.push({ name: d.name, value: d.value })
  })
  return Array.from(rootMap.entries()).map(([parent, children]) => ({
    name: parent === '__root__' ? '全部' : parent,
    children
  }))
}

// ── 6. 正负柱状图（贸易-进出口平衡） ──

export function buildDivergingBarChart(data: NetTradeItem[], meta?: ChartMeta): EChartsCoreOption {
  const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
  const allDates = sorted.map((d) => d.date)
  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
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
        label: { show: true, position: 'right', formatter: (p: any) => formatAxisValue(p.value) }
      }
    ]),
    grid: { left: 80, right: 40, top: 20, bottom: 20 }
  }
}

// ── 7. 日历热力图（价格-季节性） ──
// 保留原函数以向后兼容

export function buildCalendarHeatmap(
  data: CalendarHeatmapPoint[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const years = [...new Set(data.map((d) => d.date.substring(0, 4)))].sort()
  // 转换为 [date_str, value] 格式
  const heatData = data.map((d) => [d.date, d.value])

  return {
    title: buildTitle(title, meta),
    tooltip: { formatter: '{b}: {c}' },
    visualMap: {
      min: Math.min(...data.map((d) => d.value)),
      max: Math.max(...data.map((d) => d.value)),
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      calculable: true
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

  const values = heatData.map((d) => d[2])
  const minVal = values.length ? Math.min(...values) : 0
  const maxVal = values.length ? Math.max(...values) : 1

  return {
    title: buildTitle(title, meta),
    tooltip: {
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

// ── 8. 多系列折线图（价格-分类价格对比） ──

export function buildMultiLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  // 收集所有 series 的完整 date 集合（去重排序），作为 xAxis 类别轴
  // 修复：之前只用 series[0] 的日期，当多条 series 年份范围不同时
  // 会导致 xAxis 只显示第一条线的日期范围，其他线的数据被截断
  const allDatesRaw = Array.from(new Set(series.flatMap((s) => s.data.map((d) => d.date))))
  const allDates = allDatesRaw.sort()
  const isMultiYear = allDates.length > 24

  // 构建 date→value 映射，使每条 series 能对齐 xAxis 的所有日期
  const seriesWithFullData = series.map((s) => {
    const valueMap = new Map(s.data.map((d) => [d.date, d.value]))
    return {
      name: s.name,
      data: allDates.map((d) => valueMap.get(d) ?? null),
      unit: s.unit || ''
    }
  })

  // ── 数量级分组：max/min 比 > 5 倍的 series 放右轴 ──
  // 避免低量级被压成贴 0 平线（如 FAO 生鲜牛奶 100-500 vs 牛肉 1000-3700）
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

  // ── 收集每个 Y 轴上的单位 ──
  function getAxisUnit(axisIndex: number): string {
    const units = new Set(
      seriesWithFullData
        .filter((_, i) => seriesYAxisIndex[i] === axisIndex)
        .map((s) => s.unit)
        .filter(Boolean)
    )
    if (units.size === 0) return ''
    if (units.size === 1) return [...units][0]
    // 多个不同单位混在同一个轴上 → 不显示
    return ''
  }

  const leftAxisUnit = getAxisUnit(0)
  const rightAxisUnit = getAxisUnit(1)

  // 构建 Y 轴配置
  function buildYAxis(axisUnit: string): any {
    return {
      type: 'value',
      scale: true,
      name: undefined,
      nameTextStyle: { fontSize: 11, color: '#888' },
      axisLabel: {
        formatter: (v: number) => formatAxisValue(v)
      }
    }
  }

  // 构建 tooltip series→unit 映射
  const seriesUnitMap = new Map<number, string>()
  seriesWithFullData.forEach((s, i) => {
    seriesUnitMap.set(i, s.unit)
  })

  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, allDatesRaw)
        const lines = [`<strong>${tooltipDate}</strong>`]
        for (const p of params) {
          if (p.value == null || isNaN(Number(p.value))) continue
          const sIdx = seriesWithFullData.findIndex((s) => s.name === p.seriesName)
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

// ── 9. 双折线对比图（生产-存栏 vs 出栏） ──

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
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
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
      highlightName = data.find((d) => d.country === highlightKey)?.country ?? null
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
      data: sorted.map((d) => d.country),
      axisLabel: {
        // D4: 用精确值比较替代 includes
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
            // D4: 用精确值比较替代 includes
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
          formatter: (p: any) => formatAxisValue(p.value)
        }
      }
    ])
  }
}

// CP3 T06.3: buildMapChart 已抽到 echarts-builder-map.ts 子文件
// （避免主文件继续膨胀为巨石）。调用方 import 路径不变（re-export）。
export { buildMapChart, type BuildMapChartParams } from './echarts-builder-map'

// ═══════════════════════════════════════════════════════════════════════════
// 气候专用 builder（v2.4 扩展：20 张气候图）
//   - buildSignedBarChart: 正负分色柱状图（输入 {date,value} 数组）
//   - buildLongitudeTimeHeatmap: 经度×时间热力图（E1 MJO 用）
// ═══════════════════════════════════════════════════════════════════════════

/**
 * 气候图表 xAxis label formatter：根据日期字符串格式自动判断
 * - 以 '-01-01' 结尾或纯年份 → 年度数据，只显示 YYYY
 * - 否则 → 月度数据，显示 YYYY-MM
 */
function climateXAxisFormatter(value: string): string {
  if (!value) return ''
  if (value.endsWith('-01-01') || /^\d{4}$/.test(value)) {
    return value.slice(0, 4)
  }
  return value.slice(0, 7)
}

/**
 * 正负分色柱状图（气候 A1/A2/A3/C1 用）
 *
 * 区别于 buildDivergingBarChart（只接受 NetTradeItem 横向条形图）：
 *   - 输入更通用：{date, value}[]，时间在 x 轴
 *   - 仅上/下色，按 0 阈值分色（红色=正值/厄尔尼诺，绿色=负值/拉尼娜）
 *   - 支持阈值标注（±0.5℃ for ENSO 等）
 */
export function buildSignedBarChart(
  data: { date: string; value: number }[],
  options?: {
    title?: string
    meta?: ChartMeta
    /** 正值色（默认红，厄尔尼诺/牛市） */
    positiveColor?: string
    /** 负值色（默认绿，拉尼娜/熊市） */
    negativeColor?: string
    /** 阈值线（如 0.5 表示在 ±0.5 处画 markLine） */
    threshold?: number
    /** y 轴标签 */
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
      formatter: (params: any) => {
        const p = Array.isArray(params) ? params[0] : params
        if (!p) return ''
        return `<strong>${p.axisValue}</strong><br/>${p.marker} 数值: <strong>${formatTooltipValue(p.value)}</strong>`
      }
    },
    xAxis: {
      type: 'category',
      data: sorted.map((d) => d.date),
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

/**
 * 经度×时间热力图（E1 MJO 200hPa 速度势）
 *
 * 输入：[{date, axis, value}] — axis 为 y 轴标签（如 "120°E"），date 为 x 轴
 * 数据按月聚合后仍可能较大（48年×10经度=480 单元格），用 cartesian 热力图坐标。
 */
export function buildLongitudeTimeHeatmap(
  data: { date: string; axis: string; value: number }[],
  options?: { title?: string; meta?: ChartMeta }
): EChartsCoreOption {
  const { title, meta } = options ?? {}
  if (!data.length) {
    return { title: buildTitle(title, meta) }
  }
  // 提取唯一日期与经度（按首次出现顺序）
  const dateSet = new Set<string>()
  const axisSet = new Set<string>()
  for (const d of data) {
    dateSet.add(d.date)
    axisSet.add(d.axis)
  }
  const dates = [...dateSet].sort()
  // 按经度从西向东排序（数字前缀提取）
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
      formatter: (params: any) => {
        if (!params || !params.data) return ''
        const [xi, yi, v] = params.data
        return `<strong>${dates[xi]} · ${axes[yi]}</strong><br/>速度势: <strong>${formatTooltipValue(v)}</strong>`
      }
    },
    grid: { top: 50, right: 20, bottom: 80, left: 70, containLabel: true },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        rotate: dates.length > 30 ? 45 : 0,
        interval: Math.max(0, Math.floor(dates.length / 12) - 1)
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

// ═══════════════════════════════════════════════════════════════════════════
// Brazil Dashboard 专用图表 builder（从 echarts-builder-brazil.ts 合并）
//   以下 8 个函数原仅 BrazilDashboard / ArgentinaDashboard 子组件使用，
//   现合并到主文件以消除函数名重叠、简化 import 路径。
// ═══════════════════════════════════════════════════════════════════════════

/**
 * 根据数据频率返回 ECharts xAxis label 格式化函数。
 * - 年度: 仅显示年份 '2023'
 * - 季度: 显示 '2023Q1'
 * - 月度: 显示 '2023-01'
 * - 日度: 显示 '01-15'（同一年内）
 */
function makeFrequencyLabelFormatter(frequency?: string): (value: string) => string {
  return (value: string) => {
    if (frequency === '年度') return value.slice(0, 4)
    if (frequency === '季度') {
      const m = parseInt(value.slice(5, 7)) || 1
      return `${value.slice(0, 4)}Q${Math.ceil(m / 3)}`
    }
    if (frequency === '月度') return value.slice(0, 7)
    if (frequency === '日度') return value.slice(5, 10)
    return value
  }
}

// ── B-1. 双Y轴双折线图（CEPEA+IPEA 双折线） ──

export function buildDualAxisLineChart(
  leftData: PricePoint[],
  rightData: PricePoint[],
  leftName: string,
  rightName: string,
  leftColor?: string,
  rightColor?: string,
  leftUnit?: string,
  rightUnit?: string,
  meta?: ChartMeta
): EChartsCoreOption {
  const sortedLeft = [...leftData].sort((a, b) => a.date.localeCompare(b.date))
  const sortedRight = [...rightData].sort((a, b) => a.date.localeCompare(b.date))
  const isMultiYear = sortedLeft.length > 24

  const leftAxisName = leftUnit ? `${leftName}（${leftUnit}）` : leftName
  const rightAxisName = rightUnit ? `${rightName}（${rightUnit}）` : rightName

  return {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(
          rawDate,
          sortedLeft.map((d: any) => d.date)
        )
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
      data: sortedLeft.map((d) => d.date),
      axisLabel: {
        rotate: sortedLeft.length > 30 ? 45 : 0,
        formatter: makeFrequencyLabelFormatter(meta?.frequency)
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
        data: sortedLeft.map((d) => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: leftColor || cssVar('--art-primary', '#5B8DEF') },
        itemStyle: { color: leftColor || cssVar('--art-primary', '#5B8DEF') }
      },
      {
        name: rightName,
        type: 'line',
        yAxisIndex: 1,
        data: sortedRight.map((d) => d.value),
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        lineStyle: { width: 2, color: rightColor || cssVar('--art-error', '#ef4444') },
        itemStyle: { color: rightColor || cssVar('--art-error', '#ef4444') }
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(sortedLeft.map((d) => d.date)) } : {})
  }
}

// ── B-2. 双Y轴多系列折线图（左轴多系列BRL + 右轴多系列USD） ──

export function buildDualAxisMultiLineChart(
  leftSeries: PriceSeries[],
  rightSeries: PriceSeries[],
  title?: string,
  meta?: ChartMeta,
  leftUnit?: string,
  rightUnit?: string
): EChartsCoreOption {
  // 使用 category 轴 + 日期并集，各 series 按日期映射（缺失=null，connectNulls=false）
  const allDatesSet = new Set<string>()
  for (const s of [...leftSeries, ...rightSeries]) {
    for (const d of s.data) allDatesSet.add(d.date)
  }
  const allDates = [...allDatesSet].sort()
  const freq = meta?.frequency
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
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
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
      data: allDates,
      axisLabel: {
        rotate: allDates.length > 30 ? 45 : 0,
        formatter: makeFrequencyLabelFormatter(freq)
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
    series: injectEmphasis([...leftChartSeries, ...rightChartSeries]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
  }
}

// ── B-3. B3 连续合约图（K线 + 成交量右轴 + 合约信息 tooltip） ──

export function buildB3ContinuousChart(
  group: B3ContractGroup,
  meta?: ChartMeta,
  priceUnit?: string,
  volUnit?: string
): EChartsCoreOption {
  const sorted = [...group.ohlc].sort((a, b) => a.date.localeCompare(b.date))
  const sortedVol = [...group.volume].sort((a, b) => a.date.localeCompare(b.date))

  if (!sorted.length) {
    return {
      xAxis: { type: 'category', data: [] },
      yAxis: [{ type: 'value' }, { type: 'value' }],
      series: []
    }
  }

  const isMultiYear = sorted.length > 24

  const priceAxisName = priceUnit ? `价格（${priceUnit}）` : '价格'
  const volAxisName = volUnit ? `成交量（${volUnit}）` : '成交量'

  const dateSymbolMap = new Map<string, string>()
  for (const cp of group.contractPoints) {
    dateSymbolMap.set(cp.date, cp.symbol)
  }

  const xAxisData = sorted.map((d) => d.date)

  const volValueMap = new Map<string, number>()
  for (const v of sortedVol) {
    volValueMap.set(v.date, v.value)
  }

  return {
    title: buildTitle(undefined, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      formatter: (params: any) => {
        if (!Array.isArray(params) || !params.length) return ''
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(rawDate, xAxisData)
        const symbol = dateSymbolMap.get(rawDate) || ''
        const lines = [`<strong>${tooltipDate}</strong>${symbol ? ` | 合约: ${symbol}` : ''}`]
        for (const p of params) {
          if (p.seriesType === 'candlestick') {
            const d = p.data
            lines.push(`开盘: ${d[1] != null ? d[1] : '--'} | 收盘: ${d[2] != null ? d[2] : '--'}`)
            lines.push(`最低: ${d[3] != null ? d[3] : '--'} | 最高: ${d[4] != null ? d[4] : '--'}`)
          } else {
            const v = p.value
            lines.push(
              `${p.marker} ${p.seriesName}: <strong>${v != null ? Number(v).toLocaleString('en-US', { maximumFractionDigits: 0 }) : '--'}</strong>`
            )
          }
        }
        return lines.join('<br/>')
      }
    },
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: {
        rotate: xAxisData.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: [
      {
        type: 'value',
        name: priceAxisName,
        scale: true,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      },
      {
        type: 'value',
        name: volAxisName,
        scale: true,
        alignTicks: true,
        axisLabel: { formatter: (v: number) => formatAxisValue(v) }
      }
    ],
    series: injectEmphasis([
      {
        name: group.label,
        type: 'candlestick',
        yAxisIndex: 0,
        data: sorted.map((d) => [d.open, d.close, d.low, d.high]),
        itemStyle: {
          color: cssVar('--art-error', '#ef4444'),
          color0: cssVar('--art-success', '#22c55e'),
          borderColor: cssVar('--art-error', '#ef4444'),
          borderColor0: cssVar('--art-success', '#22c55e')
        }
      },
      {
        name: '成交量',
        type: 'bar',
        yAxisIndex: 1,
        data: xAxisData.map((d) => volValueMap.get(d) ?? null),
        itemStyle: {
          color: cssVar('--art-warning-light', 'rgba(245, 158, 11, 0.3)')
        }
      }
    ]),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(xAxisData) } : {})
  }
}

// ── B-4. 堆叠折线图（多系列堆叠面积折线） ──

export function buildStackedLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta,
  yMin?: number,
  yMax?: number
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
        const rawDate = params[0].axisValue ?? ''
        const tooltipDate = formatTooltipDate(
          rawDate,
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
        lines.push('<hr style="margin:4px 0; border-color:var(--default-border)"/>')
        lines.push(`<span style="font-weight:600">合计: ${formatTooltipValue(total)}</span>`)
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
      data: formatXAxisLabels(firstData.map((d: any) => d.date)),
      axisLabel: {
        rotate: firstData.length > 30 ? 45 : 0,
        formatter: climateXAxisFormatter
      }
    },
    yAxis: {
      type: 'value',
      min: yMin,
      max: yMax,
      axisLabel: { formatter: (v: number) => formatAxisValue(v) }
    },
    series: injectEmphasis(
      series.map((s, i) => ({
        name: s.name,
        type: 'line' as const,
        stack: 'total',
        smooth: true,
        connectNulls: true,
        symbol: 'none',
        areaStyle: { opacity: 0.5, color: PALETTE[i % PALETTE.length] },
        lineStyle: { width: 1.5, color: PALETTE[i % PALETTE.length] },
        itemStyle: { color: PALETTE[i % PALETTE.length] },
        data: s.data.map((d) => d.value)
      }))
    ),
    grid: isMultiYear
      ? { ...ZOOM_GRID }
      : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear ? { dataZoom: createDataZoom(firstData.map((d) => d.date)) } : {})
  }
}

// ── B-5. 累计折线图（多系列，每个系列按时间累计叠加） ──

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
    for (const d of s.data) {
      allDatesSet.add(d.date)
    }
  }
  const allDates = Array.from(allDatesSet).sort()

  const isMultiYear = allDates.length > 24

  const seriesData: Array<{
    name: string
    cumulativeValues: number[]
  }> = series.map((s) => {
    const valueMap = new Map<string, number>()
    for (const d of s.data) {
      valueMap.set(d.date, d.value)
    }

    let runningTotal = 0
    const cumulativeValues: number[] = []
    for (const date of allDates) {
      const v = valueMap.get(date) || 0
      runningTotal += v
      cumulativeValues.push(runningTotal)
    }

    return {
      name: s.name,
      cumulativeValues
    }
  })

  return {
    title: buildTitle(title, meta),
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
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
      data: allDates,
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

// ── B-6. 简单单系列折线图 ──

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
    tooltip: {
      trigger: 'axis',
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
      data: dates,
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

// ── B-7. 横向柱状图 (Bar chart) ──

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

// ── B-8. 分组柱状图 (Grouped Bar chart) ──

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
