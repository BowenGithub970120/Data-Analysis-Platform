/**
 * Cattle Global 气候 / 干旱 / GRACE 数据接口。
 *
 * 包含 Cold Storage、CFTC COT、NASS 作物进度三条 climate-extra 路由，
 * US Drought Monitor 干旱监测，以及 GRACE 陆地水储量（regions / series /
 * summary / trend）。
 */

import type { ApiResponse as SharedApiResponse } from '@/types/api'
import { api, API, buildQuery } from './core'
import type { LegacyApiResponse } from './core'

// ── Phase 1: 气候额外数据 API ──

/** 气候额外数据通用响应 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export interface ClimateExtraResponse<T = any> extends SharedApiResponse<T> {
  success: boolean
}

// ── T03: Cold Storage 冻肉库存 API ──

/** Cold Storage API 响应 */
export interface ColdStorageResponse extends SharedApiResponse<
  Array<{
    year: number
    period_type: string
    period_desc: string
    commodity_desc: string
    short_desc: string
    statisticcat_desc: string
    unit_desc: string
    value: number
    state_name: string
    state_alpha: string
    reference_period_desc: string
  }>
> {
  success: boolean
  series: Record<string, Array<{ date: string; value: number; unit: string }>>
  commodities: string[]
  total: number
}

/**
 * 获取 USDA NASS Cold Storage 冻肉库存月度数据
 * GET /api/v1/cattle-global/cold-storage/
 */
export async function getColdStorage(
  params: { start?: string; end?: string; commodity?: string } = {}
): Promise<ColdStorageResponse> {
  return api.get<ColdStorageResponse>(
    API.COLD_STORAGE,
    buildQuery(params as Record<string, unknown>)
  )
}

/**
 * 获取 CFTC COT 持仓报告数据
 * GET /api/v1/cattle-global/climate/cftc-cot
 */
export async function getCftcCot(
  params: { commodity?: string; start?: string; end?: string } = {}
): Promise<ClimateExtraResponse> {
  return api.get<ClimateExtraResponse>(API.CFTC_COT, buildQuery(params as Record<string, unknown>))
}

/**
 * 获取 NASS 作物进度数据
 * GET /api/v1/cattle-global/climate/nass-crop
 */
export async function getNassCropProgress(
  params: { commodity?: string; stage?: string; states?: string; start?: string; end?: string } = {}
): Promise<ClimateExtraResponse> {
  return api.get<ClimateExtraResponse>(API.NASS_CROP, buildQuery(params as Record<string, unknown>))
}
// ── US Drought Monitor ───────────────────────────────────────────────────────────

/** 干旱监测数据行（与后端 /us-drought/monitor 返回格式匹配） */
export interface DroughtMonitorRow {
  date: string
  d0: number
  d1: number
  d2: number
  d3: number
  d4: number
  none: number
  population_affected?: number
  area_sqmi?: number
  total_area_pct?: number
}

/** US Drought Monitor API 路径 */
const DROUGHT = {
  MONITOR: '/us-drought/monitor'
} as const

/**
 * 获取 US Drought Monitor 干旱监测数据（按日期透视）
 * GET /api/v1/cattle-global/us-drought/monitor
 *
 * @param params - 可选日期范围 { start_date?, end_date? }
 * @returns DroughtMonitorRow 数组
 */
export async function getDroughtMonitor(
  params: { start_date?: string; end_date?: string } = {}
): Promise<DroughtMonitorRow[]> {
  const res = await api.get<LegacyApiResponse<DroughtMonitorRow[]>>(
    DROUGHT.MONITOR,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data
}
// ── GRACE ─────────────────────────────────────────────────────────────────────────

/**
 * 获取 GRACE 牧区列表
 * GET /grace/regions
 */
export async function getGraceRegions(): Promise<string[]> {
  const res = await api.get<{ success: boolean; data: { regions: string[] } }>(API.GRACE_REGIONS)
  if (!res.success || !res.data) return []
  return res.data.regions ?? []
}

/**
 * 查询 TWS 异常时序数据
 * GET /grace/series
 */
export async function getGraceSeries(
  params: {
    region?: string
    start_date?: string
    end_date?: string
  } = {}
): Promise<Record<string, unknown>[]> {
  const res = await api.get<{ success: boolean; data: { data: Record<string, unknown>[] } }>(
    API.GRACE_SERIES,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

/**
 * 获取 TWS 汇总统计
 * GET /grace/summary
 */
export async function getGraceSummary(): Promise<Record<string, unknown>[]> {
  const res = await api.get<{ success: boolean; data: { data: Record<string, unknown>[] } }>(
    API.GRACE_SUMMARY
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

/**
 * 获取 TWS 趋势
 * GET /grace/trend/{region}
 */
export async function getGraceTrend(region: string, months = 60): Promise<Record<string, unknown>> {
  const res = await api.get<{ success: boolean; data: Record<string, unknown> }>(
    `${API.GRACE_TREND(region)}?months=${months}`
  )
  if (!res.success || !res.data) return {}
  return res.data
}
