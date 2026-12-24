/**
 * industry-news store
 * 管理资讯爬虫（article spider）的运行状态、统计数据、日志、调度配置
 *
 * API 路由说明：
 *   /beef/articles/stats         → /api/beef/articles/stats  (beef_articles_router)
 *   /article-crawler/crawl       → /api/article-crawler/*  (beef_article_crawler_router)
 *   /article-crawler/schedule/config → /api/article-crawler/schedule/config  (beef_article_crawler_router)
 *
 * 注意：价格爬虫 (roujiaosuo/beeftochina/mooket) 由 CrawlerManager.vue 直接通过
 * /api/crawler/process/* 独立控制，不走此 store。
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import { useIndustryNewsRepository } from '@/repositories/industry-news'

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
  msg?: string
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

export interface CrawlLogItem {
  time?: string
  created_at?: string
  message?: string
  msg?: string
  [key: string]: unknown
}

export type CrawlLogResponse = unknown[] | { logs?: unknown[]; items?: unknown[] }

export interface SaveSchedulerResult {
  code?: number
  data?: Partial<SchedulerConfig> | null
  msg?: string
}

export const useCrawlerStore = defineStore('industry-news', () => {
  const repo = useIndustryNewsRepository()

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
    global_limit: 200,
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
      const data = await repo.getStats()
      stats.total = data.total ?? 0
      stats.today_new = data.today_new ?? 0
      stats.source_count = data.source_count ?? 0
      stats.last_crawl_time = data.last_crawl_time ?? ''
      stats.categories = data.categories ?? []
      stats.sources = data.sources ?? []
    } catch (error: unknown) {
      console.error('[fetchStats] failed:', error)
    }
  }

  /** 获取资讯爬虫运行状态 */
  async function fetchStatus() {
    try {
      const data = (await repo.getStatus()) as CrawlStatus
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
      console.error('[fetchStatus] failed:', error)
    }
  }

  /** 获取爬取进度详情 */
  async function fetchCrawlProgress() {
    try {
      const data = (await repo.getProgress()) as CrawlProgress
      Object.assign(crawlProgress, {
        running: data.running ?? false,
        total_spiders: data.total_spiders ?? 0,
        completed_spiders: data.completed_spiders ?? 0,
        progress_percent: data.progress_percent ?? 0,
        current_spider: data.current_spider ?? '',
        spider_progress: data.spider_progress ?? {}
      })
    } catch (error: unknown) {
      console.error('[fetchCrawlProgress] failed:', error)
    }
  }

  /** 获取爬取日志 */
  async function fetchLogs(limit = 50) {
    try {
      const data = (await repo.getLogs(limit)) as CrawlLogResponse
      const rawLogs: unknown[] = Array.isArray(data) ? data : (data.logs ?? data.items ?? [])
      logs.value = rawLogs.map((l) => {
        if (typeof l === 'string') return l
        const item = l as CrawlLogItem
        return `[${item.time ?? item.created_at ?? ''}] ${item.message ?? item.msg ?? JSON.stringify(item)}`
      })
      if (logs.value.length > 500) logs.value = logs.value.slice(-500)
    } catch (error: unknown) {
      console.error('[fetchLogs] failed:', error)
    }
  }

  /** 获取调度配置 */
  async function fetchSchedulerConfig() {
    try {
      const data = (await repo.getScheduleConfig()) as SchedulerConfig
      Object.assign(schedulerConfig, data)
      scheduleEnabled.value = data.enabled ?? false
    } catch (error: unknown) {
      console.error('[fetchSchedulerConfig] failed:', error)
    }
  }

  /** 保存调度配置 */
  async function saveSchedulerConfig() {
    try {
      const result = (await repo.updateScheduleConfig(
        schedulerConfig as unknown as Record<string, unknown>
      )) as SaveSchedulerResult
      if (result.data) {
        Object.assign(schedulerConfig, result.data)
        scheduleEnabled.value = result.data.enabled ?? false
      }
      return result
    } catch (_error: unknown) {
      return { code: -1, data: null, msg: '保存失败' }
    }
  }

  /** 触发资讯爬虫 */
  async function triggerCrawl(params?: Record<string, unknown>) {
    try {
      return await repo.startCrawl(params)
    } catch (error: unknown) {
      const err = error as { response?: { data?: { msg?: string } }; message?: string }
      const msg = err?.response?.data?.msg || err?.message || '启动失败'
      return { code: -1, data: null, msg }
    }
  }

  /** 停止资讯爬虫 */
  async function stopCrawl() {
    try {
      return await repo.abortCrawl()
    } catch (error: unknown) {
      const err = error as { response?: { data?: { msg?: string } }; message?: string }
      const msg = err?.response?.data?.msg || err?.message || '停止失败'
      return { code: -1, data: null, msg }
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
