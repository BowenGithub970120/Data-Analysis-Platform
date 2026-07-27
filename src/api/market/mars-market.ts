/**
 * MARS 市场数据 API 层
 * =====================
 * 封装 USDA AMS MARS 6 个 Slug 数据查询接口。
 *
 * 端点映射：
 *   GET /boxed-beef/cutout            → getBoxedBeefCutout(params)
 *   GET /feeder-cattle/prices         → getFeederCattlePrices(params)
 *   GET /weekly-slaughter             → getWeeklySlaughter(params)
 *   GET /feedlot-cost                 → getFeedlotCost(params)
 *   GET /direct-slaughter             → getDirectSlaughter(params)
 *   GET /daily-summary                → getDailySummary(params)
 */

import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

// ── 类型定义 ────────────────────────────────────────────────────────────────────

/** 单条 Boxed Beef 分割肉价格数据点 */
export interface BoxedBeefCutoutItem {
  report_date: string
  cutout_name: string
  cutout_type: string
  price_type: string
  price_dollars_per_cwt: number
  load_count: number
  change_prev_day: number | null
  change_week_ago: number | null
  change_year_ago: number | null
}

/** 分组后的 Boxed Beef series 点 */
export interface BoxedBeefSeriesPoint {
  date: string
  value: number
  load_count: number
}

/** Boxed Beef Cutout API 响应 */
export interface BoxedBeefCutoutResponse extends ApiResponse<BoxedBeefCutoutItem[]> {
  success: boolean
  series: Record<string, BoxedBeefSeriesPoint[]>
  cutout_names: string[]
  total: number
}

/** 单条 Feeder Cattle 拍卖价格数据点 */
export interface FeederCattlePriceItem {
  report_date: string
  state: string
  weight_class: string
  price_type: string
  price_dollars_per_cwt: number
  head_count: number
  change_prev_week: number | null
  change_week_ago: number | null
  change_year_ago: number | null
}

/** 分组后的 Feeder Cattle series 点 */
export interface FeederCattleSeriesPoint {
  date: string
  value: number
  head_count: number
  state: string
}

/** Feeder Cattle Prices API 响应 */
export interface FeederCattlePricesResponse extends ApiResponse<FeederCattlePriceItem[]> {
  success: boolean
  series: Record<string, FeederCattleSeriesPoint[]>
  weight_classes: string[]
  total: number
}

/** 单条 Weekly Slaughter 数据点 */
export interface WeeklySlaughterItem {
  report_date: string
  species: string
  category: string
  head_count: number
  change_prev_week: number | null
  change_prev_year: number | null
}

/** 分组后的 Weekly Slaughter series 点 */
export interface WeeklySlaughterSeriesPoint {
  date: string
  value: number
  species: string
}

/** Weekly Slaughter API 响应 */
export interface WeeklySlaughterResponse extends ApiResponse<WeeklySlaughterItem[]> {
  success: boolean
  series: Record<string, WeeklySlaughterSeriesPoint[]>
  categories: string[]
  total: number
}

/** 单条 Feedlot Cost 数据点 */
export interface FeedlotCostItem {
  report_date: string
  cost_type: string
  cost_category: string
  cost_dollars_per_head: number
  cost_dollars_per_cwt: number
  change_prev_week: number | null
  change_prev_year: number | null
}

/** 分组后的 Feedlot Cost series 点 */
export interface FeedlotCostSeriesPoint {
  date: string
  value: number
  value_per_cwt: number
  cost_category: string
}

/** Feedlot Cost API 响应 */
export interface FeedlotCostResponse extends ApiResponse<FeedlotCostItem[]> {
  success: boolean
  series: Record<string, FeedlotCostSeriesPoint[]>
  cost_types: string[]
  total: number
}

// ── API 函数 ────────────────────────────────────────────────────────────────────

/**
 * 获取 USDA MARS Boxed Beef Cutout 分割肉价格
 * GET /api/v1/cattle-global/boxed-beef/cutout
 */
