<template>
  <div class="crawler-panel h-full flex flex-col" data-console-source-key="article">
    <div class="flex items-center justify-between mb-5">
      <div>
        <h3 class="text-sm font-semibold text-text-primary">资讯爬虫管理</h3>
        <p class="text-xs text-text-muted mt-0.5">资讯源、公众号与来源分布统一控制</p>
      </div>
      <button
        v-auth="'system:crawler-console:refresh'"
        class="text-xs text-text-muted hover:text-primary transition-colors px-2 py-1 rounded"
        @click="refreshConsole"
      >
        ↻ 刷新
      </button>
    </div>

    <div class="space-y-4 flex-1 min-h-0">
      <div class="glass-card p-4">
        <div class="flex items-center justify-between mb-3">
          <div class="flex items-center gap-2">
            <span class="text-xl">📰</span>
            <div>
              <div class="text-sm font-medium text-text-primary">资讯爬虫</div>
              <div class="text-xs text-text-muted">资讯源统一调度</div>
            </div>
          </div>
          <span
            class="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full"
            :class="
              store.crawlStatus.running
                ? 'bg-primary/15 text-primary'
                : 'bg-white/8 text-text-muted'
            "
          >
            <span
              v-if="store.crawlStatus.running"
              class="w-1.5 h-1.5 rounded-full bg-primary animate-pulse"
            />
            {{ store.crawlStatus.running ? '运行中' : '空闲' }}
          </span>
        </div>

        <div class="grid grid-cols-3 gap-2 mb-3">
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-base font-bold text-text-primary">{{
              store.stats.total.toLocaleString()
            }}</div>
            <div class="text-xs text-text-muted">文章总数</div>
          </div>
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-base font-bold text-primary">+{{ store.stats.today_new }}</div>
            <div class="text-xs text-text-muted">今日新增</div>
          </div>
          <div class="bg-bg-panel rounded-lg p-2 text-center">
            <div class="text-xs font-medium text-text-secondary truncate">
              {{ store.stats.last_crawl_time ? store.stats.last_crawl_time.slice(5, 16) : '—' }}
            </div>
            <div class="text-xs text-text-muted">最近更新</div>
          </div>
        </div>

        <!-- 日期范围选择器（独立于设置弹窗） -->
        <div class="mb-3">
          <el-date-picker
            v-model="crawlDateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            size="small"
            :clearable="true"
            class="w-full"
          />
          <div class="text-xs text-text-muted mt-1"
            >留空则爬取最新资讯；选择范围后仅收录该时段文章</div
          >
        </div>

        <div class="flex gap-2 mb-3">
          <button
            v-if="store.crawlStatus.running"
            v-auth="'system:crawler-console:stop'"
            class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-danger/15 text-danger border border-danger/30 hover:bg-danger/25"
            @click="handleStopCrawl()"
          >
            ⏹ 取消
          </button>
          <button
            v-else
            v-auth="'system:crawler-console:start'"
            class="flex-1 py-2 rounded-lg text-xs font-medium transition-all bg-primary/15 text-primary border border-primary/30 hover:bg-primary/25"
            @click="handleCrawl()"
          >
            ▶ 立即爬取
          </button>
          <button
            class="px-3 py-2 rounded-lg text-xs text-text-muted border border-[var(--art-gray-600)]/30 hover:border-[var(--art-gray-600)]/50 hover:text-[var(--art-gray-600)] transition-all"
            @click="settingsVisible = true"
          >
            ⚙
          </button>
        </div>

        <div v-if="store.crawlStatus.running" class="article-runtime">
          <div class="flex items-center justify-between gap-2">
            <span class="text-sm font-medium text-text-primary">{{ progressHeadline }}</span>
            <span class="text-xs text-text-muted">{{ progressMicroStatus }}</span>
          </div>
          <div class="text-xs text-text-muted mt-1">{{ progressDescription }}</div>
          <ElProgress
            :percentage="progressBarWidth"
            :stroke-width="6"
            :show-text="false"
            class="article-runtime__bar"
            :aria-label="`资讯爬取总体进度 ${progressSummary}`"
          />
          <div class="flex items-center justify-between gap-2 text-xs text-text-muted">
            <span
              >{{ progressSummary }} · 完成 {{ completedSpiderCount }} / 失败
              {{ failedSpiderCount }} / 待执行 {{ pendingSpiderCount }}</span
            >
            <span>{{ estimatedRemainingText }}</span>
          </div>

          <div
            v-if="visibleSpiderProgressList.length > 0"
            ref="detailProgressRef"
            class="article-runtime__details"
          >
            <button
              type="button"
              class="w-full flex items-center justify-between article-runtime__toggle"
              :aria-expanded="showDetailProgress"
              @click="showDetailProgress = !showDetailProgress"
            >
              <span class="text-xs text-text-muted"
                >逐 spider 明细（{{ visibleSpiderProgressList.length }}）</span
              >
              <span class="text-xs text-primary">
                {{ showDetailProgress ? '收起明细' : '展开明细' }}
              </span>
            </button>
            <div v-if="showDetailProgress" class="article-runtime__list">
              <div
                v-for="item in visibleSpiderProgressList"
                :key="item.key"
                class="article-runtime__item"
              >
                <div class="flex items-center justify-between gap-2">
                  <span class="text-xs text-text-secondary truncate">{{ item.label }}</span>
                  <span class="text-xs text-text-muted"
                    >{{ item.statusLabel }} · {{ item.counterText }}</span
                  >
                </div>
                <ElProgress :percentage="item.progressWidth" :stroke-width="4" :show-text="false" />
                <div class="flex items-center justify-between gap-2 text-xs text-text-muted">
                  <span class="truncate">{{ item.metaText }}</span>
                  <span>{{ item.durationText }}</span>
                </div>
                <div v-if="item.error" class="text-xs crawler-status-error truncate">{{
                  item.error
                }}</div>
              </div>
            </div>
          </div>
          <ElEmpty v-else :image-size="48">
            <template #description>
              <div class="text-xs text-text-muted">暂无逐 spider 明细</div>
              <ElButton size="small" class="mt-2" @click="refreshConsole">刷新进度</ElButton>
            </template>
          </ElEmpty>
        </div>

        <div v-if="store.crawlStatus.last_result" class="mt-3">
          <div class="flex items-center justify-between mb-1">
            <span class="text-xs text-text-muted">最近爬取结果</span>
            <span class="text-xs text-text-muted">{{
              store.crawlStatus.last_result.ended_at?.slice(5, 16) || '—'
            }}</span>
          </div>
          <div class="bg-bg-panel rounded-lg p-3 text-xs space-y-1.5">
            <div class="flex justify-between">
              <span class="text-text-muted">状态</span>
              <span :class="lastResultToneClass">
                {{ lastResultStatusText }}
              </span>
            </div>
            <div
              v-if="store.crawlStatus.last_result.total_new !== undefined"
              class="flex justify-between"
            >
              <span class="text-text-muted">新增文章</span>
              <span class="text-primary font-medium"
                >+{{ store.crawlStatus.last_result.total_new }}</span
              >
            </div>
          </div>
        </div>
      </div>

      <SourceDistributionCard :sources="store.stats.sources" />
    </div>

    <CrawlerPanelSettings
      v-if="settingsVisible"
      ref="settingsRef"
      :scheduler-config="store.schedulerConfig"
      :spider-schedules="spiderSchedules"
      :spider-list="spiderList"
      :translate-status="translateStatus"
      :translate-config="translateConfig"
      @close="settingsVisible = false"
      @save-base-config="handleSaveConfig"
      @init-spider-schedules="initSpiderSchedules"
      @update-spider-schedule="updateSpiderSchedule"
      @update-spider-limit="updateSpiderLimit"
      @sync-global-limit="handleGlobalLimitChange"
      @save-translate-config="handleSaveTranslateConfig"
    />
  </div>
