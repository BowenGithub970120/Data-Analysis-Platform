/**
 * 爬虫管理 API（肉交所 + 必孚 + 牧集）
 * 迁移到 DDD process_router: /api/v1/crawler/process/*
 * 使用原生 fetch 走 Vite 代理 /api/v1/crawler → http://127.0.0.1:8002
 * 不使用 axios（axios baseURL 指向 Supabase，会绕过 Vite 代理）
 */
import { authFetch } from '@/utils/http/auth-fetch'
import type { ApiResponse } from '@/types/api'

export type CrawlerName =
  | 'roujiaosuo'
  | 'beeftochina'
  | 'mooket'
  | 'mooket_macro'
  | 'wechat_price'
  | 'wechat_miniapp'
  | 'niuxiaohao'

export interface RoujiaosuoConfig {
  enabled: boolean
  schedule: string[]
  max_pages: number
  catid: number[] | null
  proxy: { enabled: boolean; address: string }
  concurrent: boolean
  workers: number
  timeout: number
}

export interface BeeftochinaConfig {
  enabled: boolean
  schedule: string[]
  start_date: string
  end_date: string
  username: string
  password: string
  proxy: { enabled: boolean; address: string }
  use_proxy_for_crawling: boolean
  page_timeout: number
  implicit_wait: number
}

export interface MooketConfig {
  enabled: boolean
  schedule: string[]
  proxy: { enabled: boolean; address: string }
  concurrency: number
  timeout: number
}

export interface MooketMacroConfig {
  enabled: boolean
  schedule: string[]
  keyword: string
  limit: number
  page_size: number
}

export interface WechatPriceConfig {
  enabled: boolean
  schedule: string[]
  accounts: string[]
  keywords: string[]
  max_articles: number
  after_date?: string
  output_dir?: string
  incremental?: boolean
}

export interface NiuxiaohaoConfig {
  enabled: boolean
  schedule: string[]
  max_records: number
  /** 兼容旧版后端字段（max_pages → max_records 迁移期的过渡键） */
  max_pages?: number
  start_date: string
  end_date: string
}

export interface WechatMiniappItemConfig {
  enabled: boolean
  name: string
  api_url: string
  max_pages: number
  incremental: boolean
  auth_config: { tenant_id: string; token: string }
  headers: Record<string, string>
}

export interface WechatMiniappConfig {
  enabled: boolean
  schedule: string[]
  miniapps: Record<string, WechatMiniappItemConfig>
}

export interface CrawlerConfig {
  roujiaosuo: RoujiaosuoConfig
  beeftochina: BeeftochinaConfig
  mooket: MooketConfig
  mooket_macro: MooketMacroConfig
  wechat_price: WechatPriceConfig
  wechat_miniapp: WechatMiniappConfig
  niuxiaohao: NiuxiaohaoConfig
}

export interface CrawlerStatus {
  running: boolean
  state?: string
  current_spider?: string
  current_category?: string
  total_spiders?: number
  completed_spiders?: number
  progress_percent?: number
  last_run?: string | null
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  last_result: Record<string, any> | null
  start_error?: string
  message?: string
}

export interface CrawlerStats {
  total: number
  today: number
  last_update: string | null
  categories?: Record<string, number>
}

export interface AggregateCrawlerStatsCard {
  key: string
  label: string
  value: number | string
  sub: string
  emoji: string
  color: string
  glow: string
  bar: string
}

export interface AggregateCrawlerSourceStat {
  key: string
  name: string
  total: number
  today: number
  last_update: string | null
  running: boolean
}

export interface AggregateCrawlerStats {
  total_records: number
  total_today: number
  source_count: number
  active_count: number
  latest_update: string
  sources: AggregateCrawlerSourceStat[]
}

interface ArticleCrawlerStatsResponse {
  total: number
  today_new: number
  source_count: number
  last_crawl_time: string | null
}

