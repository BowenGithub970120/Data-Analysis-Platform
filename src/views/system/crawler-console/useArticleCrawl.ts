/**
 * useArticleCrawl — 资讯采集运行切片（从 ConsoleCrawlerColumn.vue 抽出，行数上限拆分，语义不改）
 * - 轮询沿用 useCrawlerPolling + useCrawlProgress（composables/ 只读，不改其签名）
 * - B4：资讯业务进度复用页面唯一调度节拍（bridge.tickSeq），不自启 5s 轮询
 * - C2：分类 chips 为静态统计（store categories/sources 无关联映射），真实过滤在 filter-rules 域
 */
import { computed, ref, watch } from 'vue'
import { ElMessage } from '@/utils/element'
import { useCrawlerStore } from '@/store/modules/industry-news'
import { calcDuration, formatDuration, useCrawlerPolling } from '@/composables/useCrawlerPolling'
import { useCrawlProgress } from '@/composables/useCrawlProgress'
import { useConsoleBridge } from './composables/useConsoleBridge'
import type { SourceSpiderItem } from './ConsoleSourceBlock.vue'

export function useArticleCrawl() {
  const store = useCrawlerStore()
  const crawlProgress = store.crawlProgress
  const dateStart = ref('')
  const dateEnd = ref('')

  async function onPollTick(): Promise<void> {
    await store.fetchStatus()
    await store.fetchCrawlProgress()
    if (!store.crawlStatus.running) onCrawlEnd()
  }

  function onCrawlEnd(): void {
    store.fetchStats()
    ElMessage.success(`爬取已完成，新增 ${store.crawlStatus.last_result?.total_new ?? 0} 篇文章`)
  }

  const { spiderTimers, initWaitSeconds, startInitWaitTimer, startSpiderTimers, stopSpiderTimers } =
    useCrawlerPolling(crawlProgress, onPollTick)

  const {
    completedSpiderCount,
    failedSpiderCount,
    pendingSpiderCount,
    progressSummary,
    progressBarWidth,
    visibleSpiderProgressList
  } = useCrawlProgress(store.crawlStatus, crawlProgress, spiderTimers, initWaitSeconds)

  /** 基于已完成 spider 平均耗时与 spiderTimers 估算剩余时间（原 CrawlerPanel 语义保留） */
  const estimatedRemainingText = computed(() => {
    const total =
      Number((crawlProgress as Record<string, unknown>).total_spiders) ||
      visibleSpiderProgressList.value.length
    const remaining = Math.max(0, total - completedSpiderCount.value - failedSpiderCount.value)
    if (!store.crawlStatus.running || remaining === 0) return '预计剩余 —'
    const durations = Object.values(crawlProgress.spider_progress ?? {})
      .map((info) => calcDuration(info?.start_time ?? '', info?.end_time ?? ''))
      .filter((sec) => sec > 0)
    const samples =
      durations.length > 0 ? durations : Object.values(spiderTimers.value).filter((sec) => sec > 0)
    if (samples.length === 0) return '预计剩余 —'
    const avg = samples.reduce((sum, sec) => sum + sec, 0) / samples.length
    return `预计剩余 ${formatDuration(Math.round(remaining * avg))}`
  })

  const spiderItems = computed<SourceSpiderItem[]>(() =>
    visibleSpiderProgressList.value.map((item) => ({
      key: item.key,
      label: item.label,
      statusLabel: item.statusLabel,
      counterText: item.counterText,
      progressWidth: item.progressWidth,
      metaText: item.metaText,
      durationText: item.durationText,
      error: item.error
    }))
  )

  const lastResultStatusText = computed(() => {
    const status = store.crawlStatus.last_result?.status
    return status === 'success'
      ? '成功'
      : status === 'partial'
        ? '部分成功'
        : status === 'stopped'
          ? '已停止'
          : '失败'
  })
  const lastResultToneClass = computed(() => {
    const status = store.crawlStatus.last_result?.status
    return status === 'success'
      ? 'is-ok'
      : status === 'partial'
        ? 'is-warn'
        : status === 'stopped'
          ? 'is-muted'
          : 'is-fail'
  })

  async function refreshProgress(): Promise<void> {
    await Promise.all([store.fetchStats(), store.fetchStatus(), store.fetchCrawlProgress()])
  }

  async function handleCrawl(): Promise<void> {
    if (store.crawlStatus.running) return
    await store.fetchStatus()
    if (store.crawlStatus.running) {
      ElMessage.warning('爬取任务已在运行中')
      startSpiderTimers()
      return
    }
    const params: Record<string, unknown> = {}
    if (dateStart.value) params.start_date = dateStart.value
    if (dateEnd.value) params.end_date = dateEnd.value
    const res = (await store.triggerCrawl(params)) as {
      code: number
      msg?: string
      data?: { triggered?: boolean; msg?: string }
    }
    if (res.code !== 200) {
      ElMessage.error(res.msg || '启动失败，请稍后重试')
      return
    }
    if (!res.data?.triggered) {
      ElMessage.error(res.data?.msg || '爬取任务启动失败')
      return
    }
    ElMessage.success('爬取任务已启动')
    store.crawlStatus.running = true
    store.crawlStatus.state = 'starting'
    startInitWaitTimer()
    startSpiderTimers()
  }

  async function handleStopCrawl(): Promise<void> {
    const res = (await store.stopCrawl()) as { code: number; msg?: string; data?: { msg?: string } }
    if (res.code === 200) {
      ElMessage.success('爬取已停止')
      stopSpiderTimers()
    } else {
      ElMessage.error(res.data?.msg || res.msg || '停止失败')
    }
  }

  async function init(): Promise<void> {
    await Promise.all([
      store.fetchStats(),
      store.fetchStatus(),
      store.fetchCrawlProgress(),
      store.fetchSchedulerConfig()
    ])
    if (store.crawlStatus.running) startSpiderTimers()
  }

  async function release(): Promise<void> {
    stopSpiderTimers()
  }

  // B4：资讯业务进度复用页面唯一调度节拍（bridge.tickSeq），不自启 5s 轮询
  const bridge = useConsoleBridge()
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      if (store.crawlStatus.running) void onPollTick()
    }
  )

  return {
    store,
    dateStart,
    dateEnd,
    progressSummary,
    progressBarWidth,
    completedSpiderCount,
    failedSpiderCount,
    pendingSpiderCount,
    estimatedRemainingText,
    spiderItems,
    lastResultStatusText,
    lastResultToneClass,
    refreshProgress,
    handleCrawl,
    handleStopCrawl,
    init,
    release
  }
}
