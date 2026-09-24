/**
 * 因子分析（PCA / FAMD）。
 *
 * 包含特征值、载荷、行/列坐标、双标图、因子得分序列与命名建议等结果类型，
 * 以及指标列表、因子分析、数据质量三个接口。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'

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
