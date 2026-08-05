/**
 * ECharts 共享基础配置（常量、辅助函数、类型）
 * ===============================================
 * 从 echarts-builder.ts 提取，供各图表模块引用。
 * 不依赖任何子模块，子模块单向依赖本文件。
 */

import type { EChartsCoreOption } from 'echarts/core'
import type { ChartMeta, PricePoint, OHLCPoint } from '@/types/cattle-global'
import { detectFrequency, formatDateLabel } from '../country-aggregator'

// ═══════════════════════════════════════════════════════════════
// 类型定义
// ═══════════════════════════════════════════════════════════════

/**
 * B3 连续合约组（PR-2 引入，用于 B3 期货 K 线 + 成交量右轴图）
 */
export interface B3ContractGroup {
  monthCode: string
  label: string
  ohlc: OHLCPoint[]
  volume: PricePoint[]
  contractPoints: Array<{ date: string; symbol: string }>
}

// ═══════════════════════════════════════════════════════════════
// 常量
// ═══════════════════════════════════════════════════════════════

/** 列名前缀剥离列表（大小写不敏感） */
export const STRIP_PREFIXES: string[] = [
  'brl_',
  'usd_',
  'magyp_',
  'eur_',
  'cny_',
  'jpy_',
  'aud_',
  'nzd_'
]

/** ECharts series emphasis 默认配置 — 高密度序列 hover 时禁用 emphasis 状态切换，
 *  锁定 scale 防止 symbol/线宽放大，并通过 injectEmphasis 继承 normal 下的 lineStyle/itemStyle/areaStyle */
export const SERIES_EMPHASIS = { focus: 'series' as const, scale: false }

/** 默认 Grid 配置 */
export const DEFAULT_GRID = {
  top: 40,
  right: 20,
  bottom: 30,
  left: 50,
  containLabel: true
} as const

/** 含 dataZoom 的 Grid 配置 */
export const ZOOM_GRID = { top: 40, right: 20, bottom: 80, left: 50, containLabel: true } as const

/** 迷你图 Grid 配置 */
export const MINI_GRID = { top: 10, right: 10, bottom: 10, left: 10 } as const

/**
 * 数据周期范围（与 cattle-global 顶部"数据周期"控件一致）。
 * start / end 为日期字符串，格式可为 YYYY / YYYY-MM / YYYY-QN / YYYY-MM-DD。
 */
export interface PeriodRange {
  start: string
  end: string
}

/** 低饱和度多系列调色板 */
export const PALETTE = [
  '#5B8FF9',
  '#85A5FF',
  '#B4C6FF',
  '#5AD8A6',
  '#87E8DE',
  '#B5F5EC',
  '#F6903D',
  '#FFBA7C',
  '#FFE0C7',
  '#9270CA',
  '#B49FDF',
  '#D8C5F4',
  '#6DC284',
  '#95DEA3',
  '#C6EBD3',
  '#F66C6C',
  '#FF9F9F',
  '#FFD8D8',
  '#F6BD16',
  '#FAD870',
  '#FFF1C4'
] as const

