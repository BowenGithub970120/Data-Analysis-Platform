import { getErrorMessage } from '@/utils/error'
import { authFetch } from '@/utils/http/auth-fetch'
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { logger } from '@/utils/logger'

/** market-insight 模块统一 API 客户端 */
const _api = createApi(API_PREFIX.MARKET_INSIGHT)

export interface MarketInsightSourceConfig {
  data_source_mode?: string
  last_synced_at?: string | null
  tables?: Record<string, number>
  uploaded_filename?: string
  target_col?: string
  target_label?: string
  selected_feature_columns?: string[]
}

export interface MarketInsightAvailableColumn {
  col_key: string
  col_label: string
  original_col?: string
  sample_values?: number[]
  source?: string
  product_category?: string
  metric_name?: string
  caliber?: string
  region_name?: string
  region_scope?: string
  trade_mode?: string
  display_label?: string
}

export interface MarketInsightFeatureTreeNode {
  value: string
  label: string
  children?: MarketInsightFeatureTreeNode[]
  isDataSource?: boolean
  isGroup?: boolean
  disabled?: boolean
}

export interface MarketInsightSelectorOption {
  value: string
  label: string
}

export interface MarketInsightSelectorFieldSchema {
  field: string
  label: string
  control?: 'select' | 'static'
  options?: MarketInsightSelectorOption[]
  default_value?: string
  depends_on?: string
  option_map?: Record<string, MarketInsightSelectorOption[]>
  static_text?: string
}

export interface MarketInsightCustomsBlockSchema {
  key: string
  label: string
  base_filters?: Record<string, string[]>
  fields: MarketInsightSelectorFieldSchema[]
}

export interface MarketInsightFeatureSourceSchema {
  sheet_name: string
  source_code: string
  selector_mode: 'ordered_fields' | 'customs_blocks'
  selector_fields?: MarketInsightHistoryFilterOption[]
  customs_blocks?: MarketInsightCustomsBlockSchema[]
  feature_tree: MarketInsightFeatureTreeNode[]
}

export interface MarketInsightFeatureSchemaResponse {
  data_source_mode?: string
  sources: MarketInsightFeatureSourceSchema[]
  feature_tree: MarketInsightFeatureTreeNode[]
}

export interface MarketInsightTrainingFeatureColumn extends MarketInsightAvailableColumn {
  coverage_ratio?: number
  training_rule?: string
}

export interface MarketInsightTrainingFeaturePlanResponse {
  data_source_mode?: string
  columns: MarketInsightTrainingFeatureColumn[]
  feature_tree: MarketInsightFeatureTreeNode[]
  dropped_columns?: Array<
    MarketInsightTrainingFeatureColumn & {
      drop_reason?: string
    }
  >
  sample_months?: number
}

export interface MarketInsightRuntimeConfig {
  min_train_size: number
  backtest_horizon: number
  rolling_mean_window: number
  country_share_window: number
  seasonal_period: number
  seasonal_model: 'additive' | 'multiplicative'
  interval_min_ratio: number
  interval_confidence_map: {
    high: number
    medium: number
    low: number
  }
  scenario_optimistic_pct: number
  scenario_pessimistic_pct: number
  version_retention_limit: number
  version_list_limit: number
  bias_preview_limit: number
  default_backcast_count: number
  available_horizons: number[]
  available_history_windows: number[]
  available_target_months?: string[]
  available_backcast_months?: string[]
  available_models?: Array<{ label: string; value: string }>
  available_seasonal_models?: Array<{ label: string; value: 'additive' | 'multiplicative' }>
  available_seasonal_periods: number[]
  feature_lag_options?: number[]
  selected_feature_lags?: number[]
  feature_rolling_windows?: number[]
  feature_calendar_enabled?: boolean
  feature_include_arrive?: boolean
  feature_include_shipment?: boolean
  feature_include_price?: boolean
  residual_correction_enabled?: boolean
  ensemble_max_models?: number
  chart_focus?: 'total' | 'structure'
  chart_metric_mode?: 'level' | 'share'
  chart_show_forecast_band?: boolean
  chart_show_country_share?: boolean
  /** 前端预测参数：模型策略（auto/recommended/具体模型key） */
  model_mode?: string
  /** 前端预测参数：历史窗口月数 */
  history_window?: number
  /** 前端预测参数：目标月份 */
  target_month?: string
  /** 前端预测参数：回看目标月份列表 */
  backcast_targets?: string[]
  /** JSON 字符串，模型级自定义参数 */
  model_params?: string
  // MAPE 评估参数
  mape_decay_enabled?: boolean
  mape_decay_rate?: number
  mape_segment_windows?: number[]
  mape_show_trend_signal?: boolean
}

