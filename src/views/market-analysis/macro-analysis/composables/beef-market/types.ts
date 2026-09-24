/**
 * useBeefMarketAnalysis 拆分模块 — 公共类型定义
 */

export interface MacroTimeSeries {
  factorName: string
  dates: string[]
  values: (number | null)[]
  unit?: string
  source?: string
}

export interface ChartGroup {
  title: string
  factorNames: string[]
  yAxisName?: string
  yAxisFormatter?: (val: number) => string
  tooltipFormatter?: (params: Record<string, unknown>) => string
  tooltipValuePrecision?: number
  /** 子图分组（用于屠宰量多图并列），每组 { title, factorNames } */
  subGroups?: { title: string; factorNames: string[] }[]
}
