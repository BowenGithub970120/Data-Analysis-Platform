/**
 * USDA ERS / NASS 年报类数据接口。
 *
 * 三条路由：ERS Feed Grains Yearbook 饲料谷物、ERS Livestock Outlook 畜牧展望、
 * NASS Cattle Inventory 牛只存栏。
 */

import type { ApiResponse as SharedApiResponse } from '@/types/api'
import { api, API, buildQuery } from './core'

// ── P2: ERS Feed Grains + ERS Livestock Outlook + NASS Cattle Inventory ──

/** ERS Feed Grains API 响应 */
export interface ErsFeedGrainsResponse extends SharedApiResponse<
  Array<{
    id: number
    commodity: string
    metric: string
    unit: string
    year: number
    value: number
    source_url: string
    fetched_at: string
  }>
> {
  success: boolean
  series: Record<string, Array<{ year: number; value: number; unit: string }>>
  commodities: string[]
  metrics: string[]
  total: number
}

/** ERS Livestock Outlook API 响应 */
export interface ErsLivestockOutlookResponse extends SharedApiResponse<
  Array<{
    id: number
    category: string
    metric: string
    unit: string
    year: number
    quarter: string
    value: number
    is_forecast: boolean
    source_url: string
    fetched_at: string
  }>
> {
  success: boolean
  series: Record<
    string,
    Array<{
      year: number
      quarter: string
      metric: string
      value: number
      unit: string
      is_forecast: boolean
    }>
  >
  categories: string[]
  total: number
}

/** NASS Cattle Inventory API 响应 */
export interface NassCattleInventoryResponse extends SharedApiResponse<
  Array<{
    id: number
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
    inserted_at: string
  }>
> {
  success: boolean
  series: Record<string, Array<{ year: number; value: number; unit: string }>>
  total: number
}

/**
 * 获取 USDA ERS Feed Grains Yearbook 饲料谷物数据
 * GET /api/v1/cattle-global/ers-feed-grains/
 */
export async function getErsFeedGrains(
  params: { commodity?: string; metric?: string; start_year?: number; end_year?: number } = {}
): Promise<ErsFeedGrainsResponse> {
  return api.get<ErsFeedGrainsResponse>(
    API.ERS_FEED_GRAINS,
    buildQuery(params as Record<string, unknown>)
  )
}

/**
 * 获取 USDA ERS Livestock Outlook 牛肉展望数据
 * GET /api/v1/cattle-global/ers-livestock-outlook/
 */
export async function getErsLivestockOutlook(
  params: {
    category?: string
    year?: number
    is_forecast?: number
    start_year?: number
    end_year?: number
  } = {}
): Promise<ErsLivestockOutlookResponse> {
  return api.get<ErsLivestockOutlookResponse>(
    API.ERS_LIVESTOCK_OUTLOOK,
    buildQuery(params as Record<string, unknown>)
  )
}

/**
 * 获取 USDA NASS Cattle Inventory 牛只存栏数据
 * GET /api/v1/cattle-global/nass-cattle-inventory/
 */
export async function getNassCattleInventory(
  params: { start_year?: number; end_year?: number; statisticcat_desc?: string } = {}
): Promise<NassCattleInventoryResponse> {
  return api.get<NassCattleInventoryResponse>(
    API.NASS_CATTLE_INVENTORY,
    buildQuery(params as Record<string, unknown>)
  )
}
