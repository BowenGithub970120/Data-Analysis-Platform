import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { logger } from '@/utils/logger'

// 统一封装：响应格式为 { data: T }，createApi 自动提取 data 字段
const api = createApi(API_PREFIX.MARKET_SKTIME)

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

export interface ForecastBiasReviewPayload {
  review_id: string
  target_month: string
  version_id: string
  model_name: string
  predicted_value: number
  actual_value: number
  error_value: number
  abs_error_value: number
  ape?: number
  direction: 'over' | 'under' | 'flat'
  root_causes: string[]
  notes?: string
  improvement_actions?: string[]
  reviewed_at?: string
}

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

export interface SktimeHealth {
  service: string
  version?: string
  status: string
  supabase_connected?: boolean
  queue_length?: number
  active_workers?: number
  [key: string]: unknown
}

export interface SktimeModelInfo {
  key: string
  label: string
  description: string
  category: string
  supports_auto_tune?: boolean
  supports_exogenous?: boolean
  recommended_for?: string[]
  quick_start_params?: Record<string, unknown>
  scenario_tags?: string[]
  preferred_sample_range?: {
    min?: number
    max?: number
  }
}

export interface SktimeScenarioGuidance {
  sample_size: number
  frequency: string
  seasonality_detected: boolean
  intermittent_detected?: boolean
  exogenous_detected?: boolean
  recommended_model_keys: string[]
  recommended_models: Array<{
    model_key: string
    model_label: string
    reasons: string[]
  }>
}

export interface SktimeSchemaField {
  key: string
  label: string
  type: string
  component?: string
  required?: boolean
  options?: Array<{ label: string; value: string | number | boolean }>
  min?: number
  max?: number
  step?: number
  placeholder?: string
  help_text?: string
}

export interface SktimeSchemaGroup {
  key: string
  label: string
  fields: SktimeSchemaField[]
}

export interface SktimeModelSchemaResult {
  model_key: string
  defaults: Record<string, unknown>
  schema: {
    groups: SktimeSchemaGroup[]
  }
}

export interface SktimeLeaderboardMetrics {
  mae?: number
  rmse?: number
  mape?: number
  [key: string]: number | string | boolean | null | undefined
}

export interface SktimeLeaderboardRow {
  model_key: string
  model_label: string
  rank?: number
  metrics?: SktimeLeaderboardMetrics
  notes?: string[]
  category?: string
  supports_exogenous?: boolean
  scenario_tags?: string[]
}

export interface SktimeOverview {
  total_models: number
  categories: Array<{ key: string; label: string; count: number }>
  top_models: Array<{ key: string; label: string }>
  [key: string]: unknown
}

export interface SktimePreprocessPayload {
  dataset_name: string
  series_name: string
  timestamps: string[]
  values: number[]
  frequency: string
  fill_method?: 'ffill' | 'bfill' | 'interpolate' | 'zero'
  difference_order?: number
}

export interface SktimePreprocessStats {
  is_stationary?: boolean
  adf_pvalue?: number
  sample_size?: number
  mean?: number
  std?: number
  [key: string]: unknown
}

export interface SktimePreprocessResult {
  summary?: Record<string, unknown>
  cleaned_points?: Array<{ timestamp: string; value: number }>
  stats?: SktimePreprocessStats
  recommendations?: string[]
  [key: string]: unknown
}

export interface SktimeTrainPayload {
  dataset_name: string
  series_name: string
  timestamps: string[]
  values: number[]
  model_name: string
  frequency: string
  forecast_horizon: number
  tune?: boolean
  hyperparams?: Record<string, unknown>
  exogenous?: Array<Record<string, unknown>>
}

export interface SktimeTrainFinanceMetrics {
  sharpe_ratio?: number
  max_drawdown?: number
  win_rate?: number
  profit_loss_ratio?: number
  [key: string]: unknown
}

