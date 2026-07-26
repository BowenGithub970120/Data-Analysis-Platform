import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { logger } from '@/utils/logger'
import type { ApiResponse } from '@/types/api'

const _api = createApi(API_PREFIX.MACRO_ANALYSIS)

// ── Type Definitions ──────────────────────────────────────────────────────────

export interface SarimaxParams {
  p: number
  d: number
  q: number
  P: number
  D: number
  Q: number
  s: number
}

export interface MacroRuntimeConfig {
  mode: 'auto' | 'manual'
  forecast_type: 'long' | 'short'
  data_source_mode: 'upload' | 'database'
  database_table?: string | null

  long_food_order: SarimaxParams
  long_food_seasonal: SarimaxParams
  long_nonfood_order: SarimaxParams
  long_nonfood_seasonal: SarimaxParams
  short_food_order: SarimaxParams
  short_food_seasonal: SarimaxParams
  short_nonfood_order: SarimaxParams
  short_nonfood_seasonal: SarimaxParams

  long_food_exog: string[]
  long_nonfood_exog: string[]
  short_food_exog: string[]
  short_nonfood_exog: string[]

  forecast_steps: number
  adf_alpha: number
  granger_maxlag: number
  granger_alpha: number
  food_weight: number
  train_window_months?: number | null
  food_sub_mode?: 'sub_synthesis' | 'sub_exog'
}

export interface ForecastPoint {
  date: string
  actual: number | null
  fitted: number | null
  forecast: number | null
  lower: number | null
  upper: number | null
  food_ring: number | null
  nonfood_ring: number | null
  actual_direction: 'up' | 'down' | 'flat' | null
  pred_direction: 'up' | 'down' | 'flat' | null
  direction_correct: boolean | null
}

export interface YoYPoint {
  date: string
  yoy: number | null
}

export interface ModelMetrics {
  rmse: number | null
  mae: number | null
  mape: number | null
  direction_accuracy: number | null
}

export interface CandidateRanking {
  rank: number
  food_exog: string
  nonfood_exog: string
  rmse_mean: number
  rmse_std: number
  direction_accuracy: number
}

export interface CoefficientRow {
  parameter: string
  value: number
  std_error: number
  p_value: number
  significance: string
}

export interface SubItemForecastPoint {
  date: string
  sub_item: string
  actual: number | null
  fitted: number | null
  forecast: number | null
}

export interface SubItemMetrics {
  sub_item: string
  rmse: number
  direction_accuracy: number
  valid_count: number
}

export interface ForecastReport {
  forecast: ForecastPoint[]
  cpi_yoy: YoYPoint[]
  metrics: ModelMetrics | null
  candidate_rankings: CandidateRanking[] | null
  best_long_exog: string[] | null
  best_short_exog: string[] | null
  food_model_coefficients: CoefficientRow[]
  nonfood_model_coefficients: CoefficientRow[]
  annual_growth: number | null
  sub_item_forecasts?: SubItemForecastPoint[]
  sub_item_metrics?: SubItemMetrics[]
}

export interface SourceConfig {
  data_source_mode: string
  uploaded_filename: string | null
  row_count: number | null
  column_count: number | null
}

export interface DataStatusResponse {
  has_data: boolean
  filename: string | null
  has_cached_result: boolean
}

export interface AvailableColumn {
  col_key: string
  col_label: string
  dtype: string
}

// ── API Methods ──────────────────────────────────────────────────────────────

export async function uploadMacroSource(file: File) {
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await authFetch(`${API_PREFIX.MACRO_ANALYSIS}/upload-source`, {
      method: 'POST',
      body: formData
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    // 服务端统一返回 { data, error } 格式，优先检查 error
    if (payload?.error) {
      return { data: null, error: String(payload.error) }
    }
    return { data: payload?.data ?? payload, error: null }
  } catch (error: unknown) {
    logger.error('上传宏观分析数据源失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMacroSourceConfig() {
  try {
    const result = await _api.get<SourceConfig>('/source-config')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取宏观分析数据源配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMacroAvailableColumns() {
  try {
    const result = await _api.get<AvailableColumn[]>('/available-columns')
    return { data: result ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取宏观分析可用列失败:', error)
    return { data: [] as AvailableColumn[], error: getErrorMessage(error) }
  }
}

export async function getMacroRuntimeConfig() {
  try {
    const result = await _api.get<MacroRuntimeConfig>('/runtime-config')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取宏观分析运行配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function saveMacroRuntimeConfig(runtime_config: MacroRuntimeConfig) {
  try {
    const result = await _api.post<ForecastReport>('/runtime-config', runtime_config)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('保存宏观分析运行配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMacroReport() {
  try {
    const result = await _api.get<ForecastReport>('/report')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取宏观分析报告失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function downloadMacroTemplate() {
  try {
    const res = await authFetch(`${API_PREFIX.MACRO_ANALYSIS}/download-template`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const blob = await res.blob()
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'macro-data-template.xlsx'
    a.click()
    window.URL.revokeObjectURL(url)
    return { data: true, error: null }
  } catch (error: unknown) {
    logger.error('下载模板失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function checkMacroDataStatus() {
  try {
    const result = await _api.get<DataStatusResponse>('/data-status')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('检查数据状态失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMacroCachedResult() {
  try {
    const result = await _api.get<ForecastReport>('/cached-result')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取缓存结果失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
