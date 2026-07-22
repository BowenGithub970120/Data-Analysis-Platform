import { authFetch } from '@/utils/http/auth-fetch'

export const CG_DDD_BASE = '/api/v1/cattle-global'

// ── DDD TypeScript 类型（与 Pydantic DTO 对应）──

export interface CGDDDTableStatus {
  table: string
  rows: number
  lastFetched: string | null
}

export interface CGDDDSourceStatus {
  source: string
  country: string
  sourceType: string
  enabled: boolean
  lastFetched: string | null
  tableCount: number
  totalRows: number
  status: string
  tables: CGDDDTableStatus[]
  error?: string | null
}

export interface CGDDDAllStatus {
  success: boolean
  data: CGDDDSourceStatus[]
  total: number
  error?: string | null
}

/** 采集日志条目（DDD CrawlLogItem 对应）。 */
export interface CGDDDCrawlLogItem {
  id: number
  sourceName: string
  tableName: string
  status: string
  rowsInserted: number
  startedAt: string | null
  completedAt: string | null
  errorMessage: string | null
}

/** 采集日志列表响应。 */
export interface CrawlLogsResult {
  sourceName: string
  logs: CGDDDCrawlLogItem[]
  total: number
}

/** 采集日志清空响应。 */
export interface CrawlLogsClearResult {
  sourceName: string
  deleted: number
  success: boolean
}

/** 把单条采集日志格式化为 UI 文本行（供老 getCattleGlobalLogs 返回 string[]）。 */
export function formatCrawlLogLine(item: CGDDDCrawlLogItem): string {
  const ts = item.startedAt ?? item.completedAt ?? ''
  const head = `[${item.status.toUpperCase()}] ${ts}`
  if (item.status === 'failed' && item.errorMessage) {
    return `${head} ${item.tableName} (${item.rowsInserted} rows) — ${item.errorMessage}`
  }
  return `${head} ${item.tableName} (${item.rowsInserted} rows)`
}

export interface CGDDDFetchTask {
  sourceName: string
  status: string
  rowsFetched: number
  error: string | null
}

export interface CGDDDFetchResult {
  success: boolean
  taskId: string
  sourceName: string
  status: string
  rowsFetched: number
  error: string | null
}

export interface CGDDDFetchAllResult {
  success: boolean
  total: number
  succeeded: number
  failed: number
  tasks: CGDDDFetchTask[]
  error?: string | null
}

export interface CGDDDQueryRow {
  [key: string]: unknown
}

export interface CGDDDQueryResult {
  rows: CGDDDQueryRow[]
  total: number
  page: number
  pageSize: number
  error?: string | null
}

export interface CGDDDTableColumn {
  name: string
  type: string
}

export interface CGDDDTableSchema {
  columns: CGDDDTableColumn[]
  rowCount: number
  error?: string | null
}

export interface CGDDDTableListItem {
  source: string
  table: string
  fullName: string
  rowCount: number
}

export interface CGDDDListTablesResult {
  tables: CGDDDTableListItem[]
  total: number
  error?: string | null
}

export interface CGDDDStats {
  totalSources: number
  totalTables: number
  totalRows: number
  lastUpdated: string | null
  error?: string | null
}

export interface CGDDDWSMessage {
  type: 'progress' | 'completed' | 'error' | 'connected' | 'heartbeat' | 'pong'
  sourceName: string
  status: string
  message: string
  timestamp: string
}

// ── DDD API 辅助函数 ──