/** 月份名到索引映射 */
export const MONTH_NAME_TO_IDX: Record<string, number> = {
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

// ═══════════════════════════════════════════════════════════════
// 辅助函数
// ═══════════════════════════════════════════════════════════════

/** 给 series 数组统一注入 emphasis。
 *  对于 >=3 条线的多系列图，注入 emphasis 使非 hover 系列变淡（focus:'series'），
 *  同时继承每条线的 normal 样式（lineStyle/itemStyle/areaStyle），防止 hover 时
 *  ECharts 回退到默认值导致"折线消失"或线宽跳动。 */
export function injectEmphasis(series: any[] | undefined): any[] {
  if (!series) return []
  if (series.length <= 2) return series
  return series.map((s) => {
    if (!s) return s
    const emphasis: any = { ...SERIES_EMPHASIS }
    // 继承 normal 样式，防止 emphasis 状态回退到默认值（透明/0宽）
    if (s.lineStyle) emphasis.lineStyle = { ...s.lineStyle }
    if (s.itemStyle) emphasis.itemStyle = { ...s.itemStyle }
    if (s.areaStyle) emphasis.areaStyle = { ...s.areaStyle }
    return { ...s, emphasis: s.emphasis ? { ...emphasis, ...s.emphasis } : emphasis }
  })
}

/**
 * 计算数据周期范围在 x 轴上的 dataZoom 百分比窗口。
 *
 * 语义：数据**全量**显示，dataZoom 默认窗口被限制到周期范围（用户可拖动查看窗口外数据）。
 * 使用 parseDateValue 解析日期，兼容 YYYY / YYYY-MM / YYYY-QN / YYYY-MM-DD（禁止 new Date('2020-Q1') 会返回 NaN）。
 *
 * 映射规则：
 * - startIdx = 第一个 >= range.start 的日期索引
 * - endIdx   = 最后一个 <= range.end 的日期索引
 * - start = round(startIdx/(len-1)*100)，end = round(endIdx/(len-1)*100)，clamp 到 [0,100] 且 start<=end
 *
 * 回退条件（返回 null，由调用方走"最近10年"默认窗口）：
 * - range 为空 / 缺 start 或 end
 * - dates 为空或全部无法解析
 * - 周期与数据无交集（找不到任何落在窗口内的点，含 startIdx > endIdx）
 *
 * @param dates - x 轴全量日期数组（已按时间升序）
 * @param range - 可选的数据周期范围；不传或为 null 时返回 null
 * @returns 百分比窗口 { start, end }；无交集/输入无效时返回 null
 */
export function computePeriodZoomPercent(
  dates: string[],
  range?: PeriodRange | null
): { start: number; end: number } | null {
  if (!range || !range.start || !range.end || dates.length === 0) return null

  const rangeStart = parseDateValue(range.start)
  const rangeEnd = parseDateValue(range.end)
  if (!rangeStart || !rangeEnd || rangeStart.getTime() > rangeEnd.getTime()) return null

  // 解析全量日期（兼容各种格式），过滤无法解析的项
  const entries: Array<{ time: number; idx: number }> = []
  dates.forEach((d, idx) => {
    const parsed = parseDateValue(d)
    if (parsed && !isNaN(parsed.getTime())) {
      entries.push({ time: parsed.getTime(), idx })
    }
  })
  if (entries.length === 0) return null

  const startTime = rangeStart.getTime()
  const endTime = rangeEnd.getTime()

  // 最小索引 = 第一个 >= start 的日期；最大索引 = 最后一个 <= end 的日期
  let startIdx: number | null = null
  let endIdx: number | null = null
  for (const e of entries) {
    if (e.time >= startTime && (startIdx === null || e.idx < startIdx)) startIdx = e.idx
    if (e.time <= endTime && (endIdx === null || e.idx > endIdx)) endIdx = e.idx
  }
  if (startIdx === null || endIdx === null || startIdx > endIdx) return null

  // 单点数据：整窗显示（避免除零）
  if (dates.length <= 1) return { start: 0, end: 100 }

  let start = Math.round((startIdx / (dates.length - 1)) * 100)
  let end = Math.round((endIdx / (dates.length - 1)) * 100)
  start = Math.max(0, Math.min(100, start))
  end = Math.max(0, Math.min(100, end))
  if (start > end) start = end

  return { start, end }
}

/**
 * 根据数据日期范围创建 dataZoom 配置。
 *
 * @param dates - x 轴全量日期数组
 * @param range - 可选的数据周期范围；有 range 且与数据有交集时用周期窗口，
 *                不传或周期与数据无交集时回退默认"最近10年"窗口（向后兼容，行为不变）。
 */
export function createDataZoom(
  dates: string[],
  range?: PeriodRange | null
): Array<Record<string, unknown>> {
  const period = computePeriodZoomPercent(dates, range)
  if (period) {
    return [
      { type: 'slider', start: period.start, end: period.end, bottom: 30, height: 16 },
      { type: 'inside', start: period.start, end: period.end }
    ]
  }
  // ── 回退：最近 10 年窗口（保持原有行为不变）──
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
export function cssVar(name: string, fallback: string): string {
  if (typeof document === 'undefined') return fallback
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
}

/** 数值格式化（千分位） */
export function formatAxisValue(v: number): string {
  if (v == null || isNaN(v)) return ''
  return v.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

/** tooltip 数值格式化（千分位，null safe） */
export function formatTooltipValue(v: unknown): string {
  if (v == null || v === '') return '--'
  const n = Number(v)
  if (isNaN(n)) return '--'
  return n.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

/** 根据数据频率格式化 xAxis label */
export function formatXAxisLabels(dates: string[]): string[] {
  const freq = detectFrequency(dates)
  if (freq === 'day') return dates
  return dates.map((d) => formatDateLabel(d, freq))
}

/** tooltip 显示的日期标签（纯日期格式，不含年/月/日中文字符） */
export function formatTooltipDate(d: string, dates: string[]): string {
  if (!d) return ''
  const freq = detectFrequency(dates)
  return formatDateLabel(d, freq)
}

/** 将 ChartMeta 转换为 title.subtext 文本 */
export function metaToSubtext(meta?: ChartMeta): string | undefined {
  if (!meta) return undefined
  return `频率: ${meta.frequency} | 数据源: ${meta.source} | 单位: ${meta.unit}`
}

/** 构建标题（当前不写入 option，保留向后兼容） */
export function buildTitle(_title?: string, _meta?: ChartMeta): EChartsCoreOption['title'] {
  return undefined
}

/** 剥离列名前缀，生成更友好的系列名称 */
export function formatSeriesName(rawName: string): string {
  let name = rawName
  for (const prefix of STRIP_PREFIXES) {
    if (name.toLowerCase().startsWith(prefix)) {
      name = name.slice(prefix.length)
      break
    }
  }
  return name
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(' ')
}

/** 安全解析日期值 */
export function parseDateValue(value: unknown): Date | null {
  if (value === null || value === undefined) return null
  if (value instanceof Date) {
    return isNaN(value.getTime()) ? null : value
  }
  const str = String(value).trim()
  if (!str) return null
  const isoDate = new Date(str)
  if (!isNaN(isoDate.getTime())) return isoDate
  if (/^\d{4}$/.test(str)) return new Date(Number(str), 0, 1)
  const monthMatch = str.match(/^(\d{4})-?(\d{2})$/)
  if (monthMatch) return new Date(Number(monthMatch[1]), Number(monthMatch[2]) - 1, 1)
  const quarterMatch = str.match(/^(\d{4})[-\s]?Q([1-4])$/i)
  if (quarterMatch) {
    const year = Number(quarterMatch[1])
    const q = Number(quarterMatch[2])
    // 季度末月：Q1→Mar(2), Q2→Jun(5), Q3→Sep(8), Q4→Dec(11)
    return new Date(year, q * 3 - 1, 1)
  }
  const qReverseMatch = str.match(/^Q([1-4])[-\s]?(\d{4})$/i)
  if (qReverseMatch) {
    const q = Number(qReverseMatch[1])
    const year = Number(qReverseMatch[2])
    return new Date(year, q * 3 - 1, 1)
  }
  const ptQuarterMatch = str.match(/^(\d+)[ºª°]?\s*trimestre\s+(\d{4})$/i)
  if (ptQuarterMatch) {
    const q = Number(ptQuarterMatch[1])
    const year = Number(ptQuarterMatch[2])
    if (q >= 1 && q <= 4) return new Date(year, q * 3 - 1, 1)
  }
  const asAtMatch = str.match(/^as\s+at\s+(\w+)\s+(\d{1,2}),?\s+(\d{4})$/i)
  if (asAtMatch) {
    const monthName = asAtMatch[1].toLowerCase()
    const day = Number(asAtMatch[2])
    const year = Number(asAtMatch[3])
    const monthIdx = MONTH_NAME_TO_IDX[monthName]
    if (monthIdx !== undefined) return new Date(year, monthIdx, day)
  }
  return null
}

/** 从二维数组中提取指定列索引的数据 */
export function extractColumnData(
  rows: any[][],
  colIndex: number
): Array<{ value: unknown; rowIndex: number }> {
  return rows.map((row, rowIndex) => ({
    value: row[colIndex] ?? null,
    rowIndex
  }))
}

/** 按时间列排序行数据 */
export function sortByTime(timeData: Array<{ value: unknown; rowIndex: number }>): number[] {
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

/**
 * xAxis label formatter — 根据值格式自动判断精度
 *
 * 输入值来自 formatXAxisLabels 的结果，已是按频率格式化好的标签：
 *   - YYYY-MM-DD → 日度 → 保留完整日期
 *   - YYYY-MM    → 月度/季度 → 保留 YYYY-MM（季度为末月：Q1→03, Q2→06, Q3→09, Q4→12）
 *   - YYYY       → 年度 → 保留 YYYY
 *
 * 历史兼容：YYYY-MM-DD 中全年只有 01-01 一种日期的 → 视为年度（YYYY）
 */
export function climateXAxisFormatter(value: string): string {
  if (!value) return ''

  // 已经是纯年份：直接返回
  if (/^\d{4}$/.test(value)) return value

  // 已经是 YYYY-QN 格式：直接返回
  if (/^\d{4}-Q[1-4]$/.test(value)) return value

  // YYYY-MM-DD 完整日期
  const fullMatch = value.match(/^(\d{4})-(\d{2})-(\d{2})$/)
  if (fullMatch) {
    const [, y, mm, dd] = fullMatch
    // 只有 01-01 → 大概率是年度数据被 normDate 写成了 YYYY-01-01
    if (mm === '01' && dd === '01') return y
    // 其他：完整日期 → 保留 YYYY-MM-DD
    return value
  }

  // YYYY-MM 格式：月度或季度（季度已转为末月）→ 保留
  if (/^\d{4}-\d{2}$/.test(value)) return value

  // 兜底：slice(0, 7) 历史行为
  return value.slice(0, 7)
}

/** 根据数据频率返回 ECharts xAxis label 格式化函数 */
export function makeFrequencyLabelFormatter(frequency?: string): (value: string) => string {
  return (value: string) => {
    if (frequency === '年度') return value.slice(0, 4)
    if (frequency === '季度') return value.slice(0, 7)
    if (frequency === '月度') return value.slice(0, 7)
    if (frequency === '日度') return value.slice(0, 10)
    return value
  }
}