export interface SktimeTrainResult {
  model_id: string
  model_name: string
  model_label?: string
  metrics?: SktimeLeaderboardMetrics
  finance_metrics?: SktimeTrainFinanceMetrics
  params?: Record<string, unknown>
  fitted_points?: Array<{ timestamp: string; value: number | null }>
  [key: string]: unknown
}

export interface SktimeJsonValidation {
  valid: boolean
  message: string
  rowCount: number
  warnings?: string[]
  blockingWarnings?: string[]
  advisoryWarnings?: string[]
  expectedRowCount?: number
  expectedColumns?: string[]
  detectedColumns?: string[]
  missingColumns?: string[]
  extraColumns?: string[]
  suggestedTemplate?: string
}

export interface SktimeExogenousRow {
  timestamp?: string
  [key: string]: string | number | null | undefined
}

export interface SktimeVisualChartPoint {
  timestamp: string
  value: number | null
}

export interface SktimeVisualIntervalPoint {
  timestamp: string
  lower: number | null
  upper: number | null
}

export interface SktimeVisualChartPayload {
  legend?: string[]
  history?: SktimeVisualChartPoint[]
  forecast?: SktimeVisualChartPoint[]
  interval?: SktimeVisualIntervalPoint[]
  hqchart?: {
    symbol?: string
    period?: string
    overlay?: SktimeVisualChartPoint[]
    [key: string]: unknown
  }
  [key: string]: unknown
}

export interface SktimeVisualizeResult {
  prediction_id: string
  chart?: SktimeVisualChartPayload | null
  [key: string]: unknown
}

export interface SktimePredictPoint {
  timestamp: string
  value: number
}

export interface SktimePredictResult {
  prediction_id: string
  prediction_points: SktimePredictPoint[]
  confidence_interval?: Array<{ timestamp: string; lower: number; upper: number }>
  [key: string]: unknown
}

export interface SktimeProjectSeriesRequest {
  source_key: string
  field: string
  exogenous_fields?: string[]
  symbol?: string
  start_date?: string
  end_date?: string
  frequency?: string
}

export interface SktimeProjectSourceStatus {
  symbol: string
  connected: boolean
  status: string
  provider: string
  provider_message: string
  warnings: string[]
}

export interface SktimeProjectPreviewChecklistItem {
  key: string
  label: string
  passed: boolean
  detail: string
}

export interface SktimeProjectSeriesPreview {
  valid: boolean
  message: string
  frequency: string
  row_count: number
  min_rows: number
  start: string | null
  end: string | null
  duplicate_count: number
  invalid_time_count: number
  invalid_value_count: number
  irregular_gap_count?: number
  regularity_ratio?: number | null
  warnings: string[]
  blocking_warnings?: string[]
  checklist?: SktimeProjectPreviewChecklistItem[]
  points: Array<{ timestamp: string; value: number | null }>
}

export interface SktimeProjectSeriesResponse {
  source_key: string
  source_label: string
  field: string
  field_label: string
  frequency: string
  exogenous_fields?: string[]
  exogenous_field_labels?: string[]
  exogenous_points?: Array<Record<string, string | number | null>>
  preview?: SktimeProjectSeriesPreview
  source_status?: SktimeProjectSourceStatus | null
  points: Array<{ timestamp: string; value: number | null }>
}

export interface SktimeImpulseShockPoint {
  step: number
  timestamp: string
  baseline: number
  shocked: number
  delta: number
}

export interface SktimeImpulseResult {
  impulse_id: string
  model_id: string
  horizon: number
  shock_name: string
  shock_type: 'level' | 'percent'
  shock_value: number
  shock_field?: string | null
  shock_strategy?: 'all' | 'first' | 'front_n' | 'custom'
  shock_periods?: number[]
  summary: {
    max_delta: number
    min_delta: number
    cumulative_delta: number
  }
  points: SktimeImpulseShockPoint[]
}

