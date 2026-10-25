/**
 * DataCenter (数据中心) API module
 * 对接后端 /api/v1/datacenter/* 路由
 */
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { req } = createApi(API_PREFIX.DATA_CENTER)

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export type DataSourceType = 'database' | 'api' | 'file' | 'stream'
export type SyncStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled'

export interface DataSource {
  id: string
  name: string
  type: DataSourceType
  connection_config: ConnectionConfig
  description: string
  status: 'active' | 'inactive'
  created_at: string
  updated_at: string
}

export interface ConnectionConfig {
  host?: string
  port?: number
  database?: string
  username?: string
  password?: string
  url?: string
  file_path?: string
  format?: string
  [key: string]: unknown
}

export interface DataTable {
  id: string
  data_source_id: string
  data_source_name?: string
  name: string
  table_name: string
  description: string
  columns: TableColumn[]
  row_count: number
  last_sync_at: string
  created_at: string
  updated_at: string
}

export interface TableColumn {
  name: string
  type: string
  nullable: boolean
  is_primary_key: boolean
  description?: string
}

export interface SyncTask {
  id: string
  data_source_id: string
  data_source_name?: string
  target_table_id: string
  target_table_name?: string
  status: SyncStatus
  schedule: string
  last_run_at: string
  last_result: SyncResult
  created_at: string
  updated_at: string
}

export interface SyncResult {
  status: 'success' | 'failed'
  rows_synced: number
  duration: number
  error_message?: string
  started_at: string
  completed_at: string
}

export interface PaginationParams {
  page?: number
  page_size?: number
  keyword?: string
}

export interface DataSourceListParams extends PaginationParams {
  type?: DataSourceType
  status?: string
}

export interface DataTableListParams extends PaginationParams {
  data_source_id?: string
}

export interface SyncTaskListParams extends PaginationParams {
  data_source_id?: string
  status?: SyncStatus
}

export interface DataSourceCreatePayload {
  name: string
  type: DataSourceType
  connection_config: ConnectionConfig
  description?: string
}

export interface SyncTaskCreatePayload {
  data_source_id: string
  target_table_id: string
  schedule?: string
}

// ─── API 客户端 ─────────────────────────────────────────────────────────────

export const datacenterApi = {
  // ── 数据源管理 ───────────────────────────────────────────────────────────

  /** 获取数据源列表 */
  fetchDataSources(params?: DataSourceListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: DataSource[]; total: number }>(qs ? `/sources?${qs}` : '/sources')
  },

  /** 获取单个数据源 */
  fetchDataSourceById(id: string) {
    return req<DataSource>(`/sources/${id}`)
  },

  /** 创建数据源 */
  createDataSource(payload: DataSourceCreatePayload) {
    return req<DataSource>('/sources', { method: 'POST', body: payload })
  },

  /** 更新数据源 */
  updateDataSource(id: string, payload: Partial<DataSourceCreatePayload>) {
    return req<DataSource>(`/sources/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除数据源 */
  deleteDataSource(id: string) {
    return req<{ deleted: boolean; id: string }>(`/sources/${id}`, { method: 'DELETE' })
  },

  /** 激活数据源连接 */
  activateDataSource(id: string) {
    return req<{ success: boolean; message: string }>(`/sources/${id}/activate`, {
      method: 'POST'
    })
  },

  /** 停用数据源连接 */
  deactivateDataSource(id: string) {
    return req<{ success: boolean; message: string }>(`/sources/${id}/deactivate`, {
      method: 'POST'
    })
  },

  // ── 数据表管理 ───────────────────────────────────────────────────────────

  /** 获取数据表列表 */
  fetchDataTables(params?: DataTableListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: DataTable[]; total: number }>(qs ? `/tables?${qs}` : '/tables')
  },

  /** 获取单个数据表 */
  fetchDataTableById(id: string) {
    return req<DataTable>(`/tables/${id}`)
  },

  /** 创建数据表 */
  createDataTable(payload: {
    data_source_id: string
    name: string
    table_name: string
    description?: string
  }) {
    return req<DataTable>('/tables', { method: 'POST', body: payload })
  },

  /** 更新数据表 */
  updateDataTable(id: string, payload: Partial<{ name: string; description: string }>) {
    return req<DataTable>(`/tables/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除数据表 */
  deleteDataTable(id: string) {
    return req<{ deleted: boolean; id: string }>(`/tables/${id}`, { method: 'DELETE' })
  },

  // ── 同步任务管理 ─────────────────────────────────────────────────────────

  /** 获取同步任务列表 */
  fetchSyncTasks(params?: SyncTaskListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<{ data: SyncTask[]; total: number }>(qs ? `/tasks?${qs}` : '/tasks')
  },

  /** 获取单个同步任务 */
  fetchSyncTaskById(id: string) {
    return req<SyncTask>(`/tasks/${id}`)
  },

  /** 创建同步任务 */
  createSyncTask(payload: SyncTaskCreatePayload) {
    return req<SyncTask>('/tasks', { method: 'POST', body: payload })
  },

  /** 更新同步任务 */
  updateSyncTask(id: string, payload: Partial<SyncTaskCreatePayload>) {
    return req<SyncTask>(`/tasks/${id}`, { method: 'PUT', body: payload })
  },

  /** 删除同步任务 */
  deleteSyncTask(id: string) {
    return req<{ deleted: boolean; id: string }>(`/tasks/${id}`, { method: 'DELETE' })
  },

  /** 启动同步任务 */
  runSyncTask(id: string) {
    return req<{ started: boolean; task_id: string }>(`/tasks/${id}/start`, { method: 'POST' })
  },

  /** 完成同步任务 */
  completeSyncTask(id: string, recordsSynced = 0) {
    return req<{ completed: boolean; task_id: string }>(
      `/tasks/${id}/complete?recordsSynced=${recordsSynced}`,
      {
        method: 'POST'
      }
    )
  },

  /** 标记同步任务失败 */
  failSyncTask(id: string, errorMessage = '') {
    return req<{ failed: boolean; task_id: string }>(
      `/tasks/${id}/fail?errorMessage=${encodeURIComponent(errorMessage)}`,
      {
        method: 'POST'
      }
    )
  }
}

// Named exports for store imports (get* aliases for datacenter store)
export const getDataSources = datacenterApi.fetchDataSources
export const getDataSourceById = datacenterApi.fetchDataSourceById
export const createDataSource = datacenterApi.createDataSource
export const updateDataSource = datacenterApi.updateDataSource
export const deleteDataSource = datacenterApi.deleteDataSource
export const getDataTables = datacenterApi.fetchDataTables
export const getDataTableById = datacenterApi.fetchDataTableById
export const createDataTable = datacenterApi.createDataTable
export const updateDataTable = datacenterApi.updateDataTable
export const deleteDataTable = datacenterApi.deleteDataTable
export const getSyncTasks = datacenterApi.fetchSyncTasks
export const createSyncTask = datacenterApi.createSyncTask
export const updateSyncTask = datacenterApi.updateSyncTask
export const runSyncTask = datacenterApi.runSyncTask

export default datacenterApi
