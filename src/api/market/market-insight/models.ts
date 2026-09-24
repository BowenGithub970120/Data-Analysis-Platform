/**
 * 模型发现、模型参数 Schema、诊断 Bootstrap 与训练进度。
 *
 * 对应路由：/models、/models/{key}/schema、/diagnostics-bootstrap、
 * /training-progress。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'

/** Bootstrap 置信区间数据（P2，独立端点） */
export interface BootstrapBandData {
  months: string[]
  point_forecast: number[]
  lower_band: number[]
  upper_band: number[]
  confidence_level: number
  n_iterations: number
}
// ============ 模型发现类型 ============

export interface InsightModelInfo {
  key: string
  label: string
  category: string
  description: string
  uses_autoregression: boolean
  requires_exogenous: string
  scenario_tags: string[]
  preferred_sample_range: Record<string, number>
  recommended_for: string[]
  quick_start_params: Record<string, unknown>
  lifecycle: string // stable | experimental | deprecated
  deprecated_since: string | null
  successor: string | null
}

export interface InsightSchemaField {
  key: string
  label: string
  component?: string
  default?: unknown
  min?: number
  max?: number
  step?: number
  description?: string
  options?: Array<{ label: string; value: string | number | boolean }>
  required?: boolean
}

export interface InsightSchemaGroup {
  name: string
  fields: InsightSchemaField[]
}

export interface InsightModelSchemaResult {
  model_key: string
  schema: { groups: InsightSchemaGroup[] }
}
// ============ 模型发现 API ============

export async function getMarketInsightModels() {
  try {
    const data = await _api.get<InsightModelInfo[]>('/models')
    return { data: data ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取 Insight 模型列表失败:', error)
    return { data: [] as InsightModelInfo[], error: getErrorMessage(error) }
  }
}
export async function getMarketInsightModelSchema(modelKey: string) {
  try {
    const data = await _api.get<InsightModelSchemaResult>(
      `/models/${encodeURIComponent(modelKey)}/schema`
    )
    return { data, error: null }
  } catch (error: unknown) {
    logger.error('获取 Insight 模型 Schema 失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
// ── 模型诊断 Bootstrap ──────────────────────────────────────────

export async function getDiagnosticsBootstrap(params: {
  model_key: string
  horizon: number
  n_iterations?: number
  recursive?: boolean
}): Promise<{ data: BootstrapBandData | null; error: string | null }> {
  try {
    const result = await _api.get<BootstrapBandData>('/diagnostics-bootstrap', {
      model_key: params.model_key,
      horizon: String(params.horizon),
      ...(params.n_iterations != null ? { n_iterations: String(params.n_iterations) } : {}),
      ...(params.recursive === true ? { recursive: 'true' } : {})
    })
    return { data: result ?? null, error: null }
  } catch (error: unknown) {
    // Bootstrap 在数据量少时可能残差不足，这是预期边缘情况，降级为 warn
    logger.warn('获取 Bootstrap 置信区间失败（非致命）:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
// ── 训练进度 ────────────────────────────────────────────────────

export interface TrainingProgressData {
  new_records: number
  max_id: number
  recent_models: string[]
  result_ids?: string[]
  total_seconds?: number
}

export async function getTrainingProgress(sinceId: number = 0): Promise<{
  data: TrainingProgressData | null
  error: string | null
}> {
  try {
    const result = await _api.get<TrainingProgressData>('/training-progress', {
      since_id: String(sinceId)
    })
    return { data: result ?? null, error: null }
  } catch (error: unknown) {
    logger.warn('获取训练进度失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