export interface SktimeImpulsePayload {
  model_id: string
  horizon: number
  shock_name: string
  shock_type: 'level' | 'percent'
  shock_value: number
  shock_field?: string
  shock_strategy?: 'all' | 'first' | 'front_n' | 'custom'
  shock_periods?: number[]
  future_exogenous?: Array<Record<string, unknown>>
}

export interface SktimeImpulseScenarioRecord {
  id: string
  name: string
  model_key: string
  visibility: string
  params: Record<string, unknown>
  user_id?: string | null
  tenant_id?: string | null
  created_at?: string
  updated_at?: string
}

export interface SktimeImpulseScenarioPayload {
  name: string
  model_key: string
  visibility: string
  params: Record<string, unknown>
}

export interface SktimeMultiModelResult {
  model_key: string
  model_label: string
  train: SktimeTrainResult
  prediction: SktimePredictResult
  metrics?: SktimeLeaderboardMetrics
}

export interface SktimeSeasonalDecompositionPoint {
  timestamp: string
  observed?: number | null
  trend?: number | null
  seasonal?: number | null
  residual?: number | null
}

export interface SktimeSeasonalProfilePoint {
  bucket: string
  mean: number
  min: number
  max: number
}

export interface SktimeSeasonalDecompositionSummary {
  detected: boolean
  model: 'additive' | 'multiplicative'
  period: number
  summary: string
  points: SktimeSeasonalDecompositionPoint[]
  seasonal_profile?: SktimeSeasonalProfilePoint[]
}

export interface SktimeDiagnosticsHistogramBin {
  label: string
  count: number
}

export interface SktimeDiagnosticsSummary {
  residual_sample_size: number
  status: 'healthy' | 'warning' | 'insufficient'
  summary: string
  warnings: string[]
  ljung_box_pvalue?: number | null
  residual_mean?: number
  residual_std?: number
  residual_points?: Array<{ timestamp: string; value: number }>
  acf?: Array<{ lag: number; value: number }>
  pacf?: Array<{ lag: number; value: number }>
  residual_histogram?: SktimeDiagnosticsHistogramBin[]
  residual_bands?: {
    upper_1sigma: number
    lower_1sigma: number
    upper_2sigma: number
    lower_2sigma: number
  } | null
  distribution?: {
    mean: number
    std: number
    min: number
    max: number
    q10: number
    median: number
    q90: number
  } | null
}

export interface SktimeBacktestConfig {
  enabled: boolean
  window_mode: 'expanding' | 'sliding'
  horizon_mode: 'single' | 'multi'
  window_size?: number | null
  step_size?: number
  max_windows?: number
}

export interface SktimeBacktestWindow {
  index: number
  train_size: number
  actual: number
  forecast: number
  abs_error: number
  ape?: number | null
  horizon_metrics?: Array<{
    step: number
    actual: number | null
    forecast: number | null
    abs_error: number | null
    ape: number | null
  }>
  aggregate?: {
    mae: number | null
    mape: number | null
    rmse: number | null
  } | null
}

export interface SktimeBacktestModelSummary {
  model_key: string
  model_label: string
  metric_key: string
  metric_value?: number | null
  stability_score?: number | null
  source_window_mode?: 'expanding' | 'sliding'
  aggregate?: {
    mae: number | null
    mape: number | null
    rmse: number | null
  } | null
}

export interface SktimeBacktestHorizonPoint {
  step: number
  mae: number | null
  mape: number | null
  rmse: number | null
}

export interface SktimeBacktestSummary {
  enabled?: boolean
  window_mode: 'expanding' | 'sliding'
  horizon_mode?: 'single' | 'multi'
  window_size?: number | null
  step_size?: number
  max_windows?: number
  window_count: number
  summary: string
  stability_score?: number | null
  warnings: string[]
  best_window?: SktimeBacktestWindow | null
  worst_window?: SktimeBacktestWindow | null
  windows: SktimeBacktestWindow[]
  sliding_windows?: SktimeBacktestWindow[]
  compare_models?: SktimeBacktestModelSummary[]
  horizon_metrics?: SktimeBacktestHorizonPoint[]
  sliding_horizon_metrics?: SktimeBacktestHorizonPoint[]
}

