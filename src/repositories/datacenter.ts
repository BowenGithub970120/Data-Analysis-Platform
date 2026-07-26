/**
 * DataCenter Repository — 数据中心领域数据访问层
 * 封装 @/api/datacenter 调用，解耦 Store 与 API 直连
 * 处理 API 返回类型与 Store 领域类型之间的映射
 */
import {
  getDataSources as apiGetDataSources,
  getDataSourceById as apiGetDataSourceById,
  createDataSource as apiCreateDataSource,
  updateDataSource as apiUpdateDataSource,
  deleteDataSource as apiDeleteDataSource,
  getDataTables as apiGetDataTables,
  getDataTableById as apiGetDataTableById,
  createDataTable as apiCreateDataTable,
  updateDataTable as apiUpdateDataTable,
  deleteDataTable as apiDeleteDataTable,
  getSyncTasks as apiGetSyncTasks,
  createSyncTask as apiCreateSyncTask,
  updateSyncTask as apiUpdateSyncTask,
  runSyncTask as apiRunSyncTask
} from '@/api/datacenter'
import type {
  DataSourceListParams as ApiDataSourceListParams,
  DataSourceCreatePayload as ApiDataSourceCreatePayload,
  DataTableListParams as ApiDataTableListParams,
  SyncTaskListParams as ApiSyncTaskListParams,
  SyncTaskCreatePayload as ApiSyncTaskCreatePayload
} from '@/api/datacenter'
import { mapToDcDataSources, mapToDcDataTables, mapToDcSyncTasks } from '@/utils/type-mapper'

// ─── Repository 层参数类型（供 Store 使用，避免 Store 引用 API 类型）────────

export interface DataSourceListParams {
  page?: number
  page_size?: number
  keyword?: string
  type?: string
  status?: string
}

export interface DataSourceCreatePayload {
  name: string
  type: string
  connection_config?: Record<string, unknown>
  description?: string
  [key: string]: unknown
}

export interface DataTableListParams {
  page?: number
  page_size?: number
  source_id?: string
  keyword?: string
}

export interface SyncTaskListParams {
  page?: number
  page_size?: number
  status?: string
  keyword?: string
}

export interface SyncTaskCreatePayload {
  data_source_id: string
  target_table_id: string
  schedule?: string
  [key: string]: unknown
}

// ─── Repository ──────────────────────────────────────────────────────────

export class DataCenterRepository {
  /** 获取数据源列表 */
  async fetchDataSources(params?: DataSourceListParams) {
    const result = await apiGetDataSources(params as ApiDataSourceListParams | undefined)
    return {
      data: mapToDcDataSources(result.data ?? []),
      total: result.total
    }
  }

  /** 获取单个数据源详情 */
  async fetchDataSourceById(id: string) {
    return await apiGetDataSourceById(id)
  }

  /** 创建数据源 */
  async createDataSource(payload: DataSourceCreatePayload) {
    return await apiCreateDataSource(payload as ApiDataSourceCreatePayload)
  }

  /** 更新数据源 */
  async updateDataSource(id: string, payload: Partial<DataSourceCreatePayload>) {
    return await apiUpdateDataSource(id, payload as Partial<ApiDataSourceCreatePayload>)
  }

  /** 删除数据源 */
  async deleteDataSource(id: string) {
    return await apiDeleteDataSource(id)
  }

  /** 获取数据表列表 */
  async fetchDataTables(params?: DataTableListParams) {
    const result = await apiGetDataTables(params as ApiDataTableListParams | undefined)
    return {
      data: mapToDcDataTables(result.data ?? []),
      total: result.total
    }
  }

  /** 获取单个数据表详情 */
  async fetchDataTableById(id: string) {
    return await apiGetDataTableById(id)
  }

  /** 创建数据表 */
  async createDataTable(payload: {
    data_source_id: string
    name: string
    table_name: string
    description?: string
    [key: string]: unknown
  }) {
    return await apiCreateDataTable(payload as Parameters<typeof apiCreateDataTable>[0])
  }

  /** 更新数据表 */
  async updateDataTable(id: string, payload: Record<string, unknown>) {
    return await apiUpdateDataTable(id, payload as Parameters<typeof apiUpdateDataTable>[1])
  }

  /** 删除数据表 */
  async deleteDataTable(id: string) {
    return await apiDeleteDataTable(id)
  }

  /** 获取同步任务列表 */
  async fetchSyncTasks(params?: SyncTaskListParams) {
    const result = await apiGetSyncTasks(params as ApiSyncTaskListParams | undefined)
    return {
      data: mapToDcSyncTasks(result.data ?? []),
      total: result.total
    }
  }

  /** 创建同步任务 */
  async createSyncTask(payload: SyncTaskCreatePayload) {
    return await apiCreateSyncTask(payload as ApiSyncTaskCreatePayload)
  }

  /** 更新同步任务 */
  async updateSyncTask(id: string, payload: Partial<SyncTaskCreatePayload>) {
    return await apiUpdateSyncTask(id, payload as Partial<ApiSyncTaskCreatePayload>)
  }

  /** 运行同步任务 */
  async runSyncTask(id: string) {
    return await apiRunSyncTask(id)
  }
}

let _instance: DataCenterRepository | null = null
export const useDataCenterRepository = () => {
  if (!_instance) _instance = new DataCenterRepository()
  return _instance
}
