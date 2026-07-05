// @ts-nocheck
/**
 * 牛肉进口图表共享类型
 */
export interface ImportTimeSeries {
  name: string
  dates: string[]
  values: (number | null)[]
}

export interface SheetData {
  sheetName: string
  columns: string[]
  pivotRows: Record<string, unknown>[]
  unit: string
  frequency: string
}