export interface SktimeDecisionCards {
  headline: string
  conclusion_points: string[]
  risks: string[]
  next_actions: string[]
}

export interface SktimeAnalyzeResult {
  preprocess: SktimePreprocessResult | null
  train: SktimeTrainResult | null
  prediction: SktimePredictResult | null
  visual: SktimeVisualizeResult | null
  forecast_interval?: ForecastIntervalPayload | null
  scenarios?: ForecastScenarioPayload[]
  versions?: ForecastVersionPayload[]
  bias_reviews?: ForecastBiasReviewPayload[]
  seasonal_decomposition?: SktimeSeasonalDecompositionSummary | null
  task_id?: string
  dataset_name?: string
  series_name?: string
  leaderboard?: SktimeLeaderboardRow[]
  multi_model_results?: SktimeMultiModelResult[]
  scenario_guidance?: SktimeScenarioGuidance | null
  diagnostics?: SktimeDiagnosticsSummary | null
  backtest?: SktimeBacktestSummary | null
  recommended_model_key?: string | null
  recommended_model_label?: string | null
  recommendation_reason?: string | null
  decision_cards?: SktimeDecisionCards | null
  [key: string]: unknown
}

export interface SktimeTaskResult<T = unknown> {
  task_id: string
  task_type: string
  status: 'pending' | 'running' | 'success' | 'failed' | 'idle'
  progress?: number
  created_at?: string
  updated_at?: string
  result?: T | null
  error?: {
    message?: string
    [key: string]: unknown
  } | null
}

export interface SktimeVersionUpdatePayload {
  version_label?: string
  adopted?: boolean
  note?: string
}

export interface SktimeBiasReviewUpdatePayload {
  actual_value?: number
  root_causes?: string[]
  notes?: string
  improvement_actions?: string[]
}

export interface SktimeTemplateRecord {
  id: string
  name: string
  model_key: string
  params: Record<string, unknown>
  visibility: string
  created_at?: string
  updated_at?: string
}

export type SktimeMetricSortKey = 'mape' | 'rmse' | 'mae'

export interface SktimeWorkbenchTemplatePayload {
  model_form_values: Record<string, unknown>
  execution_settings: {
    horizon: number
    max_model_count: number
    multi_selected_model_keys: string[]
    benchmark_model_keys: string[]
    seasonality_override: 'auto' | 'on' | 'off'
    auto_apply_best_model: boolean
    auto_tune_enabled: boolean
    leaderboard_sort_key: 'mape' | 'rmse' | 'mae'
    show_confidence_interval: boolean
    show_benchmark_overlay: boolean
    preprocess_fill_method: 'ffill' | 'bfill' | 'interpolate' | 'zero'
    preprocess_difference_order: number
    backtest_enabled?: boolean
    backtest_window_mode?: 'expanding' | 'sliding'
    backtest_horizon_mode?: 'single' | 'multi'
    backtest_window_size?: number | null
    backtest_step_size?: number
    backtest_max_windows?: number
    exogenous_text: string
    future_exogenous_text: string
    target_date?: string
    target_forecast_mode?: 'auto' | 'historical' | 'future'
    impulse_shock_name?: string
    impulse_shock_type?: 'level' | 'percent'
    impulse_shock_value?: number
    impulse_shock_field?: string
    impulse_shock_strategy?: 'all' | 'first' | 'front_n' | 'custom'
    impulse_front_n?: number
    impulse_custom_periods_text?: string
  }
}

interface ApiResult<T> {
  data: T | null
  error: string | null
}

/**
 * 统一请求封装（底层使用 createApi → authFetch，自动鉴权 + 401 重试）。
 * 响应格式约定为 { data: T }，createApi 自动提取 data 字段。
 */
