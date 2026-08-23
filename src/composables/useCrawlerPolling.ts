import { ref, onUnmounted } from 'vue'

/**
 * 统一的爬虫轮询间隔（毫秒），从环境变量 VITE_CRAWLER_POLL_INTERVAL_MS 读取，默认 5000。
 * 资讯爬虫和 CG 面板共用。
 */
export const CRAWLER_POLL_INTERVAL_MS =
  Number(import.meta.env.VITE_CRAWLER_POLL_INTERVAL_MS) || 5000

export interface SpiderProgressEntry {
  status?: string
  start_time?: string
  end_time?: string
  items?: number
  error?: string
}

export interface CrawlProgressState {
  spider_progress?: Record<string, SpiderProgressEntry>
  current_spider?: string
  total_spiders?: number
}

/** Calculate duration in seconds between two ISO-ish datetime strings */
export function calcDuration(startTime: string, endTime: string): number {
  const start = new Date(startTime.replace(' ', 'T')).getTime()
  const end = new Date(endTime.replace(' ', 'T')).getTime()
  if (isNaN(start) || isNaN(end)) return 0
  return Math.floor((end - start) / 1000)
}

/** Format seconds into human-readable duration string */
export function formatDuration(seconds: number): string {
  if (seconds < 60) return `${seconds} 秒`
  const minutes = Math.floor(seconds / 60)
  const remainSeconds = seconds % 60
  if (minutes < 60) return remainSeconds ? `${minutes} 分 ${remainSeconds} 秒` : `${minutes} 分`
  const hours = Math.floor(minutes / 60)
  const remainMinutes = minutes % 60
  return remainMinutes ? `${hours} 时 ${remainMinutes} 分` : `${hours} 时`
}

export function useCrawlerPolling(
  crawlProgress: CrawlProgressState,
  onPollTick?: () => void | Promise<void>,
  _onCrawlEnd?: () => void
) {
  // Per-spider running timers (seconds elapsed)
  const spiderTimers = ref<Record<string, number>>({})
  let spiderTimerInterval: ReturnType<typeof setInterval> | null = null

  // Init wait timer (seconds spent waiting for total_spiders > 0)
  const initWaitSeconds = ref(0)
  let initWaitTimer: ReturnType<typeof setInterval> | null = null

  // Polling timer
  let pollTimer: ReturnType<typeof setInterval> | null = null
  const isPolling = ref(false)

  // ---------------------------------------------------------------------------
  // Spider timers
  // ---------------------------------------------------------------------------
  function startSpiderTimers() {
    if (spiderTimerInterval) return
    spiderTimerInterval = setInterval(() => {
      const now = Date.now()
      const progress = crawlProgress.spider_progress || {}
      const newTimers: Record<string, number> = {}
      for (const [name, info] of Object.entries(progress) as [string, SpiderProgressEntry][]) {
        if (info.status === 'running' && info.start_time) {
          const start = new Date(info.start_time.replace(' ', 'T')).getTime()
          if (!isNaN(start)) {
            newTimers[name] = Math.floor((now - start) / 1000)
          }
        }
      }
      spiderTimers.value = newTimers
    }, 1000)
  }

  function stopSpiderTimers() {
    if (spiderTimerInterval) {
      clearInterval(spiderTimerInterval)
      spiderTimerInterval = null
    }
    spiderTimers.value = {}
  }

  // ---------------------------------------------------------------------------
  // Init wait timer
  // ---------------------------------------------------------------------------
  function startInitWaitTimer() {
    initWaitSeconds.value = 0
    if (initWaitTimer) clearInterval(initWaitTimer)
    initWaitTimer = setInterval(() => {
      if (crawlProgress.total_spiders === 0) {
        initWaitSeconds.value++
      } else {
        stopInitWaitTimer()
      }
    }, 1000)
  }

  function stopInitWaitTimer() {
    if (initWaitTimer) {
      clearInterval(initWaitTimer)
      initWaitTimer = null
    }
    initWaitSeconds.value = 0
  }

  // ---------------------------------------------------------------------------
  // Polling
  // ---------------------------------------------------------------------------
  function startPolling() {
    if (pollTimer) return
    isPolling.value = true
    startSpiderTimers()
    pollTimer = setInterval(async () => {
      await onPollTick?.()
      // Note: crawl-end detection is handled in onPollTick's caller
      // (the component checks store.crawlStatus.running and calls stopPolling)
    }, CRAWLER_POLL_INTERVAL_MS)
  }

  function stopPolling() {
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
    isPolling.value = false
    stopInitWaitTimer()
    stopSpiderTimers()
  }

  // ---------------------------------------------------------------------------
  // Cleanup
  // ---------------------------------------------------------------------------
  onUnmounted(() => {
    stopPolling()
  })

  return {
    spiderTimers,
    initWaitSeconds,
    isPolling,
    startSpiderTimers,
    stopSpiderTimers,
    startInitWaitTimer,
    stopInitWaitTimer,
    startPolling,
    stopPolling
  }
}
