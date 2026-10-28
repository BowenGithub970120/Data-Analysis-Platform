/**
 * 数据中心 API（前端客户端）
 * 对接后端 /api/v1/datacenter/* 路由
 *
 * 提供数据源查询、表结构浏览、数据预览、质量报告和同步功能。
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { get, post } = createApi(API_PREFIX.QUANT_DATA_CENTER)

// ── 类型定义 ─────────────────────────────────────────────────────

export interface DataSourceItem {
  id: string
  name: string
  type: string
  status: 'connected' | 'disconnected' | 'error'
  tableCount: number
  lastSyncAt: string | null
  description: string
}

export interface DataPreviewColumn {
  name: string
  type: string
  nullable: boolean
}

export interface DataPreviewResult {
  columns: DataPreviewColumn[]
  rows: Array<Record<string, string | number | null>>
  total: number
  page: number
  page_size: number
}

export interface DataQualityReport {
  source_id: string
  table_name: string
  completeness: number
  freshness: {
    last_update: string
    staleness_minutes: number
  }
  null_columns: Array<{ column: string; null_count: number; null_ratio: number }>
  outlier_columns: Array<{ column: string; outlier_count: number }>
  duplicate_rows: number
  overall_score: number
}

export interface SyncSourceResult {
  task_id: string
}

/** 同步任务状态（来自 datacenter.db data_sync_tasks） */
export interface SyncTaskStatus {
  task_id: string
  source_id: string
  table_name: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  records_synced: number
  error_message: string | null
  start_time: string | null
  end_time: string | null
}

// ── API 端点 ─────────────────────────────────────────────────────

export const dataCenterApi = {
  /** 列出所有数据源状态 */
  getSources() {
    return get<DataSourceItem[]>('/sources')
  },

  /** 列出数据源下的表 */
  getSourceTables(sourceId: string) {
    return get<string[]>(`/sources/${encodeURIComponent(sourceId)}/tables`)
  },

  /** 预览数据表内容 */
  previewData(params: {
    source_id: string
    table_name: string
    page?: number
    page_size?: number
  }) {
    return post<DataPreviewResult>('/preview', params)
  },

  /** 获取数据质量报告 */
  getDataQuality(sourceId: string, tableName: string) {
    return get<DataQualityReport>(
      `/quality/${encodeURIComponent(sourceId)}/${encodeURIComponent(tableName)}`
    )
  },

  /** 触发数据源同步（返回 task_id，后台真实落库元数据） */
  syncSource(sourceId: string) {
    return post<SyncSourceResult>(`/sources/${encodeURIComponent(sourceId)}/sync`)
  },

  /** 查询同步任务状态（供轮询） */
  getSyncTask(taskId: string) {
    return get<SyncTaskStatus>(`/sync-tasks/${encodeURIComponent(taskId)}`)
  }
}

export default dataCenterApi
