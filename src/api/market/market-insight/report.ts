/**
 * 行情洞察报告与模型结果。
 *
 * 以 `MarketInsightReport` 为核心：汇总摘要、多模型结果、回测、预测拆解、
 * 模型解释、图表行、反向预测、偏差复核、序列分解，以及 Top-Down 基准与
 * 模型诊断数据结构；配套 `/report` 查询与 `/model-results` 结果迁移接口。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'
import type {
  MarketInsightSourceConfig,
  MarketInsightRuntimeConfig,
  MarketInsightControls
} from './runtime-config'
import type {
  ForecastIntervalPayload,
  ForecastScenarioPayload,
  ForecastVersionPayload
} from './forecast'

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
  /** 最优模型使用的外部变量列名列表（仅 ARIMAX/SARIMAX 有值） */
  exog_columns?: string[]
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
// ── Top-Down 基准参照类型 ─────────────────────────────────────────

export interface ModelSelectionLogEntry {
  step: string
  model?: string
  cv_mape?: number
  reason?: string
}

export interface AllModelResult {
  model_name: string
  backtest_mape: number | null
  backtest_mae: number | null
  backtest_rmse: number | null
  status: string
  is_optimal: boolean
}

export interface TopDownModelDetail {
  model_name: string
  model_key: string
  forecast_value: number | null
  backtest_mape: number | null
  backtest_mae: number | null
  backtest_rmse: number | null
  status: 'success' | 'failed'
  error_message: string | null
  model_selection_log: ModelSelectionLogEntry[]
  all_models_results: AllModelResult[]
}

/** 单个算法的层次调和结果 */
export interface ReconciliationResult {
  algorithm: 'proportional' | 'ols' | 'mint'
  /** 各国校准后预测值: { "巴西": 12345.67, "阿根廷": 5678.90, ... } */
  reconciled_forecasts: Record<string, number>
  /** 校准后总量 */
  reconciled_total: number
  /** 比例校准因子 (仅 proportional) */
  scaling_factor?: number | null
  /** OLS权重: { "巴西": 0.35, "阿根廷": 0.22, ... } (仅 ols) */
  ols_weights?: Record<string, number> | null
  /** MinT协方差矩阵 (仅 mint) */
  mint_cov_matrix?: number[][] | null
  /** 状态: success | skipped */
  status: 'success' | 'skipped'
  /** 跳过原因 (status=skipped 时) */
  skip_reason?: string | null
  /** v2: 各国调和后历史拟合值序列 { "brazil": [100, 110, ...], ... } */
  reconciled_history?: Record<string, number[]> | null
  /** v2: 调和后历史总量序列 [180, 200, ...] */
  reconciled_history_total?: number[] | null
  /** v2: 对应的时间标签 ["2024-01", "2024-02", ...] */
  history_months?: string[] | null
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
  /** 所有模型评估结果（诊断Tab对比用）：country_key → 所有模型评估结果列表 */
  countryAllModelsMap?: Record<string, MarketInsightModelResultRow[]>
  /** 分国预测结果：country_key → 预测结果详情 */
  countryModelDetailMap?: Record<string, CountryModelDetail>
  /** 分国预测加总预测值 */
  bottomUpTotalForecast?: number | null
  /** 分国预测时间轴 */
  bottomUpTotalTimeline?: number[]
  /** Top-Down 基准参照：总量预测值 */
  topDownTotalForecast?: number | null
  /** Top-Down 基准参照：预测时间轴 */
  topDownTotalTimeline?: number[]
  /** Top-Down 基准参照：模型详情 */
  topDownModelDetail?: TopDownModelDetail | null
  /** 层次调和结果映射: { "proportional": {...}, "ols": {...}, "mint": {...} } */
  reconciliationResults?: Record<string, ReconciliationResult> | null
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
    logger.error('获取行情洞察报告失败:', error)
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
