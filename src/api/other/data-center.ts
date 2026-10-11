/**
 * 数据中心 API
 * 包含字典管理、SQL控制台、资源管理、附件、基础数据等
 */
import { useSupabase } from '@/composables'
import { SUPABASE_CONFIG } from '@/config/supabase.config'
import { createRawApi } from '@/utils/http/api-base'
import { getAccessToken } from '@/services/auth/auth-service'
import { API_PREFIX } from '@/config/app.config'

const { supabase, responseHandle } = useSupabase()

type DictListItem = Api.DataCenter.DictListItem
type SqlExecuteRequest = Api.DataCenter.SqlConsole.SqlExecuteRequest
type SqlExecuteResponse = Api.DataCenter.SqlConsole.SqlExecuteResponse
type DatabaseMetadata = Api.DataCenter.SqlConsole.DatabaseMetadata

// ─── 标准化 API 客户端 ────────────────────────────────────────────────────────

const _dict = createRawApi(API_PREFIX.DICT)
const _baseData = createRawApi(API_PREFIX.BASE_DATA)

// ─── 字典类型 ────────────────────────────────────────────────────────────────

export interface DictTypeItem {
  id?: string
  name: string
  code: string
  status?: string
  remark?: string
  createTime?: string
  updateTime?: string
}

export async function fetchGetDictTypeList(params?: Partial<DictTypeItem>) {
  const query: Record<string, string> = {}
  if (params?.name) query.name = params.name
  if (params?.code) query.code = params.code
  if (params?.status) query.status = params.status
  return _dict.get('/types', query)
}

export async function addDictType(data: Omit<DictTypeItem, 'id'>) {
  return _dict.post('/types', data)
}

export async function editDictType(id: string, data: Partial<DictTypeItem>) {
  return _dict.put(`/types/${id}`, data)
}

export async function deleteDictType(id: string) {
  return _dict.del(`/types/${id}`)
}

// ─── 字典项 ──────────────────────────────────────────────────────────────────

export async function fetchGetDictList(params?: Partial<DictListItem>) {
  const query: Record<string, string> = {}
  if (params?.typeId) query.type_id = params.typeId
  if (params?.status) query.status = params.status
  return _dict.get('/items', query)
}

export async function fetchGetDictListByTypeId(typeId: string) {
  return _dict.get('/items', { type_id: typeId })
}

export async function addDict(data: Omit<DictListItem, 'id'>) {
  return _dict.post('/items', data)
}

export async function editDict(id: string, data: Partial<DictListItem>) {
  return _dict.put(`/items/${id}`, data)
}

export async function deleteDict(id: string) {
  return _dict.del(`/items/${id}`)
}

export async function deleteDictBatch(ids: string[]) {
  return _dict.req('/items/batch', { method: 'DELETE', body: { ids } })
}

// ─── SQL 控制台 ──────────────────────────────────────────────────────────────

export async function executeSql(
  req: SqlExecuteRequest
): Promise<{ data: SqlExecuteResponse | null; error: unknown }> {
  try {
    const token = await getAccessToken()
    const headers: Record<string, string> = token
      ? { Authorization: `Bearer ${token}` }
      : { Authorization: `Bearer ${import.meta.env.VITE_SUPABASE_KEY as string}` }

    const res = await supabase.functions.invoke('execute-sql', {
      body: req,
      headers
    })
    return { data: res.data as SqlExecuteResponse, error: res.error }
  } catch (e) {
    return { data: null, error: e }
  }
}

export async function fetchDatabaseMetadata(): Promise<DatabaseMetadata | null> {
  const fallbackMetadata: DatabaseMetadata = {
    schemas: ['public'],
    tables: [],
    columns: [],
    functions: []
  }

  const supabaseUrl = String(SUPABASE_CONFIG.url || '').trim()
  const supabaseKey = String(SUPABASE_CONFIG.anonKey || '').trim()
  const hasValidSupabaseConfig =
    Boolean(supabaseUrl) &&
    Boolean(supabaseKey) &&
    /^https?:\/\//.test(supabaseUrl) &&
    !supabaseUrl.includes('your-project') &&
    !supabaseKey.includes('your-anon-key')

  if (!hasValidSupabaseConfig) {
    return fallbackMetadata
  }

  return fallbackMetadata
}

// ─── 基础数据 ────────────────────────────────────────────────────────────────

const BASE_DATA_KEY_ALIASES: Record<string, string> = {
  payment_banks: 'payment-banks'
}

function normalizeBaseDataKey(dataKey: string) {
  return BASE_DATA_KEY_ALIASES[dataKey] || dataKey
}

export interface BaseDataItem {
  id?: string
  key?: string | number
  value?: unknown
  dataKey: string
  dataValue: string
  category?: string
  remark?: string
  createTime?: string
  updateTime?: string
}

export async function fetchBaseData(params?: {
  dataKey?: string
  category?: string
  current?: number
  size?: number
  search?: string
}) {
  const dataKey = params?.dataKey
  if (!dataKey) throw new Error('fetchBaseData: dataKey is required')
  const normalizedDataKey = normalizeBaseDataKey(dataKey)
  const query: Record<string, string> = {}
  if (params?.current) query.current = String(params.current)
  if (params?.size) query.size = String(params.size)
  if (params?.search) query.search = params.search
  return _baseData.get(`/${encodeURIComponent(normalizedDataKey)}`, query)
}

export async function saveBaseData(
  data: Partial<BaseDataItem> & { key?: string | number; value?: unknown }
) {
  return _baseData.post('/save-item', data)
}

// ─── 附件管理 ────────────────────────────────────────────────────────────────

export interface AttachmentItem {
  id?: string
  originName?: string
  objectName?: string
  url?: string
  suffix?: string
  sizeByte?: number
  mimeType?: string
  createTime?: string
}

export async function fetchAttachmentList(params?: {
  originName?: string
  suffix?: string
  from?: number
  to?: number
}) {
  return responseHandle<AttachmentItem[]>(() => {
    let q = supabase.from('attachments').select('*', { count: 'exact' })
    if (params?.originName) q = q.ilike('origin_name', `%${params.originName}%`)
    if (params?.suffix) q = q.eq('suffix', params.suffix)
    if (params?.from !== undefined && params?.to !== undefined) {
      q = q.range(params.from, params.to)
    }
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return q.order('created_at', { ascending: false }) as any
  })
}

export { uploadAttachment } from '@/api/system'

export async function deleteAttachment(id: string) {
  return responseHandle(
    () =>
      supabase.from('attachments').delete().eq('id', id) as unknown as Promise<{
        data: null
        error: { message: string } | null
        count: number | null
      }>
  )
}

// ─── 资源管理 ─────────────────────────────────────────────────────────────────

export interface ResourceItem {
  id?: string
  name: string
  type?: string
  url?: string
  size?: number
  mimeType?: string
  description?: string
  createTime?: string
}

export async function fetchGetResourceList(params?: {
  name?: string
  type?: string
  from?: number
  to?: number
}) {
  return responseHandle<ResourceItem[]>(() => {
    let q = supabase.from('attachments').select('*', { count: 'exact' })
    if (params?.name) q = q.ilike('origin_name', `%${params.name}%`)
    if (params?.type) q = q.eq('mime_type', params.type)
    if (params?.from !== undefined && params?.to !== undefined) q = q.range(params.from, params.to)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return q.order('created_at', { ascending: false }) as any
  })
}

export async function deleteResource(id: string) {
  return responseHandle(
    () =>
      supabase.from('attachments').delete().eq('id', id) as unknown as Promise<{
        data: null
        error: { message: string } | null
        count: number | null
      }>
  )
}
