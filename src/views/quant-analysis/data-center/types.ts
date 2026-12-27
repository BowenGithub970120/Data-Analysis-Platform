/**
 * 数据中心 — TypeScript 类型定义
 *
 * 数据源配置、数据预览、数据质量报告的类型体系。
 */

/** 数据源连接状态 */
export type DataSourceStatus = 'connected' | 'disconnected' | 'error' | 'syncing'

/** 数据源类型枚举 */
export type DataSourceType =
  | 'xtquant'
  | 'akshare'
  | 'tushare'
  | 'csv'
  | 'mysql'
  | 'api'
  | 'sqlite'
  | 'crawler'
  | 'market_data'

/** 数据源摘要信息 */
export interface DataSourceSummary {
  id: string
  name: string
  type: DataSourceType
  status: DataSourceStatus
  tableCount: number
  lastSyncAt: string | null
  description: string
  /** 所属分组（数据库文件所在子目录名，如 app / cattle_global / crawler） */
  group?: string
}

/** 数据预览请求参数 */
export interface DataPreviewRequest {
  sourceId: string
  tableName: string
  page: number
  pageSize: number
}

/** 数据预览响应 */
export interface DataPreviewResponse {
  columns: Array<{ name: string; type: string; nullable: boolean }>
  rows: Record<string, unknown>[]
  total: number
  page: number
  pageSize: number
}

/** 数据质量报告 */
export interface DataQualityReport {
  sourceId: string
  tableName: string
  /** 完整性评分 0-100 */
  completeness: number
  /** 时效性信息 */
  freshness: {
    lastUpdate: string
    stalenessMinutes: number
  }
  /** 空值列统计 */
  nullColumns: Array<{ column: string; nullCount: number; nullRatio: number }>
  /** 异常值列统计 */
  outlierColumns: Array<{ column: string; outlierCount: number }>
  /** 重复行数 */
  duplicateRows: number
  /** 综合评分 0-100 */
  overallScore: number
}

/** API 统一响应格式 */
export interface ApiResponse<T> {
  code: number
  data: T
  message: string
}

/** 同步任务响应 */
export interface SyncTaskResponse {
  taskId: string
}
