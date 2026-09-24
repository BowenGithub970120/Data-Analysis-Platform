/**
 * 超大表采样接口（架构 §4.2 + 7.1）。
 *
 * 美国 NASS 42.3 万行、欧盟肉类 25.7 万行、澳洲 MLA 826 万行等大表
 * 不走全量拉取，而是走后端 `/sample` 端点做代表性采样。
 */

import type { ApiResponse as SharedApiResponse } from '@/types/api'
import { api, API, buildQuery } from './core'

// ── CP2 T04: 4 个采样接口（架构 §4.2 + 7.1） ────────────────────────────────

/** 通用采样响应（架构 §4.2） */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export interface SampleResponse extends SharedApiResponse<Array<Record<string, any>>> {
  total: number
  sampleNote: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  aggregated?: Record<string, any>
}
/**
 * 🇺🇸 美国 NASS 全美牛数据采样（42.3 万行）
 * GET /api/v1/cattle-global/usa/nass-cattle-data/sample
 */
export function sampleUsaNassCattleData(
  params: {
    select?: string[]
    region?: string
    category?: string
    agg_level?: string
    commodity?: string
    topN?: number
  } = {}
): Promise<SampleResponse> {
  const q = { ...buildQuery(params as Record<string, unknown>) }
  if (params.select?.length) q.select = params.select.join(',')
  return api.get<SampleResponse>(API.SAMPLE_USA_NASS, q)
}

/** 🇪🇺 欧盟肉类产量采样（25.7 万行） */
export function sampleEuropeMeatProd(
  params: { memberState?: string; year?: number; topN?: number } = {}
): Promise<SampleResponse> {
  return api.get<SampleResponse>(
    API.SAMPLE_EUROPE_MEAT,
    buildQuery(params as Record<string, unknown>)
  )
}

/** 🇪🇺 欧盟牛肉产量按年聚合（规避 euro_meat_prod 采样截断，返回 1964-2026 EU27 汇总） */
export function sampleEuropeBeefProdYearly(): Promise<SampleResponse> {
  return api.get<SampleResponse>(API.SAMPLE_EUROPE_BEEF_YEARLY)
}

/** 🇦🇺 澳大利亚 MLA 交易市场采样（826 万行） */
export function sampleAustraliaMlaSaleyard(
  params: { saleyard?: string; indicator?: string; topN?: number } = {}
): Promise<SampleResponse> {
  return api.get<SampleResponse>(
    API.SAMPLE_AUSTRALIA_MLA,
    buildQuery(params as Record<string, unknown>)
  )
}

/** 🇺🇾 乌拉圭周度出肉率采样（3 万行） */
export function sampleUruguayWeeklyDressing(
  params: { week?: string; topN?: number } = {}
): Promise<SampleResponse> {
  return api.get<SampleResponse>(
    API.SAMPLE_URUGUAY_DRESSING,
    buildQuery(params as Record<string, unknown>)
  )
}
