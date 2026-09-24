/**
 * 巴西 SECEX 月度贸易数据接口。
 *
 * 五条路由：trade-summary 汇总、trade-detail 明细（分页可筛选）、
 * trade-by-transport 运输方式聚合、trade-by-customs 海关口岸 Top10、
 * trade-freight-trend 运费与保险费趋势。
 */

import type { ApiResponse as SharedApiResponse } from '@/types/api'
import { api, API, buildQuery } from './core'
import type { LegacyApiResponse } from './core'

// ── SECEX 月度贸易数据 ─────────────────────────────────────────────────────────

/** SECEX trade-summary 响应中的单行数据 */
export interface SecexTradeRow {
  period: string
  hs6: string
  flow: string
  total_usd: number
}

/** SECEX trade-summary API 响应 */
export interface SecexTradeSummaryResponse extends SharedApiResponse<SecexTradeRow[]> {}

/**
 * 获取 SECEX 巴西月度贸易汇总数据
 * GET /api/v1/cattle-global/secex/trade-summary
 */
export async function getSecexTradeSummary(
  params: { country?: string; date_start?: string; date_end?: string } = {}
): Promise<SecexTradeRow[]> {
  const res = await api.get<LegacyApiResponse<SecexTradeSummaryResponse>>(
    API.SECEX_TRADE_SUMMARY,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

// ── SECEX 贸易明细 API ──────────────────────────────────────────────────────────

/** SECEX trade-detail 查询参数 */
export interface SecexTradeDetailParams {
  /** NCM 编码（HS8 级别），可选 */
  ncm?: string
  /** 巴西州名缩写，可选 */
  state?: string
  /** 贸易流向：export | import，可选 */
  flow?: string
  /** 起始日期 YYYY-MM-DD，可选 */
  start_date?: string
  /** 截止日期 YYYY-MM-DD，可选 */
  end_date?: string
  /** 页码，默认 1 */
  page?: number
  /** 每页条数，默认 20 */
  page_size?: number
}

/** SECEX trade-detail 响应中的单行数据 */
export interface SecexTradeDetailRow {
  period: string
  hs6: string
  ncm: string
  flow: string
  flow_zh: string
  state_es: string
  transport_es: string
  customs_office_es: string
  value_usd: number
  weight_kg: number
  qty_stat: number
  freight_usd: number
  insurance_usd: number
}

/** SECEX trade-detail API 分页响应（后端返回 data 字段） */
export interface SecexTradeDetailResponse {
  data: SecexTradeDetailRow[]
  total: number
}

/**
 * 获取 SECEX 巴西贸易明细数据（分页、可筛选）
 * GET /api/v1/cattle-global/secex/trade-detail
 */
export async function getSecexTradeDetail(
  params: SecexTradeDetailParams = {}
): Promise<SecexTradeDetailResponse> {
  // 前端 page/page_size → 后端 limit/offset
  const page = params.page ?? 1
  const pageSize = params.page_size ?? 20
  const backendParams: Record<string, unknown> = {
    limit: pageSize,
    offset: (page - 1) * pageSize
  }
  // 转发日期参数（前端 start_date/end_date → 后端 date_start/date_end）
  if (params.start_date) backendParams.date_start = params.start_date
  if (params.end_date) backendParams.date_end = params.end_date
  const res = await api.get<LegacyApiResponse<SecexTradeDetailResponse>>(
    API.SECEX_TRADE_DETAIL,
    buildQuery(backendParams)
  )
  if (!res.success || !res.data) {
    return { data: [], total: 0 }
  }
  return res.data
}

// ── SECEX 运输方式×流向 聚合 ──────────────────────────────────────────────────

/** SECEX trade-by-transport 响应中的单行数据 */
export interface SecexTransportRow {
  period: string
  transport: string
  flow: string
  total_usd: number
}

/**
 * 获取 SECEX 按运输方式×流向×月度聚合的贸易额
 * GET /api/v1/cattle-global/secex/trade-by-transport
 */
export async function getSecexTradeByTransport(
  params: { country?: string; date_start?: string; date_end?: string } = {}
): Promise<SecexTransportRow[]> {
  const res = await api.get<LegacyApiResponse<{ data: SecexTransportRow[] }>>(
    API.SECEX_TRADE_BY_TRANSPORT,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

// ── SECEX 海关口岸 Top 10 聚合 ────────────────────────────────────────────────

/** SECEX trade-by-customs 响应中的单行数据 */
export interface SecexCustomsRow {
  period: string
  customs_office: string
  total_usd: number
}

/**
 * 获取 SECEX 按海关口岸×月度聚合的贸易额（Top 10 + Other）
 * GET /api/v1/cattle-global/secex/trade-by-customs
 */
export async function getSecexTradeByCustoms(
  params: { country?: string; date_start?: string; date_end?: string } = {}
): Promise<SecexCustomsRow[]> {
  const res = await api.get<LegacyApiResponse<{ data: SecexCustomsRow[] }>>(
    API.SECEX_TRADE_BY_CUSTOMS,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}

// ── SECEX 运费 & 保险费趋势 ───────────────────────────────────────────────────

/** SECEX trade-freight-trend 响应中的单行数据 */
export interface SecexFreightTrendRow {
  period: string
  total_freight_usd: number
  total_insurance_usd: number
}

/**
 * 获取 SECEX 运费 & 保险费月度趋势
 * GET /api/v1/cattle-global/secex/trade-freight-trend
 */
export async function getSecexTradeFreightTrend(
  params: { country?: string; date_start?: string; date_end?: string } = {}
): Promise<SecexFreightTrendRow[]> {
  const res = await api.get<LegacyApiResponse<{ data: SecexFreightTrendRow[] }>>(
    API.SECEX_TRADE_FREIGHT_TREND,
    buildQuery(params as Record<string, unknown>)
  )
  if (!res.success || !res.data) return []
  return res.data.data ?? []
}