export async function fetchCGDDDJSON<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await authFetch(`${CG_DDD_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  })
  if (!res.ok) {
    let data: Record<string, unknown> = {}
    let detail = ''
    try {
      data = await res.json()
      detail = (data?.detail as string) || JSON.stringify(data)
    } catch (error) {
      console.error('[cg-ddd-api] request failed:', error)
      detail = await res.text().catch(() => '')
    }
    const err = new Error(`[cg-ddd-api] ${res.status} ${path}: ${detail}`) as Error & {
      response: { data: Record<string, unknown> }
      status: number
    }
    err.response = { data }
    err.status = res.status
    throw err
  }
  return res.json()
}

// ── DDD API 函数 ──

/** DDD: 获取所有数据源状态 */
export async function fetchCGDDDSources(): Promise<CGDDDAllStatus> {
  return fetchCGDDDJSON<CGDDDAllStatus>('/sources')
}

/** DDD: 获取单个数据源状态 */
export async function fetchCGDDDSourceStatus(sourceName: string): Promise<CGDDDSourceStatus> {
  return fetchCGDDDJSON<CGDDDSourceStatus>(`/sources/${encodeURIComponent(sourceName)}`)
}

/** DDD: 采集单个数据源 */
export async function startCGDDDFetch(sourceName: string): Promise<CGDDDFetchResult> {
  return fetchCGDDDJSON<CGDDDFetchResult>(`/fetch/${encodeURIComponent(sourceName)}`, {
    method: 'POST',
    body: JSON.stringify({})
  })
}

/** DDD: 批量采集所有（或指定）数据源 */
export async function startCGDDDFetchAll(sourceNames?: string[]): Promise<CGDDDFetchAllResult> {
  return fetchCGDDDJSON<CGDDDFetchAllResult>('/fetch-all', {
    method: 'POST',
    body: JSON.stringify({ sourceNames: sourceNames ?? [] })
  })
}

/** DDD: 停止采集 */
export async function stopCGDDDFetch(
  sourceName: string
): Promise<{ success: boolean; message: string }> {
  return fetchCGDDDJSON<{ success: boolean; message: string }>(
    `/stop/${encodeURIComponent(sourceName)}`,
    { method: 'POST', body: JSON.stringify({}) }
  )
}

/** DDD: 分页查询数据 */
export async function queryCGDDDData(
  sourceName: string,
  tableName: string,
  params?: {
    page?: number
    pageSize?: number
  }
): Promise<CGDDDQueryResult> {
  const page = params?.page ?? 1
  const pageSize = params?.pageSize ?? 50
  return fetchCGDDDJSON<CGDDDQueryResult>(
    `/data/${encodeURIComponent(sourceName)}/${encodeURIComponent(tableName)}?page=${page}&page_size=${pageSize}`
  )
}

/** DDD: 获取表结构 */
export async function getCGDDDTableSchema(
  sourceName: string,
  tableName: string
): Promise<CGDDDTableSchema> {
  return fetchCGDDDJSON<CGDDDTableSchema>(
    `/schema/${encodeURIComponent(sourceName)}/${encodeURIComponent(tableName)}`
  )
}

/** DDD: 列出所有表 */
export async function listCGDDDTables(sourceName?: string): Promise<CGDDDListTablesResult> {
  const query = sourceName ? `?source_name=${encodeURIComponent(sourceName)}` : ''
  return fetchCGDDDJSON<CGDDDListTablesResult>(`/tables${query}`)
}

/** DDD: 获取数据统计概览 */
export async function getCGDDDStats(sourceName?: string): Promise<CGDDDStats> {
  const query = sourceName ? `?source_name=${encodeURIComponent(sourceName)}` : ''
  return fetchCGDDDJSON<CGDDDStats>(`/stats${query}`)
}

/** DDD: 创建 WebSocket 连接（实时采集进度） */
export function createCGDDDProgressWebSocket(
  token: string,
  onMessage: (data: CGDDDWSMessage) => void,
  onClose?: (event: CloseEvent) => void,
  onError?: (event: Event) => void
): WebSocket {
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
  const wsUrl = `${protocol}://${location.host}${CG_DDD_BASE}/ws/progress`
  const ws = token ? new WebSocket(wsUrl, [`bearer.${token}`]) : new WebSocket(wsUrl)
  ws.onmessage = (e) => {
    try {
      onMessage(JSON.parse(e.data))
    } catch (error) {
      console.error('[cg-ddd-ws] error:', error)
    }
  }
  ws.onerror = (e) => onError?.(e)
  ws.onclose = (e) => onClose?.(e)
  return ws
}

/** DDD: Feature Flag 判断（读取 Vite 环境变量） */
export function isCGDDDMode(): boolean {
  return import.meta.env.VITE_CATTLE_GLOBAL_USE_DDD_MODE === 'true'
}
