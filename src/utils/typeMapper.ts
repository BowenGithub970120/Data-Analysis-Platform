/**
 * TypeMapper — API 响应类型 → Store 领域类型的显式转换
 *
 * 消除 `as unknown as XxxType` 类型逃逸，提供运行时安全检查和文档化的类型映射。
 *
 * @module utils/typeMapper
 */

// ─── DataCenter 类型映射 ────────────────────────────────────────────────────

import type {
  DataSource as ApiDataSource,
  DataTable as ApiDataTable,
  SyncTask as ApiSyncTask
} from '@/api/datacenter'
import type {
  DataSource as DcDataSource,
  DataTable as DcDataTable,
  SyncTask as DcSyncTask
} from '@/store/modules/datacenter'

/** API DataSource → Store DataSource */
export function mapToDcDataSource(apiData: ApiDataSource): DcDataSource {
  return {
    id: apiData.id ?? '',
    name: apiData.name ?? '',
    type: (apiData.type as DcDataSource['type']) ?? 'api',
    host: apiData.connection_config?.host,
    port: apiData.connection_config?.port,
    database: apiData.connection_config?.database,
    username: apiData.connection_config?.username,
    status:
      apiData.status === 'active'
        ? 'connected'
        : apiData.status === 'inactive'
          ? 'disconnected'
          : 'error',
    description: apiData.description,
    created_at: apiData.created_at ?? '',
    updated_at: apiData.updated_at ?? ''
  }
}

/** API DataSource[] → Store DataSource[] */
export function mapToDcDataSources(apiData: ApiDataSource[]): DcDataSource[] {
  if (!Array.isArray(apiData)) return []
  return apiData.map(mapToDcDataSource)
}

/** API DataTable → Store DataTable */
export function mapToDcDataTable(apiData: ApiDataTable): DcDataTable {
  return {
    id: apiData.id ?? '',
    name: apiData.name ?? '',
    source_id: apiData.data_source_id ?? '',
    schema: undefined,
    columns: Array.isArray(apiData.columns)
      ? apiData.columns.map((c) => ({
          name: c.name ?? '',
          type: c.type ?? '',
          nullable: c.nullable ?? false,
          primary_key: c.is_primary_key ?? false
        }))
      : [],
    row_count: apiData.row_count ?? 0,
    size: undefined,
    description: apiData.description,
    created_at: apiData.created_at ?? '',
    updated_at: apiData.updated_at ?? ''
  }
}

/** API DataTable[] → Store DataTable[] */
export function mapToDcDataTables(apiData: ApiDataTable[]): DcDataTable[] {
  if (!Array.isArray(apiData)) return []
  return apiData.map(mapToDcDataTable)
}

/** API SyncTask → Store SyncTask */
export function mapToDcSyncTask(apiData: ApiSyncTask): DcSyncTask {
  return {
    id: apiData.id ?? '',
    name: '',
    source_id: apiData.data_source_id ?? '',
    table_id: apiData.target_table_id ?? '',
    target_table: apiData.target_table_name,
    schedule_type: 'manual',
    schedule_config: apiData.schedule ? { cron_expression: apiData.schedule } : undefined,
    status: (apiData.status as DcSyncTask['status']) ?? 'idle',
    last_run_time: apiData.last_run_at,
    last_run_status:
      apiData.last_result?.status === 'success'
        ? 'success'
        : apiData.last_result?.status === 'failed'
          ? 'failed'
          : undefined,
    last_run_message: apiData.last_result?.error_message,
    created_at: apiData.created_at ?? '',
    updated_at: apiData.updated_at ?? ''
  }
}

/** API SyncTask[] → Store SyncTask[] */
export function mapToDcSyncTasks(apiData: ApiSyncTask[]): DcSyncTask[] {
  if (!Array.isArray(apiData)) return []
  return apiData.map(mapToDcSyncTask)
}

// ─── Market Sktime Template 类型映射 ───────────────────────────────────────

import type { SktimeWorkbenchTemplatePayload } from '@/api/market/market-sktime'

/** SktimeWorkbenchTemplatePayload → Record<string, unknown>（saveTemplate API 参数） */
export function mapWorkbenchPayloadToRecord(
  payload: SktimeWorkbenchTemplatePayload
): Record<string, unknown> {
  return { ...payload } as Record<string, unknown>
}

/** Record<string, unknown> → Partial<SktimeWorkbenchTemplatePayload>（applyTemplate 还原） */
export function mapRecordToWorkbenchPayload(
  raw: Record<string, unknown>
): Partial<SktimeWorkbenchTemplatePayload> {
  return { ...raw } as Partial<SktimeWorkbenchTemplatePayload>
}
