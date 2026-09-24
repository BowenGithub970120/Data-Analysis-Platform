/**
 * 行情洞察运行配置（数据源模式 + 控件配置）。
 *
 * 对应路由：GET /runtime-config、POST /runtime-config。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'

export interface MarketInsightSourceConfig {
  data_source_mode?: string
  last_synced_at?: string | null
  tables?: Record<string, number>
  uploaded_filename?: string
}
export interface MarketInsightRuntimeConfig {
  min_train_size: number
  rolling_mean_window: number
  seasonal_period: number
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
  residual_correction_enabled?: boolean
  ensemble_max_models?: number
  chart_focus?: 'total' | 'structure'
  chart_metric_mode?: 'level' | 'share'
  chart_show_fitted_lines?: boolean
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
  // 运行时调参（仅影响预测值的参数）
  min_train_size?: number
  rolling_mean_window?: number
  residual_correction_enabled?: boolean
  ensemble_max_models?: number
  // 图表控制
  chart_focus?: 'total' | 'structure'
  chart_metric_mode?: 'level' | 'share'
  chart_show_fitted_lines?: boolean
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
export async function getMarketInsightRuntimeConfig() {
  try {
    const result = await _api.get<MarketInsightRuntimeConfig>('/runtime-config')
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('获取行情洞察运行配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function saveMarketInsightRuntimeConfig(runtime_config: MarketInsightRuntimeConfig) {
  try {
    const result = await _api.post<{ success: boolean }>('/runtime-config', { runtime_config })
    return { data: result, error: null }
  } catch (error: unknown) {
    logger.error('保存行情洞察运行配置失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
