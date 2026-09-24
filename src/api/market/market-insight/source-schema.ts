/**
 * 行情洞察数据源 / 特征列 Schema / Excel 上传与结构分析。
 *
 * 对应路由：available-columns、feature-column-schema、upload-source、analyze。
 * Sheet 解析结果类型（segment / sheet analysis）也放在这里，与上传链路同域。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'
import { authFetch } from '@/utils/http/auth-fetch'
import { API_PREFIX } from '@/config/app.config'
import type { MarketInsightHistoryFilterOption } from './history-table'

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
    logger.error('上传行情洞察数据源失败:', error)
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
      logger.info('行情洞察数据源尚未配置，等待用户上传 Excel')
    } else {
      logger.error('分析行情洞察 Excel 结构失败:', error)
    }
    return { data: null, error: msg }
  }
}
