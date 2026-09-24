/**
 * 行情洞察历史数据表与透视配置。
 *
 * 包含历史行 / 字段元信息 / 校验问题 / 透视（pivot）与动态字段的类型定义，
 * 以及 `/history-table` 分页查询接口。
 */

import { getErrorMessage } from '@/utils/error'
import { logger } from '@/utils/logger'
import { _api } from './client'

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
    logger.error('获取行情洞察历史数据表失败:', error)
    return { data: null, error: getErrorMessage(error) }
  }
}
