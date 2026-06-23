/**
 * 数据中心 API
 * 包含字典管理、SQL控制台、资源管理、附件、基础数据等
 */
import { useSupabase } from '@/hooks'
import { SUPABASE_CONFIG } from '@/config/supabase.config'
import { authFetch } from '@/utils/http/auth-fetch'
import { getAccessToken } from '@/services/auth/authService'
import { API_PREFIX } from '@/config/app.config'

const { supabase, responseHandle } = useSupabase()

type DictListItem = Api.DataCenter.DictListItem
type SqlExecuteRequest = Api.DataCenter.SqlConsole.SqlExecuteRequest
type SqlExecuteResponse = Api.DataCenter.SqlConsole.SqlExecuteResponse
type DatabaseMetadata = Api.DataCenter.SqlConsole.DatabaseMetadata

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
  const query = new URLSearchParams()
  if (params?.name) query.set('name', params.name)
  if (params?.code) query.set('code', params.code)
  if (params?.status) query.set('status', params.status)
  const res = await authFetch(`${API_PREFIX.DICT}/types?${query.toString()}`)
  if (!res.ok) throw new Error(`fetchGetDictTypeList HTTP ${res.status}`)
  return res.json()
}

export async function addDictType(data: Omit<DictTypeItem, 'id'>) {
  const res = await authFetch(`${API_PREFIX.DICT}/types`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  if (!res.ok) throw new Error(`addDictType HTTP ${res.status}`)
  return res.json()
}

export async function editDictType(id: string, data: Partial<DictTypeItem>) {
  const res = await authFetch(`${API_PREFIX.DICT}/types/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  if (!res.ok) throw new Error(`editDictType HTTP ${res.status}`)
  return res.json()
}

export async function deleteDictType(id: string) {
  const res = await authFetch(`${API_PREFIX.DICT}/types/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`deleteDictType HTTP ${res.status}`)
  return res.json()
}

// ─── 字典项 ──────────────────────────────────────────────────────────────────

export async function fetchGetDictList(params?: Partial<DictListItem>) {
  const query = new URLSearchParams()
  if (params?.typeId) query.set('type_id', params.typeId)
  if (params?.status) query.set('status', params.status)
  const res = await authFetch(`${API_PREFIX.DICT}/items?${query.toString()}`)
  if (!res.ok) throw new Error(`fetchGetDictList HTTP ${res.status}`)
  return res.json()
}

export async function fetchGetDictListByTypeId(typeId: string) {
  const res = await authFetch(`${API_PREFIX.DICT}/items?type_id=${encodeURIComponent(typeId)}`)
  if (!res.ok) throw new Error(`fetchGetDictListByTypeId HTTP ${res.status}`)
  return res.json()
}

export async function addDict(data: Omit<DictListItem, 'id'>) {
  const res = await authFetch(`${API_PREFIX.DICT}/items`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  if (!res.ok) throw new Error(`addDict HTTP ${res.status}`)
  return res.json()
}

export async function editDict(id: string, data: Partial<DictListItem>) {
  const res = await authFetch(`${API_PREFIX.DICT}/items/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  if (!res.ok) throw new Error(`editDict HTTP ${res.status}`)
  return res.json()
}

export async function deleteDict(id: string) {
  const res = await authFetch(`${API_PREFIX.DICT}/items/${id}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`deleteDict HTTP ${res.status}`)
  return res.json()
}

export async function deleteDictBatch(ids: string[]) {
  const res = await authFetch(`${API_PREFIX.DICT}/items/batch`, {
    method: 'DELETE',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ids })
  })
  if (!res.ok) throw new Error(`deleteDictBatch HTTP ${res.status}`)
  return res.json()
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

const BASE_DATA = API_PREFIX.BASE_DATA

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
  const query = new URLSearchParams()
  if (params?.current) query.set('current', String(params.current))
  if (params?.size) query.set('size', String(params.size))
  if (params?.search) query.set('search', params.search)
  const qs = query.toString()
  const normalizedDataKey = normalizeBaseDataKey(dataKey)
  const res = await authFetch(
    `${BASE_DATA}/${encodeURIComponent(normalizedDataKey)}${qs ? '?' + qs : ''}`
  )
  if (!res.ok) throw new Error(`fetchBaseData HTTP ${res.status}`)
  return res.json()
}

export async function saveBaseData(
  data: Partial<BaseDataItem> & { key?: string | number; value?: unknown }
) {
  const res = await authFetch(`${BASE_DATA}/save-item`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  })
  if (!res.ok) throw new Error(`saveBaseData HTTP ${res.status}`)
  return res.json()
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
