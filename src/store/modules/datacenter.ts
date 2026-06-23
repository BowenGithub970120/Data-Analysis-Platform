/**
 * datacenter store
 * 管理数据中心的数据源、数据表、同步任务
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import { useDataCenterRepository } from '@/repositories/datacenter'
import type {
  DataSourceListParams,
  DataSourceCreatePayload,
  DataTableListParams,
  SyncTaskListParams,
  SyncTaskCreatePayload
} from '@/repositories/datacenter'

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export interface DataSource {
  id: string
  name: string
  type: 'mysql' | 'postgresql' | 'mongodb' | 'redis' | 'api' | 'file'
  host?: string
  port?: number
  database?: string
  username?: string
  status: 'connected' | 'disconnected' | 'error'
  description?: string
  created_at: string
  updated_at: string

  [key: string]: unknown
}

export interface DataTable {
  id: string
  name: string
  source_id: string
  schema?: string
  columns: Array<{
    name: string
    type: string
    nullable: boolean
    primary_key: boolean
  }>
  row_count: number
  size?: number
  description?: string
  created_at: string
  updated_at: string

  [key: string]: unknown
}

export interface SyncTask {
  id: string
  name: string
  source_id: string
  table_id: string
  target_table?: string
  schedule_type: 'manual' | 'interval' | 'cron'
  schedule_config?: {
    interval_seconds?: number
    cron_expression?: string
  }
  status: 'idle' | 'running' | 'paused' | 'error'
  last_run_time?: string
  last_run_status?: 'success' | 'failed'
  last_run_message?: string
  created_at: string
  updated_at: string

  [key: string]: unknown
}

export interface Pagination {
  page: number
  page_size: number
  total: number
  total_pages: number
}

export interface DataCenterFilters {
  keyword?: string
  type?: string
  status?: string

  [key: string]: unknown
}

// ─── Store 定义 ─────────────────────────────────────────────────────────────

export const useDataCenterStore = defineStore('datacenter', () => {
  const repo = useDataCenterRepository()

  // ─── 数据源列表 ───────────────────────────────────────────────────────────
  const dataSources = ref<DataSource[]>([])

  // ─── 数据表列表 ───────────────────────────────────────────────────────────
  const dataTables = ref<DataTable[]>([])

  // ─── 同步任务列表 ─────────────────────────────────────────────────────────
  const syncTasks = ref<SyncTask[]>([])

  // ─── 加载状态 ─────────────────────────────────────────────────────────────
  const loading = ref(false)

  // ─── 分页信息 ─────────────────────────────────────────────────────────────
  const pagination = reactive<Pagination>({
    page: 1,
    page_size: 20,
    total: 0,
    total_pages: 0
  })

  // ─── 筛选条件 ─────────────────────────────────────────────────────────────
  const filters = reactive<DataCenterFilters>({
    keyword: '',
    type: '',
    status: ''
  })

  // ─── Actions ───────────────────────────────────────────────────────────────

  /** 获取数据源列表 */
  async function fetchDataSources(params?: DataSourceListParams) {
    loading.value = true
    try {
      const data = await repo.fetchDataSources(params)
      dataSources.value = data.data ?? []
      if (data.total !== undefined) {
        pagination.total = data.total
        pagination.total_pages = Math.ceil(data.total / pagination.page_size)
      }
    } catch (error) {
      console.error('Failed to fetch data sources:', error)
      dataSources.value = []
    } finally {
      loading.value = false
    }
  }

  /** 获取单个数据源详情 */
  async function fetchDataSourceById(id: string) {
    loading.value = true
    try {
      const data = await repo.fetchDataSourceById(id)
      return data
    } catch (error) {
      console.error('Failed to fetch data source by id:', error)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 创建数据源 */
  async function createDataSource(payload: Partial<DataSource>) {
    loading.value = true
    try {
      const data = await repo.createDataSource(payload as DataSourceCreatePayload)
      await fetchDataSources()
      return { code: 0, data, msg: '创建成功' }
    } catch (error) {
      console.error('Failed to create data source:', error)
      return { code: -1, data: null, msg: '创建失败' }
    } finally {
      loading.value = false
    }
  }

  /** 更新数据源 */
  async function updateDataSource(id: string, payload: Partial<DataSource>) {
    loading.value = true
    try {
      const data = await repo.updateDataSource(id, payload as Partial<DataSourceCreatePayload>)
      await fetchDataSources()
      return { code: 0, data, msg: '更新成功' }
    } catch (error) {
      console.error('Failed to update data source:', error)
      return { code: -1, data: null, msg: '更新失败' }
    } finally {
      loading.value = false
    }
  }

  /** 删除数据源 */
  async function deleteDataSource(id: string) {
    loading.value = true
    try {
      const data = await repo.deleteDataSource(id)
      await fetchDataSources()
      return { code: 0, data, msg: '删除成功' }
    } catch (error) {
      console.error('Failed to delete data source:', error)
      return { code: -1, data: null, msg: '删除失败' }
    } finally {
      loading.value = false
    }
  }

  /** 获取数据表列表 */
  async function fetchDataTables(params?: DataTableListParams) {
    loading.value = true
    try {
      const data = await repo.fetchDataTables(params)
      dataTables.value = data.data ?? []
      if (data.total !== undefined) {
        pagination.total = data.total
        pagination.total_pages = Math.ceil(data.total / pagination.page_size)
      }
    } catch (error) {
      console.error('Failed to fetch data tables:', error)
      dataTables.value = []
    } finally {
      loading.value = false
    }
  }

  /** 获取单个数据表详情 */
  async function fetchDataTableById(id: string) {
    loading.value = true
    try {
      const data = await repo.fetchDataTableById(id)
      return data
    } catch (error) {
      console.error('Failed to fetch data table by id:', error)
      return null
    } finally {
      loading.value = false
    }
  }

  /** 创建数据表 */
  async function createDataTable(payload: Partial<DataTable>) {
    loading.value = true
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- repo layer expects different shape than Store's DataTable
      const data = await repo.createDataTable(payload as any)
      await fetchDataTables()
      return { code: 0, data, msg: '创建成功' }
    } catch (error) {
      console.error('Failed to create data table:', error)
      return { code: -1, data: null, msg: '创建失败' }
    } finally {
      loading.value = false
    }
  }

  /** 更新数据表 */
  async function updateDataTable(id: string, payload: Partial<DataTable>) {
    loading.value = true
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- repo layer expects Record<string, unknown> shape
      const data = await repo.updateDataTable(id, payload as any)
      await fetchDataTables()
      return { code: 0, data, msg: '更新成功' }
    } catch (error) {
      console.error('Failed to update data table:', error)
      return { code: -1, data: null, msg: '更新失败' }
    } finally {
      loading.value = false
    }
  }

  /** 删除数据表 */
  async function deleteDataTable(id: string) {
    loading.value = true
    try {
      const data = await repo.deleteDataTable(id)
      await fetchDataTables()
      return { code: 0, data, msg: '删除成功' }
    } catch (error) {
      console.error('Failed to delete data table:', error)
      return { code: -1, data: null, msg: '删除失败' }
    } finally {
      loading.value = false
    }
  }

  /** 获取同步任务列表 */
  async function fetchSyncTasks(params?: SyncTaskListParams) {
    loading.value = true
    try {
      const data = await repo.fetchSyncTasks(params)
      syncTasks.value = data.data ?? []
      if (data.total !== undefined) {
        pagination.total = data.total
        pagination.total_pages = Math.ceil(data.total / pagination.page_size)
      }
    } catch (error) {
      console.error('Failed to fetch sync tasks:', error)
      syncTasks.value = []
    } finally {
      loading.value = false
    }
  }

  /** 创建同步任务 */
  async function createSyncTask(payload: Partial<SyncTask>) {
    loading.value = true
    try {
      const data = await repo.createSyncTask(payload as SyncTaskCreatePayload)
      await fetchSyncTasks()
      return { code: 0, data, msg: '创建成功' }
    } catch (error) {
      console.error('Failed to create sync task:', error)
      return { code: -1, data: null, msg: '创建失败' }
    } finally {
      loading.value = false
    }
  }

  /** 更新同步任务 */
  async function updateSyncTask(id: string, payload: Partial<SyncTask>) {
    loading.value = true
    try {
      const data = await repo.updateSyncTask(id, payload as Partial<SyncTaskCreatePayload>)
      await fetchSyncTasks()
      return { code: 0, data, msg: '更新成功' }
    } catch (error) {
      console.error('Failed to update sync task:', error)
      return { code: -1, data: null, msg: '更新失败' }
    } finally {
      loading.value = false
    }
  }

  /** 运行同步任务 */
  async function runSyncTask(id: string) {
    loading.value = true
    try {
      const data = await repo.runSyncTask(id)
      await fetchSyncTasks()
      return { code: 0, data, msg: '任务已触发' }
    } catch (error) {
      console.error('Failed to run sync task:', error)
      return { code: -1, data: null, msg: '触发失败' }
    } finally {
      loading.value = false
    }
  }

  /** 重置筛选条件 */
  function resetFilters() {
    Object.assign(filters, {
      keyword: '',
      type: '',
      status: ''
    })
  }

  /** 重置 store 状态 */
  function reset() {
    dataSources.value = []
    dataTables.value = []
    syncTasks.value = []
    loading.value = false
    Object.assign(pagination, {
      page: 1,
      page_size: 20,
      total: 0,
      total_pages: 0
    })
    resetFilters()
  }

  // ─── 返回所有 state 和 actions ────────────────────────────────────────────
  return {
    // state
    dataSources,
    dataTables,
    syncTasks,
    loading,
    pagination,
    filters,
    // actions
    fetchDataSources,
    fetchDataSourceById,
    createDataSource,
    updateDataSource,
    deleteDataSource,
    fetchDataTables,
    fetchDataTableById,
    createDataTable,
    updateDataTable,
    deleteDataTable,
    fetchSyncTasks,
    createSyncTask,
    updateSyncTask,
    runSyncTask,
    resetFilters,
    reset
  }
})
