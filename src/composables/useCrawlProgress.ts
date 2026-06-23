import { computed, type Ref } from 'vue'
import { SPIDER_COLORS, SPIDER_NAME_MAP } from '@/utils/crawler-registry'
import { calcDuration, formatDuration } from '@/composables/useCrawlerPolling'

export interface SpiderProgressInfo {
  status?: string
  start_time?: string
  end_time?: string
  items?: number
  error?: string
}

export interface VisibleSpiderProgressItem {
  key: string
  label: string
  statusLabel: string
  badgeClass: string
  dotClass: string
  barClass: string
  progressWidth: number
  counterText: string
  metaText: string
  durationText: string
  newCountText: string
  error: string
  sortWeight: number
}

export function useCrawlProgress(
  crawlStatus: { running: boolean; state?: string; last_result?: unknown },
  crawlProgress: Record<string, unknown>,
  spiderTimers: Ref<Record<string, number>>,
  initWaitSeconds: Ref<number>
) {
  // 计算属性：检查 RSS Spider 是否正在运行（用于显示特殊状态）
  const isRssSpiderRunning = computed(() => {
    const progress = (crawlProgress as Record<string, SpiderProgressInfo>).spider_progress || {}
    return (
      (progress as Record<string, SpiderProgressInfo>).rss_beef?.status === 'running' &&
      !(crawlProgress as Record<string, unknown>).current_spider
    )
  })

  const normalizedSpiderProgress = computed<Record<string, SpiderProgressInfo>>(
    () =>
      ((crawlProgress as Record<string, SpiderProgressInfo>).spider_progress as Record<
        string,
        SpiderProgressInfo
      >) || {}
  )

  const completedSpiderCount = computed(() => {
    const progress = normalizedSpiderProgress.value
    return Object.values(progress).filter((p) => p?.status === 'completed').length
  })

  const failedSpiderCount = computed(() => {
    const progress = normalizedSpiderProgress.value
    return Object.values(progress).filter((p) => p?.status === 'error').length
  })

  const pendingSpiderCount = computed(() => {
    const progress = normalizedSpiderProgress.value
    return Object.values(progress).filter((p) => !p?.status || p.status === 'pending').length
  })

  // 计算属性：统计正在运行的爬虫数量
  const runningSpiderCount = computed(() => {
    const progress =
      ((crawlProgress as Record<string, SpiderProgressInfo>).spider_progress as Record<
        string,
        SpiderProgressInfo
      >) || {}
    return Object.values(progress).filter((p) => (p as { status?: string }).status === 'running')
      .length
  })

  // 计算属性：是否有正在运行的爬虫
  const hasRunningSpiders = computed(() => {
    return runningSpiderCount.value > 0
  })

  // 计算属性：是否已有任一信息源进入运行/完成/失败（即已越过"纯初始化"阶段）
  const hasStartedAnySpider = computed(() => {
    const progress =
      ((crawlProgress as Record<string, SpiderProgressInfo>).spider_progress as Record<
        string,
        SpiderProgressInfo
      >) || {}
    return Object.values(progress).some((p) => {
      const status = (p as { status?: string }).status
      return status && status !== 'pending'
    })
  })

  const progressStage = computed(() => {
    if (!crawlStatus.running) return 'idle'
    if (!hasStartedAnySpider.value) return 'initializing'
    if (hasRunningSpiders.value || isRssSpiderRunning.value) return 'running'
    if (failedSpiderCount.value > 0 && completedSpiderCount.value === 0) return 'error'
    return 'finishing'
  })

  const progressHeadline = computed(() => {
    switch (progressStage.value) {
      case 'initializing':
        return '正在初始化爬虫任务'
      case 'running':
        return activeSpiderLabel.value === '等待后端返回数据源'
          ? '已进入爬取阶段'
          : `正在爬取：${activeSpiderLabel.value}`
      case 'finishing':
        return '本轮任务接近完成，正在收尾'
      case 'error':
        return '爬取过程中出现异常'
      default:
        return '当前无运行中的爬取任务'
    }
  })

  const progressMicroStatus = computed(() => {
    if (!crawlStatus.running) return '待启动'
    if (progressStage.value === 'initializing') return '初始化中'
    if (progressStage.value === 'running') return activeSpiderLabel.value
    if (progressStage.value === 'finishing') return '收尾中'
    if (progressStage.value === 'error') return '异常'
    return '空闲'
  })

  const progressDescription = computed(() => {
    if (!crawlStatus.running) return '等待启动新的爬取任务'
    if (progressStage.value === 'initializing') return '后端正在装载数据源与任务上下文'
    if (progressStage.value === 'running') return `当前焦点：${activeSpiderLabel.value}`
    if (progressStage.value === 'finishing') return '数据已抓取完毕，正在整理结果与日志'
    return '出现异常，请查看下方执行明细'
  })

  const progressSummary = computed(() => {
    const total =
      ((crawlProgress as Record<string, unknown>).total_spiders as number) ||
      visibleSpiderProgressList.value.length
    if (!crawlStatus.running) return '未运行'
    if (!total) return hasStartedAnySpider.value ? '已进入爬取' : '等待分配数据源'
    return `${completedSpiderCount.value + failedSpiderCount.value}/${total}`
  })

  const progressBarWidth = computed(() => {
    if (!crawlStatus.running) return 0

    const total =
      ((crawlProgress as Record<string, unknown>).total_spiders as number) ||
      visibleSpiderProgressList.value.length
    const done = completedSpiderCount.value + failedSpiderCount.value

    if (total > 0 && done > 0) {
      return Math.max(6, Math.min(100, Math.round((done / total) * 100)))
    }

    if (progressStage.value === 'initializing') return 0
    if (progressStage.value === 'running') return 0
    if (progressStage.value === 'finishing') return 92
    if (progressStage.value === 'error') return 100
    return 0
  })

  const progressToneClass = computed(() => {
    if (progressStage.value === 'error') return 'text-danger'
    if (progressStage.value === 'finishing') return 'text-success'
    return 'text-primary'
  })

  const progressBarClass = computed(() => {
    if (progressStage.value === 'error') return 'bg-danger'
    if (progressStage.value === 'finishing') return 'bg-success'
    return 'bg-gradient-to-r from-primary to-primary-dark'
  })

  const progressDotClass = computed(() => {
    if (progressStage.value === 'error') return 'bg-danger'
    if (progressStage.value === 'finishing') return 'bg-success'
    return 'bg-primary'
  })

  const progressStageClass = computed(() => {
    if (progressStage.value === 'error') return 'runtime-badge--danger'
    if (progressStage.value === 'finishing') return 'runtime-badge--success'
    if (progressStage.value === 'initializing') return 'runtime-badge--muted'
    return 'runtime-badge--primary'
  })

  const activeSpiderKey = computed(() => {
    if ((crawlProgress as Record<string, unknown>).current_spider)
      return (crawlProgress as Record<string, unknown>).current_spider
    const runningEntry = Object.entries(normalizedSpiderProgress.value).find(
      ([, info]) => info?.status === 'running'
    )
    return runningEntry?.[0] || ''
  })

  const getSpiderName = (key: string): string => {
    // 从 SPIDER_REGISTRY 获取名称
    return SPIDER_NAME_MAP[key] || key
  }

  const activeSpiderLabel = computed(() => {
    if (isRssSpiderRunning.value) {
      return SPIDER_NAME_MAP.rss_beef || 'RSS订阅源'
    }
    if (!activeSpiderKey.value) {
      return progressStage.value === 'initializing' ? '等待后端返回数据源' : '暂无正在运行的数据源'
    }
    return getSpiderName(activeSpiderKey.value as string)
  })

  const initializationLabel = computed(() => {
    if (progressStage.value !== 'initializing') return '—'
    return `${initWaitSeconds.value} 秒`
  })

  function formatSpiderMeta(info: SpiderProgressInfo): string {
    if (info.status === 'running' && info.start_time)
      return `开始于 ${info.start_time.slice(5, 16)}`
    if (info.status === 'completed' && info.end_time) return `完成于 ${info.end_time.slice(5, 16)}`
    if (info.status === 'error' && info.end_time) return `失败于 ${info.end_time.slice(5, 16)}`
    return '等待调度'
  }

  function getSpiderStatusUi(status?: string) {
    switch (status) {
      case 'running':
        return {
          statusLabel: '爬取中',
          badgeClass: 'bg-primary/15 text-primary',
          dotClass: 'bg-primary',
          barClass: 'bg-primary',
          progressWidth: 68
        }
      case 'completed':
        return {
          statusLabel: '已完成',
          badgeClass: 'bg-success/15 text-success',
          dotClass: 'bg-success',
          barClass: 'bg-success',
          progressWidth: 100
        }
      case 'error':
        return {
          statusLabel: '失败',
          badgeClass: 'bg-danger/15 text-danger',
          dotClass: 'bg-danger',
          barClass: 'bg-danger',
          progressWidth: 100
        }
      default:
        return {
          statusLabel: '等待中',
          badgeClass: 'bg-white/8 text-text-muted',
          dotClass: 'bg-white/40',
          barClass: 'bg-white/25',
          progressWidth: 14
        }
    }
  }

  const visibleSpiderProgressList = computed<VisibleSpiderProgressItem[]>(() => {
    const progress = normalizedSpiderProgress.value
    return Object.entries(progress)
      .map(([key, info]) => {
        const ui = getSpiderStatusUi(info?.status)
        const isRunning = info?.status === 'running'
        const durationSeconds =
          isRunning && (spiderTimers.value as Record<string, number>)[key] !== undefined
            ? (spiderTimers.value as Record<string, number>)[key]
            : info?.start_time && info?.end_time
              ? calcDuration(info.start_time, info.end_time)
              : 0

        return {
          key,
          label: getSpiderName(key),
          statusLabel: ui.statusLabel,
          badgeClass: ui.badgeClass,
          dotClass: ui.dotClass,
          barClass: ui.barClass,
          progressWidth: ui.progressWidth,
          counterText:
            info?.status === 'running'
              ? '进行中'
              : durationSeconds > 0
                ? formatDuration(durationSeconds)
                : '—',
          metaText: formatSpiderMeta(info),
          durationText: durationSeconds > 0 ? formatDuration(durationSeconds) : '—',
          newCountText: typeof info?.items === 'number' ? `新增 ${info.items} 篇` : '',
          error: info?.error || '',
          sortWeight:
            info?.status === 'running'
              ? 0
              : info?.status === 'error'
                ? 1
                : info?.status === 'completed'
                  ? 2
                  : 3
        }
      })
      .sort((a, b) => a.sortWeight - b.sortWeight || a.label.localeCompare(b.label, 'zh-CN'))
  })

  return {
    isRssSpiderRunning,
    normalizedSpiderProgress,
    completedSpiderCount,
    failedSpiderCount,
    pendingSpiderCount,
    runningSpiderCount,
    hasRunningSpiders,
    hasStartedAnySpider,
    progressStage,
    progressHeadline,
    progressDescription,
    progressSummary,
    progressBarWidth,
    progressToneClass,
    progressBarClass,
    progressDotClass,
    progressStageClass,
    progressMicroStatus,
    activeSpiderKey,
    activeSpiderLabel,
    initializationLabel,
    visibleSpiderProgressList
  }
}