</template>

<script setup lang="ts">
  import {
    ref,
    onMounted,
    onUnmounted,
    onActivated,
    onDeactivated,
    computed,
    watch,
    nextTick
  } from 'vue'
  import { useConsoleBridge } from './composables/useConsoleBridge'
  import { ElMessage } from '@/utils/element'
  import { useCrawlerStore } from '@/store/modules/industry-news'
  import { calcDuration, formatDuration } from '@/composables/useCrawlerPolling'
  import SourceDistributionCard from './components/SourceDistributionCard.vue'
  import CrawlerPanelSettings from './CrawlerPanelSettings.vue'
  import { useCrawlProgress } from '@/composables/useCrawlProgress'
  import { useCrawlerSchedules } from './composables/useCrawlerSchedules'
  import { useCrawlerPolling } from '@/composables/useCrawlerPolling'
  import { useCrawlerTranslate, type TranslateConfigData } from './composables/useCrawlerTranslate'

  // ========= 类型定义 =========
  interface _SpiderProgressInfo {
    status?: string
    start_time?: string
    end_time?: string
    items?: number
    error?: string
  }

  interface CrawlActionResult {
    code: number
    msg?: string
    data?: {
      triggered?: boolean
      msg?: string
    }
  }

  // ========= 状态 =========
  const store = useCrawlerStore()
  const crawlProgress = store.crawlProgress

  // ========= 翻译配置（提取到 composable） =========
  const {
    translateStatus,
    translateConfig,
    checkTranslateStatus,
    fetchTranslateConfig,
    saveTranslateConfig
  } = useCrawlerTranslate()

  const settingsRef = ref<InstanceType<typeof CrawlerPanelSettings> | null>(null)
  const showDetailProgress = ref(false)
  const settingsVisible = ref(false)
  const detailProgressRef = ref<HTMLElement | null>(null)
  const autoOpenedDetail = ref(false)
  const crawlDateRange = ref<string[] | null>(null)

  // ========= 轮询（先调用，拿到 spiderTimers / initWaitSeconds refs） =========
  async function onPollTick() {
    await store.fetchStatus()
    await store.fetchCrawlProgress()
    if (!store.crawlStatus.running) {
      stopRuntimeTracking()
      onCrawlEnd()
    }
  }

  function onCrawlEnd() {
    autoOpenedDetail.value = false
    store.fetchStats()
    store.fetchLogs()
    const totalNew = store.crawlStatus.last_result?.total_new ?? 0
    ElMessage.success(`爬取已完成，新增 ${totalNew} 篇文章`)
  }

  const {
    spiderTimers,
    initWaitSeconds,
    startInitWaitTimer,
    stopInitWaitTimer,
    startSpiderTimers,
    stopSpiderTimers
  } = useCrawlerPolling(crawlProgress, onPollTick)

  // B4：不启动 useCrawlerPolling 内置 5s pollTimer，仅保留 1s 运行耗时 UI 计时器
  function beginRuntimeTracking(): void {
    startSpiderTimers()
  }

  function stopRuntimeTracking(): void {
    stopInitWaitTimer()
    stopSpiderTimers()
  }

  // ========= 接入 useCrawlProgress composable =========
  const {
    completedSpiderCount,
    failedSpiderCount,
    pendingSpiderCount,
    progressStage,
    progressHeadline,
    progressDescription,
    progressSummary,
    progressBarWidth,
    progressMicroStatus,
    visibleSpiderProgressList
  } = useCrawlProgress(store.crawlStatus, crawlProgress, spiderTimers, initWaitSeconds)

  /** 基于已完成 spider 平均耗时与 spiderTimers 估算剩余时间 */
  const estimatedRemainingText = computed(() => {
    const total =
      Number((crawlProgress as Record<string, unknown>).total_spiders) ||
      visibleSpiderProgressList.value.length
    const done = completedSpiderCount.value + failedSpiderCount.value
    const remaining = Math.max(0, total - done)
    if (!store.crawlStatus.running || remaining === 0) return '预计剩余 —'
    const durations = Object.values(crawlProgress.spider_progress ?? {})
      .map((info) => calcDuration(info?.start_time ?? '', info?.end_time ?? ''))
      .filter((sec) => sec > 0)
    const live = Object.values(spiderTimers.value).filter((sec) => sec > 0)
    const samples = durations.length > 0 ? durations : live
    if (samples.length === 0) return '预计剩余 —'
    const avg = samples.reduce((sum, sec) => sum + sec, 0) / samples.length
    return `预计剩余 ${formatDuration(Math.round(remaining * avg))}`
  })

  // ========= 最近结果卡片（保留在主文件中） =========
  const lastResultStatusText = computed(() => {
    const status = store.crawlStatus.last_result?.status
    if (status === 'success') return '✓ 成功'
    if (status === 'partial') return '△ 部分成功'
    if (status === 'stopped') return '⏹ 已停止'
    return '✗ 失败'
  })

  const lastResultToneClass = computed(() => {
    const status = store.crawlStatus.last_result?.status
    if (status === 'success') return 'text-success'
    if (status === 'partial') return 'text-warning'
    if (status === 'stopped') return 'text-text-muted'
    return 'text-danger'
  })

  // ========= 定时配置（外提到 useCrawlerSchedules composable） =========
  const {
    spiderSchedules,
    spiderList,
    loadSpiderSchedules,
    updateSpiderSchedule,
    initSpiderSchedules
  } = useCrawlerSchedules()

  // ========= 刷新 =========
  async function refreshConsole() {
    await Promise.all([
      store.fetchStats(),
      store.fetchStatus(),
      store.fetchCrawlProgress(),
      store.fetchSchedulerConfig(),
      loadSpiderSchedules(),
      checkTranslateStatus(),
      fetchTranslateConfig()
    ])
  }

  // ========= 自动展开明细：仅「非 RUNNING→RUNNING」展开一次 =========
  let lastProgressStage = progressStage.value
  watch(progressStage, async (stage) => {
    const transitionedToRunning = lastProgressStage !== 'running' && stage === 'running'
    lastProgressStage = stage
    if (
      transitionedToRunning &&
      !autoOpenedDetail.value &&
      visibleSpiderProgressList.value.length > 0
    ) {
      showDetailProgress.value = true
      autoOpenedDetail.value = true
      await nextTick()
      detailProgressRef.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
    if (stage === 'idle') {
      autoOpenedDetail.value = false
      showDetailProgress.value = false
    }
  })

  watch(
    visibleSpiderProgressList,
    (list) => {
      if (!store.crawlStatus.running) {
        showDetailProgress.value = false
        return
      }
      if (list.length === 0) {
        showDetailProgress.value = false
      }
    },
    { immediate: true }
  )

  // ========= 控制方法 =========
  async function handleCrawl() {
    if (store.crawlStatus.running) return

    await store.fetchStatus()
    if (store.crawlStatus.running) {
      ElMessage.warning('爬取任务已在运行中')
      beginRuntimeTracking()
      return
    }

    const params: Record<string, unknown> = {}
    if (crawlDateRange.value?.length === 2) {
      params.start_date = crawlDateRange.value[0]
      params.end_date = crawlDateRange.value[1]
    }
    const res = (await store.triggerCrawl(params)) as CrawlActionResult
    if (res.code === 200) {
      if (res.data?.triggered) {
        ElMessage.success('爬取任务已启动')
        store.crawlStatus.running = true
        store.crawlStatus.state = 'starting'
        startInitWaitTimer()
        beginRuntimeTracking()
        // 后台验证启动状态
        let retries = 0
        const maxRetries = 5
        const checkInterval = 1000
        const extraRetryDelay = 1500
        const verifyStatus = async () => {
          while (retries < maxRetries) {
            await store.fetchStatus()
            await store.fetchCrawlProgress()
            const status = store.crawlStatus
            if (status.state === 'error' && status.start_error) {
              ElMessage.error('爬取任务启动失败: ' + status.start_error)
              return
            }
            if (status.state === 'running' || status.state === 'idle') return
            retries++
            if (retries < maxRetries) await new Promise((r) => setTimeout(r, checkInterval))
          }
          // 第 6 次重试：给后端更多启动时间（1.5s）
          await new Promise((r) => setTimeout(r, extraRetryDelay))
          await store.fetchStatus()
          await store.fetchCrawlProgress()
          const status = store.crawlStatus
          if (status.state === 'error' && status.start_error) {
            ElMessage.error('爬取任务启动失败: ' + status.start_error)
            return
          }
          if (status.state === 'running' || status.state === 'idle') return
          if (status.state === 'starting') {
            const spiderName = status.current_spider
            ElMessage.warning(
              spiderName
                ? `爬取任务启动较慢（${spiderName}），请稍后查看结果`
                : '爬取任务启动较慢，请稍后查看结果'
            )
          }
        }
        verifyStatus()
      } else {
        ElMessage.error(res.data?.msg || '爬取任务启动失败')
      }
    } else {
      ElMessage.error(res.msg || '启动失败，请稍后重试')
    }
  }

  async function handleStopCrawl() {
    const res = (await store.stopCrawl()) as CrawlActionResult
    if (res.code === 200) {
      ElMessage.success('爬取已停止')
      stopRuntimeTracking()
    } else {
      ElMessage.error(res.data?.msg || res.msg || '停止失败')
    }
  }

  async function handleSaveConfig() {
    const res = await store.saveSchedulerConfig()
    if (res.code === 200) {
      ElMessage.success('定时配置已保存')
    }
  }

  async function handleGlobalLimitChange(val: number | undefined) {
    if (val == null) return
    if (!store.schedulerConfig.per_spider_limits) {
      store.schedulerConfig.per_spider_limits = {}
    }
    for (const spider of spiderList) {
      store.schedulerConfig.per_spider_limits[spider.key] = val
    }
    const res = await store.saveSchedulerConfig()
    if (res.code === 200) {
      ElMessage.success(`全局限制已设为 ${val} 条，已同步至所有数据源`)
    }
  }

  async function updateSpiderLimit(spiderKey: string, value: number | undefined) {
    if (!store.schedulerConfig.per_spider_limits) {
      store.schedulerConfig.per_spider_limits = {}
    }
    if (value === undefined || value === null) {
      delete store.schedulerConfig.per_spider_limits[spiderKey]
    } else {
      store.schedulerConfig.per_spider_limits[spiderKey] = value
    }
    const res = await store.saveSchedulerConfig()
    if (res.code === 200) {
      ElMessage.success('限制设置已保存')
    }
  }

  // loadSpiderSchedules / updateSpiderSchedule / initSpiderSchedules 已外提到 useCrawlerSchedules composable

  // ========= 翻译配置（委托给 composable） =========
  async function handleSaveTranslateConfig(config: TranslateConfigData) {
    await saveTranslateConfig(config)
  }

  // B4：资讯业务进度复用页面唯一调度节拍，不自启 5s 轮询
  const bridge = useConsoleBridge()
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      if (store.crawlStatus.running) void onPollTick()
    }
  )

  // ========= 生命周期 =========
  onMounted(async () => {
    await refreshConsole()
    if (store.crawlStatus.running) {
      beginRuntimeTracking()
    }
  })

  onActivated(async () => {
    await refreshConsole()
  })

  onDeactivated(() => stopRuntimeTracking())
  onUnmounted(() => stopRuntimeTracking())