export interface MarketInsightControls {
  horizon: number
  model_mode: string
  history_window: number
  target_month: string
  latest_actual_month?: string
  backcast_targets?: string
  seasonal_period: number
  seasonal_model: 'additive' | 'multiplicative'
  // 运行时调参
  min_train_size?: number
  backtest_horizon?: number
  rolling_mean_window?: number
  country_share_window?: number
  interval_min_ratio?: number
  scenario_optimistic_pct?: number
  scenario_pessimistic_pct?: number
  feature_lag_options?: number[]
  selected_feature_lags?: number[]
  feature_rolling_windows?: number[]
  feature_calendar_enabled?: boolean
  feature_include_arrive?: boolean
  feature_include_shipment?: boolean
  feature_include_price?: boolean
  residual_correction_enabled?: boolean
  ensemble_max_models?: number
  // 图表控制
  chart_focus?: 'total' | 'structure'
  chart_metric_mode?: 'level' | 'share'
  chart_show_forecast_band?: boolean
  chart_show_country_share?: boolean
  // 模型策略
  model_strategy?: 'auto' | 'manual' | 'recommended'
  recommended_model_mode?: string
  recommended_model_reason?: string
  model_recommendations?: Array<{
    value: string
    label: string
    reason: string
    priority: number
    mape?: number | null
    mbe?: number | null
    peak_deviation?: number | null
  }>
  // 可选项
  available_models?: Array<{ label: string; value: string }>
  available_horizons?: number[]
  available_history_windows?: number[]
  available_target_months?: string[]
  available_backcast_months?: string[]
  available_seasonal_periods?: number[]
  available_seasonal_models?: Array<{ label: string; value: 'additive' | 'multiplicative' }>
  default_backcast_targets?: string[]
  // MAPE 评估显示控制
  mape_decay_enabled?: boolean
  mape_decay_rate?: number
  mape_segment_windows?: number[]
  mape_show_trend_signal?: boolean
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

export interface MarketInsightSummary {
  model_mode: string
  target_month: string
  data_cutoff_date?: string
  history_window?: number
  horizon?: number
  seasonal_period?: number
  seasonal_model?: 'additive' | 'multiplicative'
  total_forecast: number
  confidence_level: string
  selected_model: string
  confidence_intervals?: Record<string, ForecastIntervalPayload>
  scenarios?: Record<string, ForecastScenarioPayload>
  country_forecast: Record<string, number>
  selected_model_metrics: {
    mape: number
    mae: number
    rmse?: number
    mbe?: number | null
    peak_deviation?: number | null
    sample_size?: number
    uses_autoregression?: boolean
    model_family?: string
    feature_count?: number
    residual_correction_applied?: boolean
    ensemble_members?: string[]
    ensemble_weights?: Record<string, number>
    top_features?: string[]
    white_noise_pass?: number
    decay_mape?: number
    segment_mape?: Record<string, number | null>
    trend_signal?: string
    [key: string]: unknown
  }
  forecast_compare: {
    previous_total_forecast: number
    forecast_change: number
  }
  summary_text?: string
  quality?: {
    backtest_count?: number
    backtest_mae?: number
    backtest_mape?: number
    backtest_rmse?: number
    backtest_r2?: number
    rolling_mae?: number
    rolling_mape?: number
    decay_mape?: number
    segment_mape?: Record<string, number | null>
    trend_signal?: string
    seasonal_strength?: number
    residual_stationarity?: string
    residual_autocorr?: string
    month_end_end?: string
    raw_end?: string
    [key: string]: unknown
  }
  available_models?: string[]
  backtest_preview?: Array<{
    month: string
    actual?: number
    predicted?: number
    lower_bound?: number
    upper_bound?: number
  }>
  used_columns?: string[]
  unused_columns?: string[]
}

export interface MarketInsightModelRow {
  model_key: string
  model_name: string
  horizon: number
  horizon_name: string
  mae: number
  mape: number
  rmse: number
  r2: number
  is_recommended: boolean
}

/** 后端 /report 返回的 modelRows 实际结构（key 与 MarketInsightModelRow 不同） */
export interface MarketInsightModelResultRow {
  model_name: string
  backtest_mape: number
  backtest_mae: number
  backtest_rmse: number
  backtest_mbe?: number | null
  backtest_peak_deviation?: number | null
  backtest_r2?: number
  error_message?: string | null
  status?: string
  /** 后端有时只塞 name 不塞 mape/mae/rmse */
  [key: string]: unknown
}

// ── 多模型诊断：按 modelKey 索引的全量诊断数据 ─────────────────────
/**
 * modelKey → 该模型的完整诊断数据
 * 来源：后端 result_builder.py 在构建 modelDetailMap 时，对每个 modelKey
 * 都调用 build_model_diagnostics() 并存入 modelDetailMap[modelKey].model_diagnostics。
 * 本类型仅是前端派生视图，不参与序列化。
 */
export type ModelDiagnosticsMap = Record<string, ModelDiagnosticsData>

/** 每模型详细结果（预测值 + 指标 + 国别分配），供前端免训练切换展示 */
export interface MarketInsightModelDetail {
  model_key: string
  model_name: string
  forecast_value: number
  metrics: {
    mape: number | null
    mae: number | null
    rmse: number | null
    mbe?: number | null
    peak_deviation?: number | null
  }
  country_forecast: Record<string, number>
  error_message?: string | null
  status?: string
  /** 预测区间上下界（仅主模型用） */
  forecast_interval?: unknown
  /** 预测时间序列（分月度） */
  forecast_timeline_rows?: Array<{ month: string; value: number }>
  /** 总进口分月度时序 */
  total_line_rows?: Array<{ month: string; value: number }>
  /** 国别分月度时序 */
  country_line_rows?: Array<{ month: string; country: string; value: number }>
  /** 模型诊断图表数据（P0：多模型诊断 tab 使用） */
  model_diagnostics?: ModelDiagnosticsData
}

/** 分国预测结果详情 */
export interface CountryModelDetail {
  country_key: string
  country_label: string
  col_key: string
  model_name: string
  model_key: string
  forecast_value: number
  forecast_values_timeline: number[]
  backtest_mape: number | null
  backtest_mae: number | null
  backtest_rmse: number | null
  status: string
  error_message?: string | null
  /** 模型残差（供诊断Tab深度图表） */
  residuals?: number[] | null
  /** 模型预测值（供诊断Tab深度图表） */
  predictions?: number[] | null
}

export interface MarketInsightBacktestRow {
  month: string
  actual: number | null
  predicted: number | null
  lower_bound?: number | null
  upper_bound?: number | null
  error?: number | null
  abs_error?: number | null
  pct_error?: number | null
}

export interface MarketInsightFieldUsageRow {
  field_name: string
  table_name: string
  usage_count: number
  usage_type: 'feature' | 'target' | 'filter'
}

export interface MarketInsightUnusedFieldRow {
  field_name: string
  table_name: string
  last_updated?: string
}

export interface MarketInsightHistoryRow {
  date: string
  [key: string]: string | number | null
}

export interface MarketInsightHistoryFieldMeta {
  field_name: string
  field_label: string
  table_name: string
  data_type: 'number' | 'date' | 'string'
  null_count: number
  null_pct: number
  unique_count: number
  sample_values?: string[]
}

export interface MarketInsightHistorySheetRow {
  sheet_name: string
  header_row_index: number
  date_col_index: number
  segment_count: number
  segments: string[]
}

export interface MarketInsightHistoryFilterOption {
  field: string
  label: string
  options: string[]
}

export interface MarketInsightHistoryValidationIssue {
  severity: 'error' | 'warning' | 'info'
  field_name: string
  message: string
  row_count?: number
}

export interface MarketInsightPivotColumn {
  key: string
  label: string
  field: string
}

export interface MarketInsightPivotConfig {
  field: string
  label: string
  columns: MarketInsightPivotColumn[]
}

export interface MarketInsightPivotRow {
  [key: string]: string | number | null
}

export interface MarketInsightHistoryTableResponse {
  columns: MarketInsightHistoryFieldMeta[]
  rows: MarketInsightHistoryRow[]
  pivot_config?: MarketInsightPivotConfig
  pivot_rows?: MarketInsightPivotRow[]
  validation_issues?: MarketInsightHistoryValidationIssue[]
  filter_options?: MarketInsightHistoryFilterOption[]
  note_value?: string
  footer_meta?: { unit: string; frequency: string }
  pagination?: {
    current: number
    size: number
    total: number
  }
}

export interface MarketInsightDynamicFieldPoint {
  date: string
  value: number | null
}

export interface MarketInsightDynamicFieldGroup {
  field_name: string
  field_label: string
  points: MarketInsightDynamicFieldPoint[]
  trend?: 'rising' | 'falling' | 'stable'
  trend_strength?: number
}

export interface MarketInsightForecastBreakdownRow {
  month: string
  country: string
  country_label?: string
  actual_value?: number | null
  forecast_value: number | null
  lower_bound?: number | null
  upper_bound?: number | null
  confidence?: number | null
  share_pct?: number | null
  share_lower?: number | null
  share_upper?: number | null
}

export interface MarketInsightModelInterpretation {
  positive_factors: Array<{
    feature: string
    contribution: number
    direction: 'increase' | 'decrease'
  }>
  negative_factors: Array<{
    feature: string
    contribution: number
    direction: 'increase' | 'decrease'
  }>
  summary: string
}

export interface MarketInsightChartRow {
  month: string
  actual: number | null
  forecast: number | null
  lower_bound?: number | null
  upper_bound?: number | null
}

export interface MarketInsightBackcastRow {
  target_month: string
  forecast_value: number
  lower_bound?: number
  upper_bound?: number
}

export interface ForecastBiasReviewPreviewRow {
  target_month: string
  previous_forecast: number
  actual_value: number
  forecast_bias: number
  bias_ratio?: number
}

export interface MarketInsightDecompositionPoint {
  date: string
  value: number
}

export interface MarketInsightSeriesDecomposition {
  source_name?: string
  source_label?: string
  trend: MarketInsightDecompositionPoint[]
  seasonal: MarketInsightDecompositionPoint[]
  residual: MarketInsightDecompositionPoint[]
}

// ── 模型诊断图表类型 ───────────────────────────────────────────────

/** 滞后项系数（后端 diagnostics_coefficients.py 标准化输出） */
export interface LagCoefficient {
  /** 兼容旧数据；新数据用 name */
  lag?: number
  /** 显示名（如 "AR L1" / "季节周期 (s)" / "集成权重-SARIMA"）*/
  name?: string
  coef: number
  ci_lower: number
  ci_upper: number
  /** 分类，用于配色：ar / ma / sar / sma / feature / intercept / weight / importance / residual / exog / info */
  category?: string
}

/** Bootstrap 置信区间数据（P2，独立端点） */
export interface BootstrapBandData {
  months: string[]
  point_forecast: number[]
  lower_band: number[]
  upper_band: number[]
  confidence_level: number
  n_iterations: number
}

/** 模型诊断图表数据聚合 */
export interface ModelDiagnosticsData {
  model_family: string
  is_time_series: boolean