export async function getBoxedBeefCutout(
  params: { start?: string; end?: string } = {}
): Promise<BoxedBeefCutoutResponse> {
  const query: Record<string, string> = {}
  if (params.start) query.start = params.start
  if (params.end) query.end = params.end
  return api.get<BoxedBeefCutoutResponse>('/boxed-beef/cutout', query)
}

/**
 * 获取 USDA MARS Feeder Cattle 育肥牛拍卖价格
 * GET /api/v1/cattle-global/feeder-cattle/prices
 */
export async function getFeederCattlePrices(
  params: { start?: string; end?: string; weight_class?: string } = {}
): Promise<FeederCattlePricesResponse> {
  const query: Record<string, string> = {}
  if (params.start) query.start = params.start
  if (params.end) query.end = params.end
  if (params.weight_class) query.weight_class = params.weight_class
  return api.get<FeederCattlePricesResponse>('/feeder-cattle/prices', query)
}

/**
 * 获取 USDA MARS Weekly Slaughter 周度屠宰数据
 * GET /api/v1/cattle-global/weekly-slaughter
 */
export async function getWeeklySlaughter(
  params: { start?: string; end?: string } = {}
): Promise<WeeklySlaughterResponse> {
  const query: Record<string, string> = {}
  if (params.start) query.start = params.start
  if (params.end) query.end = params.end
  return api.get<WeeklySlaughterResponse>('/weekly-slaughter', query)
}

/**
 * 获取 USDA MARS Feedlot Cost 育肥成本数据
 * GET /api/v1/cattle-global/feedlot-cost
 */
export async function getFeedlotCost(
  params: { start?: string; end?: string } = {}
): Promise<FeedlotCostResponse> {
  const query: Record<string, string> = {}
  if (params.start) query.start = params.start
  if (params.end) query.end = params.end
  return api.get<FeedlotCostResponse>('/feedlot-cost', query)
}

/** Direct Slaughter 后端实际返回的行数据 */
export interface DirectSlaughterItem {
  report_date: string
  category: string
  price_type: string
  price_dollars_per_cwt: number
  head_count: number
  avg_weight_lbs: number
  change_prev_week: number | null
  change_prev_year: number | null
}

/** Direct Slaughter 后端实际返回的数据容器 */
export interface DirectSlaughterData {
  items: DirectSlaughterItem[]
  series: Record<string, unknown[]>
  categories: string[]
  total: number
}

/** Direct Slaughter API 响应 */
export interface DirectSlaughterResponse {
  success: boolean
  data: DirectSlaughterData
  error: string | null
}

/** Daily Summary 后端实际返回的行数据 */
export interface DailySummaryItem {
  report_date: string
  category: string
  state: string
  head_count: number
  avg_price_dollars_per_cwt: number
  avg_weight_lbs: number
}

/** Daily Summary 后端实际返回的数据容器 */
export interface DailySummaryData {
  items: DailySummaryItem[]
  series: Record<string, unknown[]>
  states: string[]
  total: number
}

/** Daily Summary API 响应 */
export interface DailySummaryResponse {
  success: boolean
  data: DailySummaryData
  error: string | null
}

/**
 * 获取 USDA MARS Direct Slaughter 直销屠宰数据
 * GET /api/v1/cattle-global/direct-slaughter
 */
export async function getDirectSlaughter(
  params: { start?: string; end?: string; category?: string } = {}
): Promise<DirectSlaughterResponse> {
  const query: Record<string, string> = {}
  if (params.start) query.start = params.start
  if (params.end) query.end = params.end
  if (params.category) query.category = params.category
  return api.get<DirectSlaughterResponse>('/direct-slaughter', query)
}

/**
 * 获取 USDA MARS Daily Summary 每日汇总数据
 * GET /api/v1/cattle-global/daily-summary
 */
export async function getDailySummary(
  params: { start?: string; end?: string; state?: string } = {}
): Promise<DailySummaryResponse> {
  const query: Record<string, string> = {}
  if (params.start) query.start = params.start
  if (params.end) query.end = params.end
  if (params.state) query.state = params.state
  return api.get<DailySummaryResponse>('/daily-summary', query)
}
