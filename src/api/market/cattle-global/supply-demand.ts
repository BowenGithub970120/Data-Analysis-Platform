/**
 * 全球供需平衡数据接口：FAO 各国牛肉供需 + USDA WASDE 供需报告。
 *
 * FAO 侧走 `/fao/supply-demand`；WASDE 侧走 commodities / metrics /
 * data / stock-to-use 四条路由。
 */

import type { FaoSupplyDemandPoint } from '@/types/cattle-global'
import type {
  WasdeDataPoint,
  WasdeStockToUsePoint,
  WasdeApiResponse
} from '@/types/cattle-global/wasde'
import { api, API, buildQuery } from './core'
import type { LegacyApiResponse } from './core'

// ── FAO 供需平衡 API ──────────────────────────────────────────────────────────

/** FAO 供需平衡 API 响应 */
interface FaoSupplyDemandResponse extends LegacyApiResponse<FaoSupplyDemandPoint[]> {
  success: boolean
}

/**
 * 获取 FAO 各国牛肉供需平衡数据
 * GET /api/v1/cattle-global/fao/supply-demand
 *
 * @param params - 可选年份范围 { start_year?, end_year? }
 * @returns FaoSupplyDemandPoint 数组
 */
export async function getFaoSupplyDemand(
  params: { start_year?: number; end_year?: number } = {}
): Promise<FaoSupplyDemandPoint[]> {
  const queryParams: Record<string, string | number> = {}
  if (params.start_year !== undefined) queryParams.start_year = params.start_year
  if (params.end_year !== undefined) queryParams.end_year = params.end_year
  const res = await api.get<FaoSupplyDemandResponse>(
    API.FAO_SUPPLY_DEMAND,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data
}

// ── WASDE 供需报告 API ─────────────────────────────────────────────────────────

/** WASDE 品种列表响应 */
interface WasdeCommoditiesData {
  commodities: string[]
}

/** WASDE 指标列表响应 */
interface WasdeMetricsData {
  commodity: string
  metrics: string[]
}

/** WASDE 数据查询响应 */
interface WasdeDataQueryData {
  data: WasdeDataPoint[]
  commodities: string[]
  metrics: string[]
  total: number
}

/** WASDE 库存消费比响应 */
interface WasdeStockToUseData {
  data: WasdeStockToUsePoint[]
  commodity: string
  total: number
}

/**
 * 获取 WASDE 已采集的品种列表
 * GET /wasde/commodities
 */
export async function getWasdeCommodities(): Promise<string[]> {
  const res = await api.get<WasdeApiResponse<WasdeCommoditiesData>>(API.WASDE_COMMODITIES)
  return res.data?.commodities ?? []
}

/**
 * 获取指定品种的指标列表
 * GET /wasde/metrics/{commodity}
 */
export async function getWasdeMetrics(commodity: string): Promise<string[]> {
  const res = await api.get<WasdeApiResponse<WasdeMetricsData>>(API.WASDE_METRICS(commodity))
  return res.data?.metrics ?? []
}

/**
 * 查询 WASDE 供需数据
 * GET /wasde/data
 */
export async function getWasdeData(
  params: {
    commodity?: string
    metric?: string
    start_date?: string
    end_date?: string
  } = {}
): Promise<WasdeDataPoint[]> {
  const res = await api.get<WasdeApiResponse<WasdeDataQueryData>>(
    API.WASDE_DATA,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

/**
 * 获取 WASDE 库存消费比
 * GET /wasde/stock-to-use/{commodity}
 */
export async function getWasdeStockToUse(commodity: string): Promise<WasdeStockToUsePoint[]> {
  const res = await api.get<WasdeApiResponse<WasdeStockToUseData>>(
    API.WASDE_STOCK_TO_USE(commodity)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}