async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const method = init?.method || 'GET'
  const body = init?.body ? JSON.parse(init.body as string) : undefined

  if (method === 'GET') {
    return api.get<T>(path)
  }
  if (method === 'POST') {
    return api.post<T>(path, body)
  }
  if (method === 'PUT') {
    return api.put<T>(path, body)
  }
  // PATCH / DELETE 等其他方法走通用 req
  return api.req<T>(path, { method, body })
}

async function wrapRequest<T>(label: string, runner: () => Promise<T>): Promise<ApiResult<T>> {
  try {
    const data = await runner()
    return { data, error: null }
  } catch (error: unknown) {
    logger.error(`${label}失败:`, error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMarketSktimeHealth() {
  return wrapRequest('获取 sktime 健康状态', async () => requestJson<SktimeHealth>('/health'))
}

export async function getMarketSktimeModels() {
  return wrapRequest('获取 sktime 模型列表', async () => requestJson<SktimeModelInfo[]>('/models'))
}

export async function getMarketSktimeOverview() {
  return wrapRequest('获取 sktime 概览', async () => requestJson<SktimeOverview>('/overview'))
}

export async function getMarketSktimeModelSchema(modelKey: string) {
  return wrapRequest('获取 sktime 模型 schema', async () =>
    requestJson<SktimeModelSchemaResult>(`/models/${encodeURIComponent(modelKey)}/schema`)
  )
}

export async function preprocessMarketSktime(payload: SktimePreprocessPayload) {
  return wrapRequest('预处理 sktime 数据', async () =>
    requestJson<SktimePreprocessResult>('/preprocess', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
  )
}

export async function trainMarketSktime(payload: SktimeTrainPayload) {
  return wrapRequest('训练 sktime 模型', async () =>
    requestJson<SktimeTrainResult>('/train', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
  )
}

export async function predictMarketSktime(
  modelId: string,
  horizon: number,
  futureExogenous?: SktimeExogenousRow[]
) {
  return wrapRequest('执行 sktime 预测', async () =>
    requestJson<SktimePredictResult>('/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ model_id: modelId, horizon, future_exogenous: futureExogenous })
    })
  )
}

export async function visualizeMarketSktime(predictionId: string) {
  return wrapRequest('获取 sktime 可视化', async () =>
    requestJson<SktimeVisualizeResult>('/visualize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prediction_id: predictionId })
    })
  )
}

export async function impulseMarketSktime(payload: SktimeImpulsePayload) {
  return wrapRequest('执行 sktime 脉冲分析', async () =>
    requestJson<SktimeImpulseResult>('/impulse', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
  )
}

export async function getMarketSktimeImpulseScenarios() {
  return wrapRequest('获取 sktime 脉冲情景列表', async () =>
    requestJson<SktimeImpulseScenarioRecord[]>('/impulse-scenarios')
  )
}

export async function saveMarketSktimeImpulseScenario(payload: SktimeImpulseScenarioPayload) {
  return wrapRequest('保存 sktime 脉冲情景', async () =>
    requestJson<SktimeImpulseScenarioRecord>('/impulse-scenarios', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
  )
}

export async function submitMarketSktimeAnalyzeTask(payload: Record<string, unknown>) {
  return wrapRequest('提交 sktime 分析任务', async () =>
    requestJson<{ task_id: string; status: 'pending' | 'running' | 'success' | 'failed' }>(
      '/analyze',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }
    )
  )
}

export async function getMarketSktimeTask(taskId: string) {
  return wrapRequest('获取 sktime 任务状态', async () =>
    requestJson<SktimeTaskResult<SktimeAnalyzeResult>>(`/tasks/${encodeURIComponent(taskId)}`)
  )
}

export async function exportMarketSktimeResultArtifact(
  resultId: string,
  artifactKey: 'leaderboard' | 'predictions' | 'diagnostics' | 'decision' | 'package'
) {
  return wrapRequest(`导出 sktime ${artifactKey}`, async () => {
    const response = await authFetch(
      `/results/${encodeURIComponent(resultId)}/export/${encodeURIComponent(artifactKey)}`
    )
    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`)
    }
    const blob = await response.blob()
    const disposition = response.headers.get('Content-Disposition') || ''
    const match = disposition.match(/filename=([^;]+)/i)
    const fallbackExt = artifactKey === 'package' ? 'xlsx' : 'csv'
    const filename = match?.[1]?.trim() || `${resultId}-${artifactKey}.${fallbackExt}`
    return { blob, filename }
  })
}

export async function getMarketSktimeResultVersions(resultId: string) {
  return wrapRequest('获取 sktime 结果版本列表', async () =>
    requestJson<ForecastVersionPayload[]>(`/results/${encodeURIComponent(resultId)}/versions`)
  )
}

export async function updateMarketSktimeResultVersion(
  resultId: string,
  versionId: string,
  payload: SktimeVersionUpdatePayload
) {
  return wrapRequest('更新 sktime 结果版本', async () =>
    requestJson<ForecastVersionPayload>(
      `/results/${encodeURIComponent(resultId)}/versions/${encodeURIComponent(versionId)}`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      }
    )
  )
}

export async function getMarketSktimeBiasReviews(resultId: string) {
  return wrapRequest('获取 sktime 偏差复盘列表', async () =>
    requestJson<ForecastBiasReviewPayload[]>(
      `/results/${encodeURIComponent(resultId)}/bias-reviews`
    )
  )
}

export async function updateMarketSktimeBiasReview(
  reviewId: string,
  payload: SktimeBiasReviewUpdatePayload
) {
  return wrapRequest('更新 sktime 偏差复盘', async () =>
    requestJson<ForecastBiasReviewPayload>(`/bias-reviews/${encodeURIComponent(reviewId)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
  )
}

export async function getMarketSktimeTemplates() {
  return wrapRequest('获取 sktime 模板列表', async () =>
    requestJson<SktimeTemplateRecord[]>('/templates')
  )
}

export async function saveMarketSktimeTemplate(payload: {
  name: string
  model_key: string
  params: Record<string, unknown>
  visibility: string
}) {
  return wrapRequest('保存 sktime 模板', async () =>
    requestJson<SktimeTemplateRecord>('/templates', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
  )
}

export async function testProjectSeriesSource(params: { source_key: string; symbol?: string }) {
  return wrapRequest('测试项目内量化源连接', async () =>
    requestJson<SktimeProjectSourceStatus>('/project-series/test-source', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        source_key: params.source_key,
        symbol: params.symbol
      })
    })
  )
}

export async function fetchProjectSeries(params: SktimeProjectSeriesRequest) {
  return wrapRequest('加载项目内序列', async () =>
    requestJson<SktimeProjectSeriesResponse>('/project-series', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        source_key: params.source_key,
        field: params.field,
        exogenous_fields: params.exogenous_fields,
        symbol: params.symbol,
        start_date: params.start_date,
        end_date: params.end_date,
        frequency: params.frequency
      })
    })
  )
}

export async function previewProjectSeries(params: SktimeProjectSeriesRequest) {
  return wrapRequest('预检查项目内序列', async () =>
    requestJson<SktimeProjectSeriesResponse>('/project-series/preview', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        source_key: params.source_key,
        field: params.field,
        exogenous_fields: params.exogenous_fields,
        symbol: params.symbol,
        start_date: params.start_date,
        end_date: params.end_date,
        frequency: params.frequency
      })
    })
  )
}

export async function fetchMarketSeries(params: {
  source: string
  symbol: string
  start_date?: string
  end_date?: string
  frequency?: string
}) {
  return wrapRequest('加载市场序列', async () =>
    requestJson<{
      source: string
      symbol: string
      points: Array<{ timestamp: string; value: number | null }>
    }>('/market-data', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        source: params.source,
        symbol: params.symbol,
        start_date: params.start_date,
        end_date: params.end_date,
        frequency: params.frequency
      })
    })
  )
}
