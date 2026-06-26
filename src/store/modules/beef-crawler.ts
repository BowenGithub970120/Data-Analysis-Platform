// @ts-nocheck
/**
 * beef-crawler store
 * 管理资讯爬虫（article spider）的运行状态、统计数据、日志、调度配置
 *
 * API 路由说明：
 *   /beef/articles/stats         → /api/v1/beef/articles/stats  (beef_articles_router)
 *   /article-crawler/crawl       → /api/v1/article-crawler/*  (beef_article_crawler_router)
 *   /article-crawler/schedule/config → /api/v1/article-crawler/schedule/config  (beef_article_crawler_router)
 *
 * 注意：价格爬虫 (roujiaosuo/beeftochina/mooket) 由 CrawlerManager.vue 直接通过
 * /api/v1/crawler/process/* 独立控制，不走此 store。
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import { authFetch } from '@/utils/http/auth-fetch'

const BASE_URL = '/api/v1'

async function apiFetch<T = any>(path: string): Promise<T> {
  const res = await authFetch(`${BASE_URL}${path}`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const json = await res.json()
  return (json.data ?? json) as T
}

async function apiPost<T = any>(
  path: string,
  body?: unknown
): Promise<{ code: number; data: T; msg: string }> {
  const res = await authFetch(`${BASE_URL}${path}`, {
    method: 'POST',
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined
  })
  const json = await res.json()
  return { code: json.code ?? 0, data: (json.data ?? json) as T, msg: json.msg ?? '' }
}

export interface CrawlerStats {
  total: number
  today_new: number
  source_count: number
  last_crawl_time: string
  categories: Array<{ name: string; count: number }>
  sources: Array<{ name: string; count: number }>
}

export interface CrawlStatus {
  running: boolean
  state?: string
  current_spider?: string
  total_spiders?: number
  completed_spiders?: number
  progress_percent?: number
  last_run?: string
  last_result?: {
    status: string
    total_new: number
    ended_at?: string
    [key: string]: unknown
  }
  start_error?: string
  message?: string
}

export interface CrawlProgress {
  running: boolean
  total_spiders: number
  completed_spiders: number
  progress_percent: number
  current_spider: string
  spider_progress: Record<
    string,
    {
      status: string
      start_time?: string
      end_time?: string
      new_count?: number
      error?: string
    }
  >
}

export interface SchedulerConfig {
  enabled: boolean
  interval_hours: number
  global_limit: number
  per_spider_limits: Record<string, number>
  show_limit_settings: boolean
  show_spider_schedules: boolean
  proxy_enabled: boolean
  proxy_url: string
}

export const useCrawlerStore = defineStore('beef-crawler', () => {
  // ─── 统计数据 ───────────────────────────────────────────────────────────────
  const stats = reactive<CrawlerStats>({
    total: 0,
    today_new: 0,
    source_count: 0,
    last_crawl_time: '',
    categories: [],
    sources: []
  })

  // ─── 爬取状态 ───────────────────────────────────────────────────────────────
  const crawlStatus = reactive<CrawlStatus>({
    running: false,
    state: undefined,
    current_spider: undefined,
    total_spiders: 0,
    completed_spiders: 0,
    progress_percent: 0,
    last_run: undefined,
    last_result: undefined,
    message: ''
  })

  // ─── 爬取进度 ───────────────────────────────────────────────────────────────
  const crawlProgress = reactive<CrawlProgress>({
    running: false,
    total_spiders: 0,
    completed_spiders: 0,
    progress_percent: 0,
    current_spider: '',
    spider_progress: {}
  })

  // ─── 调度配置 ───────────────────────────────────────────────────────────────
  const schedulerConfig = reactive<SchedulerConfig>({
    enabled: false,
    interval_hours: 6,
    global_limit: 10,
    per_spider_limits: {},
    show_limit_settings: false,
    show_spider_schedules: false,
    proxy_enabled: false,
    proxy_url: ''
  })

  // ─── 日志 ───────────────────────────────────────────────────────────────────
  const logs = ref<string[]>([])

  // ─── UI 状态 ────────────────────────────────────────────────────────────────
  const ui = reactive({
    filterConfigExpanded: false
  })

  // ─── 兼容旧字段 ─────────────────────────────────────────────────────────────
  const scheduleEnabled = ref(false)
  const scheduleCron = ref('')

  // ─── Actions ────────────────────────────────────────────────────────────────

  /** 获取统计数据 */
  async function fetchStats() {
    try {
      const data = await apiFetch<any>('/beef/articles/stats')
      stats.total = data.total ?? 0
      stats.today_new = data.today_new ?? 0
      stats.source_count = data.source_count ?? 0
      stats.last_crawl_time = data.last_crawl_time ?? ''
      stats.categories = data.categories ?? []
      stats.sources = data.sources ?? []
    } catch (error: unknown) {
      console.error('[beef-crawler->data] error:', error)
      // 后端不可达时静默失败，保持默认值
    }
  }

  /** 获取资讯爬虫运行状态 */
  async function fetchStatus() {
    try {
      const data = await apiFetch<any>('/article-crawler/status')
      Object.assign(crawlStatus, {
        running: data.running ?? false,
        state: data.state ?? (data.running ? 'running' : 'idle'),
        current_spider: data.current_spider ?? '',
        total_spiders: data.total_spiders ?? 0,
        completed_spiders: data.completed_spiders ?? 0,
        progress_percent: data.progress_percent ?? 0,
        last_run: data.last_run ?? null,
        last_result: data.last_result ?? null,
        start_error: data.start_error ?? null,
        message: data.message ?? data.msg ?? ''
      })
    } catch (error: unknown) {
      console.error('[beef-crawler->data] error:', error)
      // 静默失败
    }
  }

  /** 获取爬取进度详情 */
  async function fetchCrawlProgress() {
    try {
      const data = await apiFetch<any>('/article-crawler/progress')
      Object.assign(crawlProgress, {
        running: data.running ?? false,
        total_spiders: data.total_spiders ?? 0,
        completed_spiders: data.completed_spiders ?? 0,
        progress_percent: data.progress_percent ?? 0,
        current_spider: data.current_spider ?? '',
        spider_progress: data.spider_progress ?? {}
      })
    } catch (error: unknown) {
      console.error('[beef-crawler->data] error:', error)
      // 静默失败
    }
  }

  /** 获取爬取日志 */
  async function fetchLogs(limit = 50) {
    try {
      const data = await apiFetch<any>(`/article-crawler/logs?limit=${limit}`)
      const rawLogs: unknown[] = Array.isArray(data) ? data : (data.logs ?? data.items ?? [])
      logs.value = rawLogs.map((l: Record<string, unknown>) =>
        typeof l === 'string'
          ? l
          : `[${l.time ?? l.created_at ?? ''}] ${l.message ?? l.msg ?? JSON.stringify(l)}`
      )
      if (logs.value.length > 500) logs.value = logs.value.slice(-500)
    } catch (error: unknown) {
      console.error('[beef-crawler->data] error:', error)
      // 静默失败
    }
  }

  /** 获取调度配置 */
  async function fetchSchedulerConfig() {
    try {
      const data = await apiFetch<SchedulerConfig>('/article-crawler/schedule/config')
      Object.assign(schedulerConfig, data)
      scheduleEnabled.value = data.enabled ?? false
    } catch (error: unknown) {
      console.error('[beef-crawler->data] error:', error)
      // 静默失败
    }
  }

  /** 保存调度配置 */
  async function saveSchedulerConfig() {
    try {
      const result = await apiPost('/article-crawler/schedule/config', schedulerConfig)
      if (result.data) {
        Object.assign(schedulerConfig, result.data)
        scheduleEnabled.value = result.data.enabled ?? false
      }
      return result
    } catch (error: unknown) {
      console.error('[beef-crawler->result] error:', error)
      return { code: -1, data: null, msg: '保存失败' }
    }
  }

  /** 触发资讯爬虫 */
  async function triggerCrawl(params?: Record<string, unknown>) {
    try {
      return await apiPost('/article-crawler/crawl', params)
    } catch (error: unknown) {
      console.error('[beef-crawler->triggerCrawl] error:', error)
      return { code: -1, data: null, msg: '启动失败' }
    }
  }

  /** 停止资讯爬虫 */
  async function stopCrawl() {
    try {
      return await apiPost('/article-crawler/stop')
    } catch (error: unknown) {
      console.error('[beef-crawler->stopCrawl] error:', error)
      return { code: -1, data: null, msg: '停止失败' }
    }
  }

  // ─── 兼容旧方法 ─────────────────────────────────────────────────────────────
  function setStatus(val: Partial<CrawlStatus>) {
    Object.assign(crawlStatus, val)
  }

  function appendLog(line: string) {
    logs.value.push(`[${new Date().toLocaleTimeString()}] ${line}`)
    if (logs.value.length > 500) logs.value = logs.value.slice(-500)
  }

  function clearLogs() {
    logs.value = []
  }

  function setSchedule(cron: string, enabled: boolean) {
    scheduleCron.value = cron
    scheduleEnabled.value = enabled
  }

  function reset() {
    Object.assign(crawlStatus, { running: false, message: '' })
    logs.value = []
    scheduleEnabled.value = false
    scheduleCron.value = ''
  }

  return {
    // state
    stats,
    crawlStatus,
    crawlProgress,
    schedulerConfig,
    logs,
    ui,
    // compat
    scheduleEnabled,
    scheduleCron,
    // actions
    fetchStats,
    fetchStatus,
    fetchCrawlProgress,
    fetchLogs,
    fetchSchedulerConfig,
    saveSchedulerConfig,
    triggerCrawl,
    stopCrawl,
    // compat actions
    setStatus,
    appendLog,
    clearLogs,
    setSchedule,
    reset
  }
})
