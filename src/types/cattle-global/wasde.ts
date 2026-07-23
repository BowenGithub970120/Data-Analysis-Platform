/**
 * WASDE (USDA 月度供需报告) 类型定义
 *
 * 数据源：USDA WASDE 月度报告，覆盖玉米/大豆/豆粕/小麦。
 * 端点: /api/v1/cattle-global/wasde/*
 */

/** WASDE 供需数据点 */
export interface WasdeDataPoint {
  date: string
  commodity: string
  region?: string
  metric: string
  value: number
  unit: string
}

/** WASDE 库存消费比数据点 */
export interface WasdeStockToUsePoint {
  date: string
  ending_stocks: number
  consumption: number
  ratio: number | null
}

/** WASDE API 统一响应 */
export interface WasdeApiResponse<T> {
  success: boolean
  data: T | null
  error?: string
}