// BASE: DDD crawler process_router（迁移自旧版 /api/python/crawler）
export const BASE = '/api/v1/crawler/process'
const ARTICLE_BASE = '/api/v1'

export async function fetchJSON<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await authFetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  })
  if (!res.ok) {
    // 临时存储响应体解析结果，类型取决于服务器返回格式
    let data: Record<string, unknown> = {}
    let detail = ''
    try {
      data = await res.json()
      detail = (data?.detail as string) || JSON.stringify(data)
    } catch (error) {
      console.error('[crawler-manage->detail] request failed:', error)
      detail = await res.text().catch(() => '')
    }
    // 给 Error 扩展 HTTP 响应字段
    const err = new Error(`[crawler-api] ${res.status} ${path}: ${detail}`) as Error & {
      response: ApiResponse<Record<string, unknown>>
      status: number
    }
    err.response = { code: res.status, message: detail, data }
    err.status = res.status
    throw err
  }
  return res.json()
}

async function fetchArticleJSON<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await authFetch(`${ARTICLE_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  })
  if (!res.ok) {
    let detail = ''
    try {
      const data = await res.json()
      detail = data?.msg || data?.detail || JSON.stringify(data)
    } catch (error) {
      console.error('[crawler-manage->data] request failed:', error)
      detail = await res.text().catch(() => '')
    }
    throw new Error(`[article-api] ${res.status} ${path}: ${detail}`)
  }
  const json = await res.json()
  return (json.data ?? json) as T
}

export async function getCrawlerConfig(): Promise<CrawlerConfig> {
  // 后端直接返回 CrawlerConfig 对象（不是 {data: CrawlerConfig}）
  const res = await fetchJSON<CrawlerConfig>('/config')
  return res
}

export async function updateCrawlerConfig(config: CrawlerConfig): Promise<{ success: boolean }> {
  return fetchJSON<{ success: boolean }>('/config', {
    method: 'POST',
    body: JSON.stringify({ config })
  })
}

export async function startCrawler(
  name: CrawlerName,
  params?: {
    catid?: number[]
    start_date?: string
    end_date?: string
    phone?: string
    sms_code?: string
    request_sms?: boolean
    product_category?: string
    keyword?: string
    limit?: number
    page_size?: number
    category?: number[]
    accounts?: string[]
    keywords?: string[]
    miniapp_id?: string
    max_pages?: number
    max_records?: number
    incremental?: boolean
  }
): Promise<{ success: boolean; message: string }> {
  return fetchJSON<{ success: boolean; message: string }>(`/start/${name}`, {
    method: 'POST',
    body: JSON.stringify(params ?? {})
  })
}

// ─── Core operations ───

export async function stopCrawler(
  name: CrawlerName,
  miniapp_id?: string
): Promise<{ success: boolean; message: string }> {
  const query = miniapp_id ? `?miniapp_id=${encodeURIComponent(miniapp_id)}` : ''
  return fetchJSON<{ success: boolean; message: string }>(`/stop/${name}${query}`, {
    method: 'POST',
    body: JSON.stringify({})
  })
}

export async function getAllCrawlerStatus(): Promise<Record<string, CrawlerStatus>> {
  const res = await fetchJSON<ApiResponse<Record<string, CrawlerStatus>>>('/status')
  return res.data
}

export async function getCrawlerStatus(name: CrawlerName): Promise<CrawlerStatus> {
  const res = await fetchJSON<ApiResponse<CrawlerStatus>>(`/status/${name}`)
  return res.data
}

export async function getCrawlerLogs(name: CrawlerName, limit = 200): Promise<string[]> {
  const res = await fetchJSON<ApiResponse<string[]>>(`/logs/${name}?limit=${limit}`)
  return res.data
}

export async function clearCrawlerLogs(name: CrawlerName): Promise<{ success: boolean }> {
  return fetchJSON<{ success: boolean }>(`/logs/${name}`, { method: 'DELETE' })
}

export async function getAllCrawlerStats(): Promise<{
  roujiaosuo: CrawlerStats
  beeftochina: CrawlerStats
  mooket: CrawlerStats
  mooket_macro: CrawlerStats
  wechat_price: CrawlerStats
  wechat_miniapp: CrawlerStats
  niuxiaohao: CrawlerStats
}> {
  const res = await fetchJSON<{
    data: {
      roujiaosuo: CrawlerStats
      beeftochina: CrawlerStats
      mooket: CrawlerStats
      mooket_macro: CrawlerStats
      wechat_price: CrawlerStats
      wechat_miniapp: CrawlerStats
      niuxiaohao: CrawlerStats
    }
  }>('/stats')
  return res.data
}

export async function getArticleCrawlerStats(): Promise<AggregateCrawlerSourceStat> {
  const data = await fetchArticleJSON<ArticleCrawlerStatsResponse>('/beef/articles/stats')
  return {
    key: 'article',
    name: '资讯爬虫',
    total: Number(data.total ?? 0),
    today: Number(data.today_new ?? 0),
    last_update: data.last_crawl_time ?? null,
    running: false
  }
}

export async function getAggregateCrawlerStats(): Promise<AggregateCrawlerStats> {
  const [articleStats, statusMap, statsMap] = await Promise.all([
    getArticleCrawlerStats(),
    getAllCrawlerStatus(),
    getAllCrawlerStats()
  ])
  const sourceOrder: (Exclude<CrawlerName, 'mooket_macro'> | 'wechat_price')[] = [
    'roujiaosuo',
    'beeftochina',
    'mooket',
    'wechat_price',
    'wechat_miniapp',
    'niuxiaohao'
  ]
  const sourceNameMap: Record<string, string> = {
    roujiaosuo: '肉交所',
    beeftochina: '必孚',
    mooket: '牧集',
    wechat_price: '公众号价格',
    wechat_miniapp: '小程序',
    niuxiaohao: '牛小号'
  }

  const sources = [
    articleStats,
    ...sourceOrder.map((key) => ({
      key,
      name: sourceNameMap[key],
      total: Number(statsMap[key]?.total ?? 0),
      today: Number(statsMap[key]?.today ?? 0),
      last_update: statsMap[key]?.last_update ?? null,
      running: Boolean(statusMap[key]?.running)
    }))
  ]

  const latestUpdate =
    sources
      .map((item) => item.last_update)
      .filter((value): value is string => Boolean(value))
      .sort((a, b) => String(b).localeCompare(String(a)))[0] ?? ''

  return {
    total_records: sources.reduce((sum, item) => sum + item.total, 0),
    total_today: sources.reduce((sum, item) => sum + item.today, 0),
    source_count: sources.length,
    active_count: sources.filter((item) => item.running).length,
    latest_update: latestUpdate,
    sources
  }
}

// ─── WebSocket ───

export async function getCrawlerStats(name: CrawlerName): Promise<CrawlerStats> {
  const res = await fetchJSON<ApiResponse<CrawlerStats>>(`/stats/${name}`)
  return res.data
}

export function createLogWebSocket(
  name: CrawlerName,
  token: string,
  onMessage: (data: { log?: string; status?: CrawlerStatus }) => void,
  onClose?: (event: CloseEvent) => void,
  onError?: (event: Event) => void
): WebSocket {
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
  const wsUrl = `${protocol}://${location.host}${BASE}/ws/logs/${name}`

  // 使用 Sec-WebSocket-Protocol 子协议传递 token（比 query param 更安全，不会泄露到日志/浏览器历史）
  const ws = token ? new WebSocket(wsUrl, [`bearer.${token}`]) : new WebSocket(wsUrl)
  ws.onmessage = (e) => {
    try {
      onMessage(JSON.parse(e.data))
    } catch (error) {
      console.error('[crawler-manage->ws] error:', error)
    }
  }
  ws.onerror = (e) => onError?.(e)
  ws.onclose = (e) => onClose?.(e)
  return ws
}