  // P0-1: 残差诊断
  residuals: number[]
  residual_dates: string[]
  residual_histogram_bins: number[]
  residual_histogram_counts: number[]
  residual_kde_x: number[]
  residual_kde_y: number[]

  // P0-2: ACF 残差自相关
  residual_acf_lags: number[]
  residual_acf_values: number[]
  residual_acf_ci_upper: number[]
  residual_acf_ci_lower: number[]

  // P0-3: 滚动预测绝对误差
  rolling_ae_months: string[]
  rolling_ae_values: number[]
  rolling_ae_mae: number

  // P1-1: ACF & PACF 原始序列
  series_acf_lags: number[]
  series_acf_values: number[]
  series_pacf_lags: number[]
  series_pacf_values: number[]

  // P1-2: 相空间散点
  phase_space_x: number[]
  phase_space_y: number[]
  phase_space_regression_slope: number
  phase_space_regression_intercept: number

  // P2-2: 滞后项系数
  lag_coefficients: LagCoefficient[]

  // §4 Bootstrap 预测置信区间（训练阶段已算好，无需单独端点）
  bootstrap_months: string[]
  bootstrap_point_forecast: number[]
  bootstrap_lower_band: number[]
  bootstrap_upper_band: number[]
  bootstrap_confidence_level: number
  bootstrap_n_iterations: number
}

export interface MarketInsightReport {
  summary: MarketInsightSummary
  controls?: MarketInsightControls
  runtimeConfig?: MarketInsightRuntimeConfig
  sourceConfig?: MarketInsightSourceConfig
  backtest_rows: MarketInsightBacktestRow[]
  forecast_timeline: MarketInsightChartRow[]
  backtest_timeline: MarketInsightChartRow[]
  total_series_rows: MarketInsightChartRow[]
  country_series_rows: Record<string, MarketInsightChartRow[]>
  forecast_breakdown: MarketInsightForecastBreakdownRow[]
  backcast_rows: MarketInsightBackcastRow[]
  decomposition: MarketInsightSeriesDecomposition
  model_interpretation?: MarketInsightModelInterpretation
  // camelCase 字段（后端直接返回 camelCase key）
  forecastInterval?: ForecastIntervalPayload
  forecastScenarios?: ForecastScenarioPayload[]
  forecastVersion?: ForecastVersionPayload
  forecastVersionList?: ForecastVersionPayload[]
  biasReviewPreview?: ForecastBiasReviewPreviewRow[]
  forecastBreakdownRows?: MarketInsightForecastBreakdownRow[]
  forecastTimelineRows?: MarketInsightForecastBreakdownRow[]
  totalSeriesRows?: MarketInsightChartRow[]
  countryStructureRows?: MarketInsightChartRow[]
  seasonalDecomposition?: MarketInsightSeriesDecomposition
  seasonalDecompositionMap?: Record<string, MarketInsightSeriesDecomposition | undefined>
  backcastRows?: MarketInsightBackcastRow[]
  /** 后端 /report 返回的每模型指标列表 */
  modelRows?: MarketInsightModelResultRow[]
  /** 后端 /report 返回的每模型详细结果（预测值/指标/国别），供前端免训练切换 */
  modelDetailMap?: Record<string, MarketInsightModelDetail>
  /** 模型诊断图表数据（P0，新增） */
  modelDiagnostics?: ModelDiagnosticsData
  /** 分国深度诊断图表数据：country_label → 诊断数据（直方图/ACF/PACF/相空间） */
  countryDiagnosticsMap?: Record<string, ModelDiagnosticsData>
  /** 分国预测结果：country_key → 预测结果详情 */
  countryModelDetailMap?: Record<string, CountryModelDetail>
  /** 分国预测加总预测值 */
  bottomUpTotalForecast?: number | null
  /** 分国预测时间轴 */
  bottomUpTotalTimeline?: number[]
  quality: {
    backtest_count: number
    backtest_mae: number
    backtest_mape: number
    backtest_rmse: number
    backtest_r2: number
    rolling_mae?: number
    rolling_mape?: number
    decay_mape?: number
    segment_mape?: Record<string, number | null>
    trend_signal?: string
    seasonal_strength?: number
    residual_stationarity?: string
    residual_autocorr?: string
    month_end_end?: string
    raw_end?: string
  }
}

export async function getMarketInsightSourceConfig() {
  try {
    const result = await _api.get<MarketInsightSourceConfig>('/source-config')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取行情分析数据源配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function setMarketInsightTargetConfig(
  target_col: string,
  target_label: string,
  data_source_mode: string = 'preset',
  selected_feature_columns?: string[]
) {
  try {
    const result = await _api.post<MarketInsightSourceConfig>('/source-config', {
      target_col,
      target_label,
      data_source_mode,
      selected_feature_columns: selected_feature_columns || []
    })
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('保存目标列配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMarketInsightAvailableColumns() {
  try {
    const result = await _api.get<MarketInsightAvailableColumn[]>('/available-columns')
    return { data: result ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取可用目标列失败:', error)
    return { data: [] as MarketInsightAvailableColumn[], error: getErrorMessage(error) }
  }
}

export async function getMarketInsightFeatureColumnSchema() {
  try {
    const result = await _api.get<MarketInsightFeatureSchemaResponse>('/feature-column-schema')
    return { data: result ?? null, error: null }
  } catch (error: unknown) {
    logger.error('获取特征列 schema 失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMarketInsightTrainingFeaturePlan() {
  try {
    const result =
      await _api.get<MarketInsightTrainingFeaturePlanResponse>('/training-feature-plan')
    return { data: result ?? null, error: null }
  } catch (error: unknown) {
    logger.error('获取训练特征计划失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export interface MarketInsightSegmentMeta {
  field_name: string
  field_label: string
  table_name: string
  segment_values: string[]
}

export interface MarketInsightSheetAnalysis {
  sheet_name: string
  header_row_index: number
  date_col_index: number
  row_count: number
  data_row_count: number
  date_range?: string
  column_count: number
  segments: string[]
  segment_metas?: MarketInsightSegmentMeta[]
  error?: string
}

export interface MarketInsightAnalyzeResponse {
  sheets: MarketInsightSheetAnalysis[]
  uploaded_filename: string
}

export interface MarketInsightUploadResponse {
  sheets: MarketInsightSheetAnalysis[]
  tables: Record<string, number>
  uploaded_filename: string
}

export async function uploadMarketInsightSource(file: File) {
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await authFetch(`${API_PREFIX.MARKET_INSIGHT}/upload-source`, {
      method: 'POST',
      body: formData
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = await res.json()
    const result: MarketInsightUploadResponse = payload?.data ?? payload
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('上传行情分析数据源失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function analyzeMarketInsightExcel(file?: File) {
  try {
    if (file) {
      const formData = new FormData()
      formData.append('file', file)
      const res = await authFetch(`${API_PREFIX.MARKET_INSIGHT}/analyze`, {
        method: 'POST',
        body: formData
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const payload = await res.json()
      const result: MarketInsightAnalyzeResponse = payload?.data ?? payload
      return { data: result, error: null }
    } else {
      const result = await _api.get<MarketInsightAnalyzeResponse>('/analyze')
      return { data: result, error: null }
    }
  } catch (error: unknown) {
    const msg = getErrorMessage(error)
    if (msg.includes('尚未配置数据源') || msg.includes('请先上传')) {
      logger.info('行情分析数据源尚未配置，等待用户上传 Excel')
    } else {
      logger.error('分析行情分析 Excel 结构失败:', error)
    }
    return { data: null, error: msg }
  }
}

export async function getMarketInsightHistoryTable(params?: {
  sheet_name?: string
  page?: number
  page_size?: number
  keyword?: string
  sort_by?: string
  sort_order?: 'asc' | 'desc'
  filters?: Record<string, string[]>
  table?: string
  pivot_config?: MarketInsightPivotConfig
}) {
  try {
    // filters 是复杂对象，需要 JSON 序列化后传给后端（后端按 str 类型接收再 json.loads）
    const normalized: Record<string, unknown> = { ...params }
    if (params?.filters != null) {
      normalized.filters = JSON.stringify(params.filters)
    }
    const result = await _api.get<MarketInsightHistoryTableResponse>('/history-table', normalized)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取行情分析历史数据表失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export interface MarketInsightReportParams {
  horizon?: number
  model_mode?: string
  history_window?: number
  target_month?: string
  /** 逗号分隔字符串 或 字符串数组（调用时自动合并） */
  backcast_targets?: string | string[]
  seasonal_period?: number
  seasonal_model?: 'additive' | 'multiplicative'
  /** JSON 字符串，模型级自定义参数 */
  model_params?: string
  /** 逗号分隔字符串 或 字符串数组，启用模型列表，不传则运行所有 */
  enabled_models?: string | string[]
  /** JSON 字符串，分国模型配置 {country_key: {model_mode, enabled_models}} */
  country_models?: string
}

export async function getMarketInsightReport(params?: MarketInsightReportParams) {
  try {
    // backcast_targets 支持数组，序列化为逗号分隔字符串传给后端
    const normalized: Record<string, unknown> = { ...(params || {}) }
    if (Array.isArray(normalized.backcast_targets)) {
      normalized.backcast_targets = (normalized.backcast_targets as string[]).join(',')
    }
    if (Array.isArray(normalized.enabled_models)) {
      normalized.enabled_models = (normalized.enabled_models as string[]).join(',')
    }
    const result = await _api.get<MarketInsightReport>('/report', normalized)
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取行情分析报告失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function saveMarketInsightForecastVersion(version: ForecastVersionPayload) {
  try {
    const result = await _api.post<SaveForecastVersionResult>('/forecast-versions', { version })
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('保存行情分析预测版本失败:', error)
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
    logger.error('删除行情分析预测版本失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getMarketInsightRuntimeConfig() {
  try {
    const result = await _api.get<MarketInsightRuntimeConfig>('/runtime-config')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取行情分析运行配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function saveMarketInsightRuntimeConfig(runtime_config: MarketInsightRuntimeConfig) {
  try {
    const result = await _api.post<{ success: boolean }>('/runtime-config', { runtime_config })
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('保存行情分析运行配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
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

// ============ 因子分析类型 ============

export interface FactorAnalysisEigenvalue {
  component: number
  eigenvalue: number
  variance_pct: number
  cumulative_pct: number
}

export interface FactorAnalysisLoading {
  variable: string
  component: number
  loading: number
  squared_loading: number
}

export interface FactorAnalysisRowCoordinate {
  date: string
  component: number
  coordinate: number
}

export interface FactorAnalysisColumnCoordinate {
  variable: string
  component: number
  coordinate: number
}

export interface FactorAnalysisBiplot {
  rowPoints: Array<{
    date: string
    x: number
    y: number
    component_x: number
    component_y: number
  }>
  columnArrows: Array<{
    variable: string
    x: number
    y: number
    component_x: number
    component_y: number
  }>
}

export interface FactorScoreSeries {
  component: number
  component_label: string
  dates: string[]
  values: number[]
}

export interface FactorNamingSuggestion {
  component: number
  suggested_name: string
  top_variables: string[]
  top_loadings: number[]
}

export interface FactorAnalysisResult {
  method: 'pca' | 'famd'
  variables: string[]
  n_components: number
  n_observations: number
  eigenvalues: FactorAnalysisEigenvalue[]
  loadings: FactorAnalysisLoading[]
  rowCoordinates: FactorAnalysisRowCoordinate[]
  columnCoordinates: FactorAnalysisColumnCoordinate[]
  variableContributions: Array<{ variable: string; component: number; contribution: number }>
  biplot: FactorAnalysisBiplot
  factorScoreSeries: FactorScoreSeries[]
  namingSuggestions: FactorNamingSuggestion[]
}

export interface FactorIndicator {
  value: string
  label: string
  source: string
  metric_name?: string
  region?: string
}

export interface FactorDataQuality {
  variable: string
  label: string
  total_rows: number
  valid_rows: number
  missing_rows: number
  missing_pct: number
  ok: boolean
  reason?: string
}

export async function getAvailableIndicators() {
  try {
    const data = await _api.get<FactorIndicator[]>('/factor-indicators')
    return { data: data ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取因子分析指标列表失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getFactorAnalysis(params: {
  method: 'pca' | 'famd'
  variables: string[]
  n_components?: number
  history_window?: number
}) {
  try {
    const data = await _api.get<FactorAnalysisResult>('/factor-analysis', {
      method: params.method,
      variables: params.variables.join(','),
      ...(params.n_components != null ? { n_components: params.n_components } : {}),
      ...(params.history_window != null ? { history_window: params.history_window } : {})
    })
    return { data: data ?? null, error: null }
  } catch (error: unknown) {
    logger.error('因子分析失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getFactorDataQuality(variables: string[], history_window = 36) {
  try {
    const data = await _api.get<FactorDataQuality[]>('/factor-data-quality', {
      variables: variables.join(','),
      history_window
    })
    return { data: data ?? [], error: null }
  } catch (error: unknown) {
    logger.error('获取因子数据质量失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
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

// ============ 巴西牛肉出口图表 ============

export interface BrazilExportChartData {
  dates: string[]
  quantity: (number | null)[]
  price: (number | null)[]
  unit_quantity: string
  unit_price: string
}

export async function getBrazilExportChartData() {
  try {
    const data = await _api.get<BrazilExportChartData>('/brazil-export-chart')
    return { data: data ?? null, error: null }
  } catch (error: unknown) {
    logger.error('获取巴西出口图表数据失败:', error)
    return { data: null, error: getErrorMessage(error) }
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

// ──────── 模型结果迁移（从后端 DB 历史记录 seed 到前端）────────
export async function getModelResultsHistory(): Promise<{
  data: Record<string, MarketInsightModelResultRow> | null
  error: string | null
}> {
  try {
    const result = await _api.get<Record<string, MarketInsightModelResultRow>>('/model-results')
    return { data: result ?? {}, error: null }
  } catch (error: unknown) {
    logger.error('获取模型历史结果失败:', error)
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
