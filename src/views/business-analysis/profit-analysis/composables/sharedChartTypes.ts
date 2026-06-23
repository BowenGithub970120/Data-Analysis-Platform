import type { SeriesOption } from '@/plugins/echarts'
import type { BusinessRecord, CalculationResult } from '../utils/types'
import { getCssVar } from '@/utils/ui'

// ─── 基础类型 ────────────────────────────────────────────────────────────

export type NumberLike = number | string

export interface BusinessRawLike {
  netProfit?: NumberLike
  revenueBase?: NumberLike
  totalCost?: NumberLike
  fundProfitRate?: NumberLike
}

export interface BusinessDataLike extends Partial<BusinessRecord> {
  calculationDate?: string
  calculationDateDisplay?: string
  weightedAvgHoldingDays?: NumberLike
  revenueBase?: NumberLike
  clientServiceFeeRevenue?: NumberLike
  exchangeRateBenefit?: NumberLike
  otherFeesRevenue?: NumberLike
  warehouseFeesRevenue?: NumberLike
  _raw?: BusinessRawLike
  [key: string]: unknown
}

export type BusinessTableRow = CalculationResult & BusinessDataLike

export type EChartSeries = SeriesOption

// ─── 成本分析类型 ─────────────────────────────────────────────────────────

export interface CostItem {
  name: string
  amount: string
  percentage: string
  color: string
  type: '一次性' | '按次' | '时间函数'
  displayValue?: string
}

// ─── 利润构成类型 ─────────────────────────────────────────────────────────

export interface ProfitBreakdownItem {
  name: string
  amount: string
  percentage: string
  color: string
  description: string
}

export interface ProfitCompositionPoint {
  date: string
  netProfit: number
  fundRevenue: number
  actualNetProfit: number
  clientServiceFeeRevenue: number
  exchangeRateBenefit: number
  otherFeesRevenue: number
  warehouseFeesRevenue: number
  fundCost: number
}

export interface TooltipSeriesParam {
  axisValue: string | number
  value: number
  color: string
  seriesName: string
  dataIndex: number
}

// ─── 交易频次类型 ─────────────────────────────────────────────────────────

export interface FrequencyMetricPoint {
  n: number
  tradingCost: number
  netProfit: number
  netProfitRate: number
  grossMargin: number
  fundProfitRate: number
  revenue: number
}

export type FrequencyMetricKey = Exclude<
  keyof FrequencyMetricPoint,
  'n' | 'tradingCost' | 'netProfit'
>

// ─── 图表工具 ──────────────────────────────────────────────────────────────

/** 根据总天数计算初始缩放百分比，用于 dataZoom 配置 */
export const calculateInitialZoomEnd = (totalDays: number, displayDays = 30) => {
  if (totalDays <= displayDays) return 100
  return (displayDays / totalDays) * 100
}

export interface FreqParams {
  clientServiceFeeRate: number
  fundAssessmentRate: number
  avgFundOccupation: number
  annualSpreadIncome: number
  breakEvenN: number
  baseNetProfit: number
  baseRevenue: number
  baseTotalCost: number
  baseFundProfitRate: number
  c: number
}

// ─── 工具函数 ─────────────────────────────────────────────────────────────

/** 规范化 ECharts tooltip params */
export const normalizeTooltipParams = (params: unknown): TooltipSeriesParam[] => {
  if (!Array.isArray(params)) return []

  return params.map((item) => {
    const record = item as Record<string, unknown>
    const rawValue = Array.isArray(record.value) ? record.value.at(-1) : record.value
    const numericValue = typeof rawValue === 'number' ? rawValue : Number(rawValue ?? 0)

    return {
      axisValue:
        typeof record.axisValue === 'string' || typeof record.axisValue === 'number'
          ? record.axisValue
          : '',
      value: Number.isFinite(numericValue) ? numericValue : 0,
      color: typeof record.color === 'string' ? record.color : '#000',
      seriesName: typeof record.seriesName === 'string' ? record.seriesName : '',
      dataIndex: typeof record.dataIndex === 'number' ? record.dataIndex : 0
    }
  })
}

/** 解析金额字符串，移除千位分隔符 */
export const parseAmount = (value: string | number | null | undefined): number => {
  if (typeof value === 'number') return value
  if (!value) return 0
  return parseFloat(String(value).replace(/,/g, ''))
}

/** 获取当前主题色 */
export const getThemeColor = () => getCssVar('--el-color-primary').trim() || '#5D87FF'

/** 主题色转 rgba */
export const getThemeColorAlpha = (alpha: number) => {
  const color = getThemeColor()
  const hex = color.replace('#', '')
  const r = parseInt(hex.substring(0, 2), 16)
  const g = parseInt(hex.substring(2, 4), 16)
  const b = parseInt(hex.substring(4, 6), 16)
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}
