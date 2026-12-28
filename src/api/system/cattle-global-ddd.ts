import { createRawApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'
import type {
  CGDDDTableStatus,
  CGDDDSourceStatus,
  CGDDDAllStatus,
  CGDDDCrawlLogItem,
  CrawlLogsResult,
  CrawlLogsClearResult,
  CGDDDFetchTask,
  CGDDDFetchResult,
  FetchAllStartResponse,
  JobStatusResponse,
  SourceProgressItem,
  CGDDDFetchAllResult,
  CGDDDQueryRow,
  CGDDDQueryResult,
  CGDDDTableColumn,
  CGDDDTableSchema,
  CGDDDTableListItem,
  CGDDDListTablesResult,
  CGDDDStats,
  CGDDDWSMessage,
  AllCompletedMessage,
  CGWSMessage
} from '@/types/cattle-global'

export type {
  CGDDDTableStatus,
  CGDDDSourceStatus,
  CGDDDAllStatus,
  CGDDDCrawlLogItem,
  CrawlLogsResult,
  CrawlLogsClearResult,
  CGDDDFetchTask,
  CGDDDFetchResult,
  FetchAllStartResponse,
  JobStatusResponse,
  SourceProgressItem,
  CGDDDFetchAllResult,
  CGDDDQueryRow,
  CGDDDQueryResult,
  CGDDDTableColumn,
  CGDDDTableSchema,
  CGDDDTableListItem,
  CGDDDListTablesResult,
  CGDDDStats,
  CGDDDWSMessage,
  AllCompletedMessage,
  CGWSMessage
}

export const CG_DDD_BASE = '/api/cattle-global'

// 统一封装：底层走 authFetch（自动鉴权、401 重试）
const rawApi = createRawApi(CG_DDD_BASE)

/** 把单条采集日志格式化为 UI 文本行（供老 getCattleGlobalLogs 返回 string[]）。 */
export function formatCrawlLogLine(item: CGDDDCrawlLogItem): string {
  const ts = item.startedAt ?? item.completedAt ?? ''
  const head = `[${item.status.toUpperCase()}] ${ts}`
  if (item.status === 'failed' && item.errorMessage) {
    return `${head} ${item.tableName} (${item.rowsInserted} rows) — ${item.errorMessage}`
  }
  return `${head} ${item.tableName} (${item.rowsInserted} rows)`
}

// ── DDD API 辅助函数 ──

/**
 * 统一请求封装（保留原有错误格式，兼容下游对 err.response / err.status 的依赖）。
 * 底层使用 createRawApi → authFetch，自动获得鉴权、401 刷新、session 缓存等能力。
 */
export async function fetchCGDDDJSON<T>(path: string, options?: RequestInit): Promise<T> {
  try {
    return await rawApi.req<T>(path, {
      method: options?.method,
      headers: options?.headers as Record<string, string> | undefined,
      body: options?.body ? JSON.parse(options.body as string) : undefined
    })
  } catch (err) {
    // 保留原有错误扩展格式，兼容下游代码对 err.response / err.status 的依赖
    const message = err instanceof Error ? err.message : String(err)
    const statusMatch = message.match(/HTTP (\d+)/)
    const status = statusMatch ? Number(statusMatch[1]) : 0
    const enhancedErr = new Error(
      `[cg-ddd-api] ${status || 'error'} ${path}: ${message}`
    ) as Error & {
      response: ApiResponse<Record<string, unknown>>
      status: number
    }
    enhancedErr.response = { code: status, message, data: {} }
    enhancedErr.status = status
    throw enhancedErr
  }
}

// ── DDD API 函数 ──

/**
 * 后端 DDD 源状态返回 snake_case，前端类型与所有消费方按 camelCase 读取。
 * 在此唯一 API 边界做字段映射，缺失字段保持 undefined（不伪造 0 或空串）。
 */
function normalizeSourceStatus(raw: Record<string, unknown>): CGDDDSourceStatus {
  const tables = Array.isArray(raw.tables) ? raw.tables : []
  return {
    ...(raw as unknown as CGDDDSourceStatus),
    source: String(raw.source ?? ''),
    country: String(raw.country ?? ''),
    sourceType: String(raw.source_type ?? raw.sourceType ?? ''),
    enabled: Boolean(raw.enabled),
    lastFetched: (raw.last_fetched ?? raw.lastFetched ?? null) as string | null,
    tableCount: (raw.table_count ?? raw.tableCount) as number,
    totalRows: (raw.total_rows ?? raw.totalRows) as number,
    status: String(raw.status ?? ''),
    tables: tables.map((t) => {
      const item = (t ?? {}) as Record<string, unknown>
      return {
        table: String(item.table ?? ''),
        rows: (item.rows ?? 0) as number,
        lastFetched: (item.last_fetched ?? item.lastFetched ?? null) as string | null
      }
    }),
    error: (raw.error ?? null) as string | null
  }
}

function normalizeAllStatus(raw: CGDDDAllStatus): CGDDDAllStatus {
  if (!raw || !Array.isArray(raw.data)) return raw
  return {
    ...raw,
    data: raw.data.map((s) => normalizeSourceStatus(s as unknown as Record<string, unknown>))
  }
}

/** DDD: 获取所有数据源状态 */
export async function fetchCGDDDSources(): Promise<CGDDDAllStatus> {
  return normalizeAllStatus(await fetchCGDDDJSON<CGDDDAllStatus>('/sources'))
}

// ── 多源对比看板：健康状态 & 统计概览 ──

/** GET /stats 响应（StatsResponse，未包 ApiResponse） */
export interface SourceStats {
  totalSources: number
  totalTables: number
  totalRows: number
  lastUpdated: string | null
  error?: string | null
}

/** GET /sources/health 单源健康条目 */
export interface SourceHealthItem {
  name: string
  /** healthy / degraded / failed / unknown */
  status: string
  latest_date?: string | null
  rows_total?: number
  last_collect_at?: string | null
  recent_success_rate?: number | null
  errors?: string[]
}

/** GET /sources/health data 载荷 */
export interface SourcesHealthData {
  sources: SourceHealthItem[]
  summary: {
    healthy: number
    degraded: number
    failed: number
    unknown: number
  }
}

/**
 * 获取各数据源健康状态。
 * 失败时返回 null（健康列降级为 "—"，不阻塞页面主数据）。
 */
export async function fetchSourcesHealth(): Promise<SourcesHealthData | null> {
  try {
    const res = await fetchCGDDDJSON<{ success: boolean; data: SourcesHealthData | null }>(
      '/sources/health'
    )
    return res.data ?? null
  } catch {
    return null
  }
}

/** 获取统计概览。失败时返回 null（顶部统计条降级为按 /sources 数据计算）。 */
export async function fetchSourcesStats(): Promise<SourceStats | null> {
  try {
    return await fetchCGDDDJSON<SourceStats>('/stats')
  } catch {
    return null
  }
}

/** DDD: 获取海运各数据源状态（独立 shipping 模块，合并进 DDD 状态面板）。 */
export async function fetchShippingSources(): Promise<CGDDDAllStatus> {
  return normalizeAllStatus(await fetchCGDDDJSON<CGDDDAllStatus>('/shipping/sources'))
}

/** DDD: 获取单个数据源状态 */
export async function fetchCGDDDSourceStatus(sourceName: string): Promise<CGDDDSourceStatus> {
  return normalizeSourceStatus(
    (await fetchCGDDDJSON<CGDDDSourceStatus>(
      `/sources/${encodeURIComponent(sourceName)}`
    )) as unknown as Record<string, unknown>
  )
}

/** DDD: 采集单个数据源。
 *
 * @param sourceName - 数据源名称
 * @param fullRefresh - 是否强制全量刷新，跳过智能调度窗口检查（默认 false）
 */
export async function startCGDDDFetch(
  sourceName: string,
  fullRefresh = false
): Promise<CGDDDFetchResult> {
  return fetchCGDDDJSON<CGDDDFetchResult>(`/fetch/${encodeURIComponent(sourceName)}`, {
    method: 'POST',
    body: JSON.stringify({ sourceName, fullRefresh })
  })
}

/**
 * DDD: 采集单个海运数据源（独立 shipping 模块路由）。
 *
 * 海运采集由 cattle_global 的 shipping 子模块承担，挂载于
 * `/api/cattle-global/shipping/crawl/{source}`，与 cattle-global 的
 * `/fetch/{source}` 是两条不同路由（cattle-global 的 COLLECTOR_REGISTRY
 * 不含海运源）。采集控制台此前误将 5 个海运卡片映射到 'shipping' 中间源，
 * 走 /fetch/shipping 必 500；现显式指向真实路由。
 *
 * @param sourceKey - 海运源 key（scfi / ccfi / cicfi / bdi / bdti）
 * @param fullRefresh - 是否强制全量刷新（默认 false）
 */
export async function startShippingCrawl(
  sourceKey: string,
  fullRefresh = false
): Promise<CGDDDFetchResult> {
  return fetchCGDDDJSON<CGDDDFetchResult>(`/shipping/crawl/${encodeURIComponent(sourceKey)}`, {
    method: 'POST',
    body: JSON.stringify({ sourceKey, fullRefresh })
  })
}

/**
 * DDD: 批量采集所有（或指定）数据源（Fire-and-forget 模式）。
 *
 * 后端立即返回 { status, jobId, totalSources, message }，
 * 不再阻塞等待全部完成。前端应通过 WebSocket 或轮询
 * getFetchAllStatus(jobId) 跟踪进度。
 *
 * 契约落地（审计 #12）：sourceNames 非空时只采集指定子集，空数组=全部。
 */
export async function startCGDDDFetchAll(
  sourceNames: string[] = []
): Promise<FetchAllStartResponse> {
  return fetchCGDDDJSON<FetchAllStartResponse>('/fetch-all', {
    method: 'POST',
    body: JSON.stringify({ sourceNames })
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

/** DDD: Feature Flag 判断（读取 Vite 环境变量）。

 * P2-4: 改为运行时优先 — 先从后端 /health 端点获取，
 * 若不可达则回退到编译时 import.meta.env 作为兜底默认值。
 *
 * 注意：此函数返回同步值（初始化后缓存），
 * 应用应在 startup 时调用 initCGDDDMode() 完成异步初始化。
 */
let _dddModeCache: boolean | null = null

export function isCGDDDMode(): boolean {
  if (_dddModeCache !== null) return _dddModeCache
  // 兜底：编译时常量
  return import.meta.env.VITE_CATTLE_GLOBAL_USE_DDD_MODE === 'true'
}

/**
 * P2-4: 从后端运行时获取 DDD 模式配置。
 *
 * 应在应用初始化时调用一次，结果缓存到 _dddModeCache。
 * 后端不可达时静默回退到编译时常量。
 * （保留原生 fetch 调用 /health，因该接口为公开健康检查，无需鉴权。）
 */
export async function initCGDDDMode(): Promise<boolean> {
  try {
    const res = await fetch('/health', { cache: 'no-cache' })
    if (res.ok) {
      const data = await res.json()
      if (data?.features?.cattle_global_ddd_mode !== undefined) {
        _dddModeCache = Boolean(data.features.cattle_global_ddd_mode)
        return _dddModeCache
      }
    }
  } catch {
    // 后端不可达，静默回退到编译时常量
  }
  // 回退
  _dddModeCache = import.meta.env.VITE_CATTLE_GLOBAL_USE_DDD_MODE === 'true'
  return _dddModeCache
}

// ── WebSocket 工厂函数 ──

/** WS 重连默认配置 */
export const WS_RECONNECT_DEFAULTS = {
  /** 最大重连次数 */
  maxRetries: 3,
  /** 初始退避延迟 (ms) */
  baseDelayMs: 1000,
  /** 退避乘数 */
  backoffMultiplier: 2,
  /** 最大退避延迟 (ms) */
  maxDelayMs: 10000,
  /** 连接超时 (ms) */
  connectionTimeoutMs: 5000
} as const

/**
 * 创建 Cattle Global 采集进度 WebSocket 连接。
 *
 * 连接后端 `/api/cattle-global/ws/progress` 端点，
 * 自动解析消息并分发到 onProgress（单源进度）和 onAllCompleted（全部完成）。
 *
 * P1-5: 添加自动重连逻辑（指数退避，最多 3 次）。
 *
 * @param onProgress - 收到单源进度消息时的回调
 * @param onAllCompleted - 收到全部完成消息时的回调
 * @param onError - WebSocket 连接错误时的回调（可选）
 * @param onClose - WebSocket 连接关闭时的回调（可选）
 * @param reconnectOptions - 重连配置（可选）
 * @returns 已建立的 WebSocket 实例
 */
export function createCGProgressWS(
  onProgress: (msg: CGDDDWSMessage) => void,
  onAllCompleted: (msg: AllCompletedMessage) => void,
  onError?: (error: Event) => void,
  onClose?: (event: CloseEvent) => void,
  reconnectOptions?: {
    maxRetries?: number
    baseDelayMs?: number
    backoffMultiplier?: number
    maxDelayMs?: number
  }
): WebSocket {
  // 构建 WS URL（自动适配 http/https → ws/wss）
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.host
  const url = `${protocol}//${host}${CG_DDD_BASE}/ws/progress`

  // P1-5: 重连配置
  const maxRetries = reconnectOptions?.maxRetries ?? WS_RECONNECT_DEFAULTS.maxRetries
  const baseDelayMs = reconnectOptions?.baseDelayMs ?? WS_RECONNECT_DEFAULTS.baseDelayMs
  const backoffMultiplier =
    reconnectOptions?.backoffMultiplier ?? WS_RECONNECT_DEFAULTS.backoffMultiplier
  const maxDelayMs = reconnectOptions?.maxDelayMs ?? WS_RECONNECT_DEFAULTS.maxDelayMs

  let reconnectAttempts = 0
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null
  let isIntentionalClose = false
  let ws: WebSocket

  function connect(): WebSocket {
    const socket = new WebSocket(url)

    // P1-5: 连接超时检测
    const connectionTimeout = setTimeout(() => {
      if (socket.readyState !== WebSocket.OPEN) {
        socket.close()
        if (import.meta.env.DEV) console.warn('[CG WS] 连接超时，强制关闭')
      }
    }, WS_RECONNECT_DEFAULTS.connectionTimeoutMs)

    socket.onopen = () => {
      clearTimeout(connectionTimeout)
      reconnectAttempts = 0 // 连接成功，重置重连计数
      if (import.meta.env.DEV) console.warn('[CG WS] 连接已建立')
    }

    socket.onmessage = (event: MessageEvent) => {
      try {
        const msg = JSON.parse(event.data) as CGWSMessage
        if (msg.type === 'all_completed') {
          onAllCompleted(msg as AllCompletedMessage)
        } else {
          onProgress(msg as CGDDDWSMessage)
        }
      } catch (e) {
        if (import.meta.env.DEV) console.error('[CG WS] 消息解析失败:', e)
      }
    }

    socket.onerror = (event: Event) => {
      clearTimeout(connectionTimeout)
      if (import.meta.env.DEV) console.error('[CG WS] 连接错误:', event)
      onError?.(event)
    }

    socket.onclose = (event: CloseEvent) => {
      clearTimeout(connectionTimeout)
      if (import.meta.env.DEV) console.warn('[CG WS] 连接关闭:', event.code, event.reason)

      // P1-5: 自动重连（仅非主动关闭 + 非正常关闭时尝试）
      if (!isIntentionalClose && event.code !== 1000 && reconnectAttempts < maxRetries) {
        reconnectAttempts++
        const delay = Math.min(
          baseDelayMs * Math.pow(backoffMultiplier, reconnectAttempts - 1),
          maxDelayMs
        )
        if (import.meta.env.DEV) {
          console.warn(
            `[CG WS] 将在 ${(delay / 1000).toFixed(1)}s 后重连 (${reconnectAttempts}/${maxRetries})`
          )
        }
        reconnectTimer = setTimeout(() => {
          ws = connect()
        }, delay)
      } else {
        onClose?.(event)
      }
    }

    return socket
  }

  ws = connect()

  // 暴露主动关闭方法（通过自定义属性）
  ;(ws as { _closeIntentional?: () => void })._closeIntentional = () => {
    isIntentionalClose = true
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    ws.close(1000, 'Client intentional close')
  }

  return ws
}
