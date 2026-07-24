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

// ── Fire-and-forget: FetchAll 启动响应（不再阻塞等待全部完成）──

/** POST /fetch-all 启动后立即返回的响应体。 */
export interface FetchAllStartResponse {
  status: string
  jobId: string
  totalSources: number
  message: string
}

/** GET /fetch-all/status/{jobId} 的轮询响应体。 */
export interface JobStatusResponse {
  jobId: string
  status: string // "running" | "completed"
  total: number
  succeeded: number
  failed: number
  completed: number
  startedAt: string
  completedAt: string
  sources: SourceProgressItem[]
}

/** 单个数据源的采集进度条目。 */
export interface SourceProgressItem {
  sourceName: string
  status: string // "running" | "completed" | "failed"
  message: string
  timestamp: string
}

// ── 保留旧类型（兼容下游仍引用的代码）──

/** @deprecated 使用 FetchAllStartResponse + JobStatusResponse 替代。 */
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

// ── WebSocket 消息类型 ──

/** 单个数据源的进度消息（现有类型）。 */
export interface CGDDDWSMessage {
  type: 'progress' | 'completed' | 'error' | 'connected' | 'heartbeat' | 'pong'
  sourceName: string
  status: string
  message: string
  timestamp: string
}

/** 全部采集完成的通知消息（WebSocket 推送）。 */
export interface AllCompletedMessage {
  type: 'all_completed'
  jobId: string
  succeeded: number
  failed: number
  total: number
  timestamp: string
}

/** WebSocket 消息联合类型。 */
export type CGWSMessage = CGDDDWSMessage | AllCompletedMessage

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

/**
 * DDD: 批量采集所有（或指定）数据源（Fire-and-forget 模式）。
 *
 * 后端立即返回 { status, jobId, totalSources, message }，
 * 不再阻塞等待全部完成。前端应通过 WebSocket 或轮询
 * getFetchAllStatus(jobId) 跟踪进度。
 */
export async function startCGDDDFetchAll(
  sourceNames?: string[]
): Promise<FetchAllStartResponse> {
  return fetchCGDDDJSON<FetchAllStartResponse>('/fetch-all', {
    method: 'POST',
    body: JSON.stringify({ sourceNames: sourceNames ?? [] })
  })
}

/**
 * DDD: 查询全量采集任务的状态（轮询用）。
 *
 * GET /fetch-all/status/{jobId}
 */
export async function getFetchAllStatus(jobId: string): Promise<JobStatusResponse> {
  return fetchCGDDDJSON<JobStatusResponse>(`/fetch-all/status/${encodeURIComponent(jobId)}`)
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

/** DDD: Feature Flag 判断（读取 Vite 环境变量） */
export function isCGDDDMode(): boolean {
  return import.meta.env.VITE_CATTLE_GLOBAL_USE_DDD_MODE === 'true'
}

// ── WebSocket 工厂函数 ──

/**
 * 创建 Cattle Global 采集进度 WebSocket 连接。
 *
 * 连接后端 `/api/v1/cattle-global/ws/progress` 端点，
 * 自动解析消息并分发到 onProgress（单源进度）和 onAllCompleted（全部完成）。
 *
 * @param onProgress - 收到单源进度消息时的回调
 * @param onAllCompleted - 收到全部完成消息时的回调
 * @param onError - WebSocket 连接错误时的回调（可选）
 * @param onClose - WebSocket 连接关闭时的回调（可选）
 * @returns 已建立的 WebSocket 实例
 */
export function createCGProgressWS(
  onProgress: (msg: CGDDDWSMessage) => void,
  onAllCompleted: (msg: AllCompletedMessage) => void,
  onError?: (error: Event) => void,
  onClose?: (event: CloseEvent) => void
): WebSocket {
  // 构建 WS URL（自动适配 http/https → ws/wss）
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.host
  const url = `${protocol}//${host}${CG_DDD_BASE}/ws/progress`

  const ws = new WebSocket(url)

  ws.onmessage = (event: MessageEvent) => {
    try {
      const msg = JSON.parse(event.data) as CGWSMessage
      if (msg.type === 'all_completed') {
        onAllCompleted(msg as AllCompletedMessage)
      } else {
        onProgress(msg as CGDDDWSMessage)
      }
    } catch (e) {
      console.error('[CG WS] 消息解析失败:', e)
    }
  }

  ws.onerror = (event: Event) => {
    console.error('[CG WS] 连接错误:', event)
    onError?.(event)
  }

  ws.onclose = (event: CloseEvent) => {
    console.log('[CG WS] 连接关闭:', event.code, event.reason)
    onClose?.(event)
  }

  return ws
}
