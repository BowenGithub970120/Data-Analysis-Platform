/**
 * USDA AMS LMR 活牛与盒装牛肉价格接口。
 *
 * 三条路由：cattle-prices、boxed-beef、boxed-beef-cuts。
 * createRawApi 不自动解包 `data`，后端 `data = { items } `，故本模块
 * 自带 `unwrapList` 集中处理解包（请求失败时 console.warn，不静默成空数组）。
 */

import type { AmsLmrBoxedBeefCutPoint } from '@/types/cattle-global'
import { api, buildQuery } from './core'
import type { LegacyApiResponse } from './core'

// ── AMS LMR 活牛与盒装牛肉价格 API ──────────────────────────────────────────

/** AMS LMR 活牛价格数据行 */
export interface AmsLmrCattlePriceRow {
  date: string
  quality_grade: string
  weight_range: string
  trade_type: string
  price_type: string
  avg_price_cwt: number
  avg_dress_pct: number
  head_count: number
  region: string
}

/** AMS LMR 盒装牛肉价格数据行 */
export interface AmsLmrBoxedBeefRow {
  date: string
  cutout_name: string
  quality_grade: string
  cut_type: string
  load_count: number
  avg_price_cwt: number
  change_prev_week: number
  change_prev_year: number
  region: string
}

/** AMS LMR API 路径 */
const AMS_LMR = {
  CATTLE_PRICES: '/ams-lmr/cattle-prices',
  BOXED_BEEF: '/ams-lmr/boxed-beef',
  BOXED_BEEF_CUTS: '/ams-lmr/boxed-beef-cuts'
} as const

/**
 * #2/#9 修复：统一解包 AMS LMR 列表端点的响应。
 *
 * 重要契约（已踩坑，见 NAMING_CONVENTION.md "createRawApi 响应解包"）：本项目
 * `createRawApi` 不自动解包 `data` 字段，后端 `ApiResponse.data = { items, ... }`，
 * 业务层必须显式取 `res.data.items`。此前曾误把整个 wrapper 当数组 `.map` → 静默失败、
 * tab 不渲染。此 helper 集中处理解包，并在请求失败时 console.warn（不再静默成空数组）。
 */
function unwrapList<T>(res: LegacyApiResponse<{ items: T[] }>, fallback: T[] = []): T[] {
  if (!res.success || !res.data) {
    if (!res.success) {
      console.warn('[cattle-global] AMS LMR 请求失败:', res.error)
    }
    return fallback
  }
  return res.data.items ?? fallback
}

/**
 * 获取 AMS LMR 活牛价格数据
 * GET /api/v1/cattle-global/ams-lmr/cattle-prices
 *
 * @param params - 可选日期范围 { start_date?, end_date? }
 * @returns 活牛价格数据数组
 */
export async function getAmsLmrCattlePrices(
  params: { start_date?: string; end_date?: string } = {}
): Promise<AmsLmrCattlePriceRow[]> {
  const res = await api.get<LegacyApiResponse<{ items: AmsLmrCattlePriceRow[] }>>(
    AMS_LMR.CATTLE_PRICES,
    buildQuery(params as Record<string, unknown>)
  )
  return unwrapList<AmsLmrCattlePriceRow>(res)
}

/**
 * 获取 AMS LMR 盒装牛肉价格数据
 * GET /api/v1/cattle-global/ams-lmr/boxed-beef
 *
 * @param params - 可选日期范围 { start_date?, end_date? }
 * @returns 盒装牛肉价格数据数组
 */
export async function getAmsLmrBoxedBeef(
  params: { start_date?: string; end_date?: string } = {}
): Promise<AmsLmrBoxedBeefRow[]> {
  const res = await api.get<LegacyApiResponse<{ items: AmsLmrBoxedBeefRow[] }>>(
    AMS_LMR.BOXED_BEEF,
    buildQuery(params as Record<string, unknown>)
  )
  return unwrapList<AmsLmrBoxedBeefRow>(res)
}

/** AMS LMR 盒装牛肉明细切块数据行（Choice/Select Cuts、Ground Beef、Trimmings 等）。
 *  #10 修复：与领域类型 AmsLmrBoxedBeefCutPoint 去重，统一为同一类型（single source），避免两处字段漂移。
 */
export type AmsLmrBoxedBeefCutRow = AmsLmrBoxedBeefCutPoint

/**
 * 获取 AMS LMR 盒装牛肉明细切块数据
 * GET /api/v1/cattle-global/ams-lmr/boxed-beef-cuts
 *
 * @param params - 可选日期范围与过滤 { start_date?, end_date?, section_name?, quality_grade? }
 * @returns 明细切块数据数组
 */
export async function getAmsLmrBoxedBeefCuts(
  params: {
    start_date?: string
    end_date?: string
    section_name?: string
    quality_grade?: string
  } = {}
): Promise<AmsLmrBoxedBeefCutRow[]> {
  const res = await api.get<LegacyApiResponse<{ items: AmsLmrBoxedBeefCutRow[] }>>(
    AMS_LMR.BOXED_BEEF_CUTS,
    buildQuery(params as Record<string, unknown>)
  )
  return unwrapList<AmsLmrBoxedBeefCutRow>(res)
}
