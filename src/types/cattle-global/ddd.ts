/**
 * Cattle Global DDD 共享类型定义
 * ================================
 *
 * 这些类型与后端 Pydantic DTO 对应，用于 DDD 架构的 system 域 API。
 *
 * 原始定义在 src/api/system/cattle-global-ddd.ts 中，
 * 提取到此处以消除与 src/api/market/cattle-global.ts 之间的类型分裂。
 *
 * 注意：此文件中的类型（如 CGDDDSourceStatus）与 market 域的类型
 * （如 SourceInfo）描述的是同一后端实体，但结构不同 —— 这是因为 system 域
 * 需要更完整的采集元信息（enabled, tables[], error），而 market 域只需要
 * 展示用字段。两者均保留，不强制合并。
 *
 * @see src/api/system/cattle-global-ddd.ts  — DDD API 函数（system 域）
 * @see src/api/market/cattle-global.ts       — 数据查询 API（market 域）
 */

// ── 数据源状态 ──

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

// ── 采集日志 ──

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

// ── 采集任务 ──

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

// ── Fire-and-forget: FetchAll ──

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

// ── 查询相关 ──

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
