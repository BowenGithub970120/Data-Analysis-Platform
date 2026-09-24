/**
 * 预测载荷类型与预测版本管理。
 *
 * ForecastIntervalPayload / ForecastScenarioPayload / ForecastVersionPayload
 * 是报告与版本接口的公共载荷；同时提供版本保存与删除两个写接口。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'

export interface ForecastIntervalPayload {
  point_forecast: number
  lower_bound: number
  upper_bound: number
  confidence_level: 0.8 | 0.9 | 0.95
  interval_width: number
  uncertainty_level: 'low' | 'medium' | 'high'
  explanation: string
}

export interface ForecastScenarioPayload {
  scenario_id: string
  scenario_name: string
  scenario_type: 'baseline' | 'optimistic' | 'pessimistic' | 'custom'
  parameter_changes: Array<{
    field: string
    change_type: 'level' | 'percent'
    value: number
  }>
  result: {
    point_forecast: number
    lower_bound?: number
    upper_bound?: number
    delta_vs_baseline?: number
  }
  summary: string
}

export interface ForecastVersionPayload {
  version_id: string
  version_label: string
  target_month: string
  created_at: string
  data_cutoff_date: string
  model_summary: {
    model_name: string
    horizon: number
    parameter_digest: string
  }
  forecast_snapshot: {
    point_forecast: number
    lower_bound?: number
    upper_bound?: number
  }
  scenario_snapshot: Array<{
    scenario_id: string
    point_forecast: number
  }>
  adopted: boolean
  note?: string
}

export interface ForecastVersionDeleteResponse {
  deleted_version_id: string
  versions: ForecastVersionPayload[]
  draft_version: ForecastVersionPayload | null
}
export async function saveMarketInsightForecastVersion(version: ForecastVersionPayload) {
  try {
    const result = await _api.post<SaveForecastVersionResult>('/forecast-versions', { version })
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('保存行情洞察预测版本失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

interface SaveForecastVersionResult {
  saved_version: ForecastVersionPayload
  versions: ForecastVersionPayload[]
}

export async function deleteMarketInsightForecastVersion(version_id: string) {
  try {
    const result = await _api.req<ForecastVersionDeleteResponse>(
      `/forecast-versions/${encodeURIComponent(version_id)}`,
      { method: 'DELETE' }
    )
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('删除行情洞察预测版本失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