</script>
<style scoped lang="scss">
  .crawler-panel {
    color: var(--el-text-color-primary, var(--art-gray-900));
  }

  .crawler-runtime-panel {
    position: relative;
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 92%, transparent) 0%,
      color-mix(in srgb, var(--el-fill-color-light, var(--art-gray-200)) 88%, transparent) 100%
    );
    border: 1px solid color-mix(in srgb, var(--el-border-color, #d9d9d9) 72%, transparent);
    box-shadow:
      inset 0 1px 0 color-mix(in srgb, var(--art-color) 75%, transparent),
      var(--shadow-lg);
  }

  .crawler-runtime-panel::after {
    position: absolute;
    inset: 0;
    pointer-events: none;
    content: '';
    background: radial-gradient(
      circle at top right,
      color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 16%, transparent),
      transparent 34%
    );
    border-radius: var(--radius-xl);
    opacity: 0.9;
  }

  .crawler-runtime-panel > * {
    position: relative;
    z-index: 1;
  }

  .runtime-badge {
    display: inline-flex;
    gap: 8px;
    align-items: center;
    padding: 7px 10px;
    font-size: 11px;
    line-height: 1;
    color: var(--el-text-color-secondary, var(--art-gray-700));
    background: color-mix(
      in srgb,
      var(--el-fill-color-light, var(--art-gray-200)) 78%,
      transparent
    );
    border: 1px solid color-mix(in srgb, var(--el-border-color, #d9d9d9) 80%, transparent);
    border-radius: 999px;
  }

  .runtime-badge__dot,
  .runtime-focus-card__pulse {
    flex-shrink: 0;
    width: 8px;
    height: 8px;
    border-radius: 999px;
  }

  .runtime-badge--primary {
    color: color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 88%, var(--art-gray-800));
    background: color-mix(
      in srgb,
      var(--el-color-primary-light-9, var(--art-hover-color)) 94%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 30%, transparent);
  }

  .runtime-badge--success {
    color: color-mix(in srgb, var(--el-color-success, var(--art-success)) 85%, var(--art-gray-800));
    background: color-mix(
      in srgb,
      var(--el-color-success-light-9, var(--art-gray-100)) 92%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-color-success, var(--art-success)) 28%, transparent);
  }

  .runtime-badge--danger {
    color: color-mix(in srgb, var(--el-color-danger, var(--art-error)) 85%, var(--art-gray-800));
    background: color-mix(
      in srgb,
      var(--el-color-danger-light-9, var(--art-gray-100)) 92%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-color-danger, var(--art-error)) 28%, transparent);
  }

  .runtime-badge--muted {
    color: var(--el-text-color-secondary, var(--art-gray-700));
    background: color-mix(
      in srgb,
      var(--el-fill-color-light, var(--art-gray-200)) 82%,
      transparent
    );
    border-color: color-mix(in srgb, var(--el-border-color, var(--art-gray-400)) 80%, transparent);
  }

  .runtime-progress-shell {
    padding: 12px 14px;
    background: color-mix(
      in srgb,
      var(--el-fill-color-light, var(--art-gray-200)) 76%,
      transparent
    );
    border: 1px solid
      color-mix(in srgb, var(--el-border-color-light, var(--art-gray-400)) 85%, transparent);
    border-radius: 16px;
  }

  .runtime-progress-track {
    width: 100%;
    height: 8px;
    overflow: hidden;
    background: color-mix(in srgb, var(--el-fill-color, #f0f2f5) 90%, transparent);
    border-radius: 999px;
  }

  .runtime-progress-fill {
    height: 100%;
    border-radius: 999px;
    box-shadow: 0 0 18px
      color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 24%, transparent);
    transition: width 0.5s ease-out;
  }

  .runtime-kpi-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
  }

  .runtime-kpi-card,
  .runtime-stat-card {
    padding: 12px 14px;
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent),
      color-mix(in srgb, var(--el-fill-color-lighter, var(--art-gray-100)) 94%, transparent)
    );
    border: 1px solid
      color-mix(in srgb, var(--el-border-color-light, var(--art-gray-400)) 88%, transparent);
    border-radius: 16px;
  }

  .runtime-kpi-card--focus {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-color-primary-light-9, var(--art-hover-color)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
    border-color: color-mix(in srgb, var(--el-color-primary, var(--art-primary)) 22%, transparent);
  }

  .runtime-kpi-label,
  .runtime-stat-label {
    margin-bottom: 6px;
    font-size: 11px;
    color: var(--el-text-color-secondary, var(--art-gray-700));
  }

  .runtime-kpi-value,
  .runtime-stat-value {
    font-size: 13px;
    font-weight: 700;
    color: var(--el-text-color-primary, var(--art-gray-900));
  }

  .runtime-kpi-sub {
    margin-top: 6px;
    font-size: 11px;
    color: var(--el-text-color-secondary, var(--art-gray-600));
  }

  .runtime-focus-card {
    padding: 14px;
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent),
      color-mix(in srgb, var(--el-fill-color-light, var(--art-gray-200)) 86%, transparent)
    );
    border: 1px solid
      color-mix(in srgb, var(--el-border-color-light, var(--art-gray-400)) 88%, transparent);
    border-radius: var(--radius-xl);
    box-shadow: inset 0 1px 0 color-mix(in srgb, var(--art-color) 70%, transparent);
  }

  .runtime-focus-card__header {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
  }

  .runtime-stat-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 10px;
  }

  .runtime-stat-card--success {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-color-success-light-9, var(--art-gray-100)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
  }

  .runtime-stat-card--danger {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-color-danger-light-9, var(--art-gray-100)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
  }

  .runtime-stat-card--neutral {
    background: linear-gradient(
      180deg,
      color-mix(in srgb, var(--el-fill-color-light, var(--art-gray-200)) 95%, transparent),
      color-mix(in srgb, var(--el-bg-color-overlay, var(--art-color)) 96%, transparent)
    );
  }

  html.dark .crawler-runtime-panel {
    background:
      linear-gradient(180deg, rgb(15 18 29 / 94%) 0%, rgb(9 11 19 / 96%) 100%),
      radial-gradient(circle at top right, rgb(102 126 234 / 18%), transparent 38%);
    border-color: rgb(161 150 176 / 16%);
    box-shadow:
      inset 0 1px 0 rgb(255 255 255 / 4%),
      var(--shadow-xl);
  }

  html.dark .crawler-runtime-panel::after {
    background: radial-gradient(circle at top right, rgb(102 126 234 / 18%), transparent 38%);
  }

  html.dark .runtime-badge {
    color: rgb(212 212 216 / 90%);
    background: rgb(255 255 255 / 4%);
    border-color: rgb(255 255 255 / 8%);
  }

  html.dark .runtime-badge--primary {
    color: rgb(129 140 248 / 98%);
    background: rgb(79 70 229 / 14%);
    border-color: rgb(99 102 241 / 26%);
  }

  html.dark .runtime-badge--success {
    color: rgb(74 222 128 / 98%);
    background: rgb(21 128 61 / 14%);
    border-color: rgb(34 197 94 / 22%);
  }

  html.dark .runtime-badge--danger {
    color: rgb(248 113 113 / 98%);
    background: rgb(127 29 29 / 18%);
    border-color: rgb(239 68 68 / 22%);
  }

  html.dark .runtime-badge--muted {
    color: rgb(212 212 216 / 90%);
    background: rgb(255 255 255 / 5%);
    border-color: rgb(161 150 176 / 18%);
  }

  html.dark .runtime-progress-shell {
    background: rgb(255 255 255 / 3%);
    border-color: rgb(255 255 255 / 5%);
  }

  html.dark .runtime-progress-track {
    background: rgb(255 255 255 / 8%);
  }

  html.dark .runtime-kpi-card,
  html.dark .runtime-stat-card {
    background: linear-gradient(180deg, rgb(255 255 255 / 4.5%), rgb(255 255 255 / 2.5%));
    border-color: rgb(255 255 255 / 6%);
  }

  html.dark .runtime-kpi-card--focus {
    background:
      linear-gradient(180deg, rgb(99 102 241 / 14%), rgb(79 70 229 / 8%)),
      linear-gradient(180deg, rgb(255 255 255 / 4.5%), rgb(255 255 255 / 2.5%));
    border-color: rgb(99 102 241 / 18%);
  }

  html.dark .runtime-kpi-label,
  html.dark .runtime-stat-label {
    color: rgb(161 161 170 / 95%);
  }

  html.dark .runtime-kpi-value,
  html.dark .runtime-stat-value {
    color: rgb(244 244 245 / 98%);
  }

  html.dark .runtime-kpi-sub {
    color: rgb(161 161 170 / 75%);
  }

  html.dark .runtime-focus-card {
    background: rgb(5 7 13 / 34%);
    border-color: rgb(255 255 255 / 6%);
    box-shadow: inset 0 1px 0 rgb(255 255 255 / 4%);
  }

  html.dark .runtime-stat-card--success {
    background: linear-gradient(180deg, rgb(34 197 94 / 14%), rgb(255 255 255 / 3%));
  }

  html.dark .runtime-stat-card--danger {
    background: linear-gradient(180deg, rgb(239 68 68 / 14%), rgb(255 255 255 / 3%));
  }

  html.dark .runtime-stat-card--neutral {
    background: linear-gradient(180deg, rgb(161 150 176 / 12%), rgb(255 255 255 / 3%));
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .runtime-kpi-grid,
    .runtime-stat-grid {
      grid-template-columns: 1fr;
    }

    .runtime-focus-card__header {
      flex-direction: column;
      align-items: flex-start;
    }
  }

  .article-runtime {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 12px;
    background: var(--art-bg-panel);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);
  }

  .article-runtime__bar {
    margin: 4px 0;
  }

  .article-runtime__details {
    padding-top: 8px;
    border-top: 1px solid var(--art-card-border);
  }

  .article-runtime__toggle {
    padding: 4px 0;
    cursor: pointer;
    background: transparent;
    border: none;
    border-radius: var(--radius-sm);
  }

  .article-runtime__list {
    display: flex;
    flex-direction: column;
    gap: 8px;
    max-height: 220px;
    padding-right: 4px;
    overflow-y: auto;
  }

  .article-runtime__item {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 8px;
    background: var(--art-bg-elevated);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-sm);
  }

  .crawler-status-error {
    color: var(--art-error);
  }
</style>
