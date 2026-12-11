<template>
  <div class="dashboard animate-slide-up">
    <!-- 页面标题 -->
    <div class="dashboard-header">
      <div>
        <h1 class="text-2xl font-semibold text-text-primary">爬虫控制台</h1>
        <p class="text-sm text-text-muted mt-1">实时监控全网牛肉行业资讯 · 牛小号报盘 · 价格采集</p>
      </div>
    </div>

    <!-- 统计卡片 -->
    <div class="stats-grid">
      <div
        v-for="card in statCards"
        :key="card.label"
        class="glass-card metric-shell group hover:scale-[1.015] transition-all duration-300 cursor-default"
        :class="card.glow"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <div class="text-text-muted text-xs mb-2 metric-label">{{ card.label }}</div>
            <div class="text-3xl font-bold transition-all" :class="card.color">
              {{ card.value }}
            </div>
            <div class="text-xs text-text-muted mt-1.5">{{ card.sub }}</div>
          </div>
          <div class="metric-emoji">{{ card.emoji }}</div>
        </div>
        <div class="metric-footer-line" :class="card.bar"></div>
      </div>
    </div>

    <!-- 爬虫全览卡片 -->
    <div class="crawler-overview-grid">
      <div
        v-for="item in crawlerOverviewCards"
        :key="item.key"
        class="glass-card crawler-overview-card"
      >
        <div class="flex items-start justify-between gap-3">
          <div>
            <div class="flex items-center gap-2">
              <span class="crawler-overview-emoji">{{ item.emoji }}</span>
              <div class="text-sm font-semibold text-text-primary">{{ item.name }}</div>
            </div>
            <div class="text-xs text-text-muted mt-1">
              {{ item.running ? '运行中，持续写入最新结果' : '空闲中，可随时手动触发' }}
            </div>
          </div>
          <span class="crawler-state-pill" :class="item.running ? 'is-running' : 'is-idle'">
            {{ item.running ? 'RUN' : 'IDLE' }}
          </span>
        </div>

        <div class="crawler-overview-metrics mt-4">
          <div>
            <div class="text-[11px] text-text-muted">累计记录</div>
            <div class="text-xl font-bold" :class="item.tone">{{
              item.total.toLocaleString()
            }}</div>
          </div>
          <div>
            <div class="text-[11px] text-text-muted">今日新增</div>
            <div class="text-lg font-semibold text-text-primary">+{{ item.today }}</div>
          </div>
          <div>
            <div class="text-[11px] text-text-muted">最近更新</div>
            <div class="text-sm font-medium text-text-secondary">
              {{ item.last_update ? item.last_update.slice(5, 16) : '—' }}
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 分类分布 -->
    <div v-if="visibleCategories.length > 0" class="category-grid">
      <div v-for="cat in visibleCategories" :key="cat.name" class="glass-card category-card">
        <div class="category-icon">{{ catEmoji[cat.name] || '📄' }}</div>
        <div>
          <div class="text-text-muted text-xs">{{ cat.name }}</div>
          <div class="text-xl font-bold text-text-primary">{{ cat.count }}</div>
        </div>
      </div>
    </div>

    <!-- 主体双列布局 -->
    <div class="console-main-grid">
      <div class="glass-card panel-card panel-card--manager panel-card--left">
        <CrawlerPanel />
      </div>
      <div class="console-right-col">
        <div class="glass-card panel-card panel-card--manager">
          <CrawlerManager />
        </div>
        <div class="glass-card panel-card panel-card--manager">
          <CustomsCrawlerPanel />
        </div>
        <div class="glass-card panel-card panel-card--manager">
          <MiniProgramCrawlerPanel />
        </div>
      </div>
      <div class="glass-card panel-card panel-card--manager panel-card--cattle-global">
        <CattleGlobalPanel />
      </div>
    </div>

    <!-- 过滤规则设置：按钮 + 弹窗 -->
    <div class="filter-trigger-row">
      <button class="filter-trigger-btn" type="button" @click="showFilterModal = true">
        <div class="filter-trigger-btn__icon">
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3" />
          </svg>
        </div>
        <div class="text-left">
          <div class="text-sm font-semibold text-text-primary">过滤规则设置</div>
          <div class="text-xs text-text-muted mt-0.5">关键词组、数据源阈值、AI 过滤</div>
        </div>
      </button>
    </div>

    <!-- 过滤规则全屏弹窗 -->
    <Teleport to="body">
      <Transition name="modal-fade">
        <div
          v-if="showFilterModal"
          class="filter-modal-backdrop"
          @click.self="showFilterModal = false"
        >
          <div class="filter-modal-shell">
            <div class="filter-modal-header">
              <div>
                <h2 class="text-base font-semibold text-text-primary">过滤规则设置</h2>
                <p class="text-xs text-text-muted mt-0.5"
                  >关键词组、数据源阈值与 AI 过滤配置 · 修改后 60 秒自动生效</p
                >
              </div>
              <button class="filter-modal-close" title="关闭" @click="showFilterModal = false">
                <svg
                  width="20"
                  height="20"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="2"
                  stroke-linecap="round"
                >
                  <line x1="18" y1="6" x2="6" y2="18" />
                  <line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            </div>
            <div class="filter-modal-body">
              <FilterConfig embedded />
            </div>
          </div>
        </div>
      </Transition>
    </Teleport>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, reactive, ref } from 'vue'
  import { useCrawlerStore } from '@/store/modules/industry-news'
  import CrawlerPanel from './CrawlerPanel.vue'
  import FilterConfig from './FilterConfig.vue'
  import CrawlerManager from './CrawlerManager.vue'
  import CustomsCrawlerPanel from './CustomsCrawlerPanel.vue'
  import MiniProgramCrawlerPanel from './MiniProgramCrawlerPanel.vue'
  import CattleGlobalPanel from './CattleGlobalPanel.vue'
  import {
    getAggregateCrawlerStats,
    type AggregateCrawlerSourceStat
  } from '@/api/system/crawler-manage'

  defineOptions({ name: 'SystemBeefConsole' })

  const crawlerStore = useCrawlerStore()
  const showFilterModal = ref(false)

  const catEmoji: Record<string, string> = {
    新闻: '📰',
    报告: '📊',
    公众号: '📱'
  }

  const aggregateStats = reactive({
    total_records: 0,
    total_today: 0,
    source_count: 0,
    active_count: 0,
    latest_update: '',
    sources: [] as AggregateCrawlerSourceStat[]
  })

  const sourceDisplayMeta: Record<string, { emoji: string; tone: string }> = {
    资讯爬虫: { emoji: '📰', tone: 'text-info' },
    肉交所: { emoji: '🥩', tone: 'text-primary' },
    必孚: { emoji: '🐄', tone: 'text-warning' },
    牧集: { emoji: '🐂', tone: 'text-primary-green' },
    公众号价格: { emoji: '📱', tone: 'text-primary-green' }
  }

  const refreshAggregateStats = async () => {
    try {
      const data = await getAggregateCrawlerStats()
      Object.assign(aggregateStats, data)
    } catch (error: unknown) {
      console.error('[index->data] error:', error)
      Object.assign(aggregateStats, {
        total_records: 0,
        total_today: 0,
        source_count: 0,
        active_count: 0,
        latest_update: '',
        sources: []
      })
    }
  }

  const _barColors = [
    'bg-primary',
    'bg-primary-green',
    'bg-warning',
    'bg-info',
    'bg-danger',
    'bg-success'
  ]
  const _barBgs = [
    'bg-primary',
    'bg-primary-green',
    'bg-warning',
    'bg-info',
    'bg-danger',
    'bg-success'
  ]

  const statCards = computed(() => [
    {
      label: '全量爬虫记录',
      value: aggregateStats.total_records.toLocaleString(),
      sub: `四类爬虫累计数据总和`,
      emoji: '🗂️',
      color: 'text-primary',
      glow: 'glow-blue',
      bar: 'from-primary to-transparent'
    },
    {
      label: '今日新增总量',
      value: aggregateStats.total_today.toLocaleString(),
      sub: '资讯 + 价格爬虫当日新增',
      emoji: '🚀',
      color: 'text-primary-green',
      glow: 'glow-green',
      bar: 'from-primary-green to-transparent'
    },
    {
      label: '活跃爬虫数',
      value: `${aggregateStats.active_count}/${aggregateStats.source_count || 4}`,
      sub: '当前正在运行的爬虫实例',
      emoji: '🧭',
      color: 'text-warning',
      glow: '',
      bar: 'from-warning to-transparent'
    },
    {
      label: '全局最近更新',
      value: aggregateStats.latest_update ? aggregateStats.latest_update.slice(5, 16) : '—',
      sub: aggregateStats.latest_update ? '所有爬虫中最新的数据时间' : '尚未产生更新',
      emoji: '⏱️',
      color: 'text-info',
      glow: '',
      bar: 'from-info to-transparent'
    }
  ])

  const crawlerOverviewCards = computed(() =>
    aggregateStats.sources.map((source) => ({
      ...source,
      emoji: sourceDisplayMeta[source.name]?.emoji || '🕷️',
      tone: sourceDisplayMeta[source.name]?.tone || 'text-text-primary'
    }))
  )

  const visibleCategories = computed(() =>
    crawlerStore.stats.categories.filter((cat) => Number(cat.count) > 0)
  )

  const _sortedSources = computed(() =>
    [...crawlerStore.stats.sources].sort((a, b) => b.count - a.count)
  )

  const _maxSourceCount = computed(() =>
    Math.max(...crawlerStore.stats.sources.map((s) => s.count), 1)
  )

  onMounted(async () => {
    await Promise.all([
      crawlerStore.fetchStats(),
      crawlerStore.fetchLogs(),
      crawlerStore.fetchSchedulerConfig(),
      refreshAggregateStats()
    ])
  })
</script>

<style scoped lang="scss">
  .dashboard {
    min-height: 100%;
  }

  .dashboard-header {
    margin-bottom: 16px;
  }

  .stats-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 14px;
  }

  .metric-shell {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 124px;
    padding: 18px;
  }

  .metric-label {
    letter-spacing: 0.04em;
  }

  .metric-emoji {
    font-size: 30px;
    line-height: 1;
    opacity: 0.88;
    transition: transform 0.3s ease;
  }

  .group:hover .metric-emoji {
    transform: scale(1.08);
  }

  .metric-footer-line {
    height: 2px;
    margin-top: 16px;
    background-image: linear-gradient(to right, var(--tw-gradient-stops));
    border-radius: 999px;
    opacity: 0.42;
  }

  .crawler-overview-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 14px;
  }

  .crawler-overview-card {
    position: relative;
    padding: 16px;
    overflow: hidden;
  }

  .crawler-overview-card::after {
    position: absolute;
    right: -18px;
    bottom: -28px;
    width: 120px;
    height: 120px;
    pointer-events: none;
    content: '';
    background: radial-gradient(circle, rgb(102 217 239 / 18%), transparent 72%);
  }

  .crawler-overview-emoji {
    font-size: 18px;
    line-height: 1;
  }

  .crawler-overview-metrics {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 12px;
    align-items: end;
  }

  .crawler-state-pill {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 52px;
    height: 24px;
    font-size: 11px;
    letter-spacing: 0.12em;
    background: rgb(255 255 255 / 6%);
    border: 1px solid rgb(255 255 255 / 8%);
    border-radius: 999px;
  }

  .crawler-state-pill.is-running {
    color: var(--el-color-success);
    background: rgb(103 194 58 / 14%);
    border-color: rgb(103 194 58 / 26%);
  }

  .crawler-state-pill.is-idle {
    color: var(--text-muted);
  }

  .category-grid {
    display: grid;
    grid-template-columns: repeat(8, minmax(0, 1fr));
    gap: 10px;
    margin-bottom: 14px;
  }

  .category-card {
    display: flex;
    gap: 10px;
    align-items: center;
    min-height: 76px;
    padding: 12px 14px;
  }

  .category-icon {
    flex-shrink: 0;
    font-size: 28px;
    line-height: 1;
  }

  .console-main-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 14px;
    align-items: start;
    margin-top: 2px;
  }

  .console-right-col {
    display: flex;
    flex-direction: column;
    gap: 14px;
  }

  .panel-card--left {
    height: 100%;
  }

  .panel-card {
    padding: 18px;
  }

  .panel-card--manager {
    height: auto;
  }

  .panel-card--cattle-global {
    height: auto;
    overflow-y: visible;
  }

  .panel-card--sources {
    min-height: 320px;
  }

  .panel-card__header {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;
  }

  .empty-shell {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    height: 220px;
  }

  .source-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .filter-trigger-row {
    margin-top: 14px;
  }

  .filter-trigger-btn {
    display: flex;
    gap: 14px;
    align-items: center;
    width: 100%;
    padding: 14px 18px;
    color: inherit;
    text-align: left;
    cursor: pointer;
    background: var(--bg-panel, rgb(248 250 252 / 60%));
    border: 1px solid rgb(148 163 184 / 14%);

    html.dark & {
      background: rgb(255 255 255 / 2%);
      border-color: rgb(255 255 255 / 6%);
    }

    border-radius: var(--radius-lg);
    transition: all 0.2s ease;
  }

  .filter-trigger-btn:hover {
    background: var(--bg-panel, rgb(241 245 249 / 80%));
    border-color: color-mix(in srgb, var(--el-color-primary) 30%, transparent);

    html.dark & {
      background: rgb(255 255 255 / 4%);
    }
  }

  .filter-trigger-btn__icon {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    color: var(--el-color-primary);
    background: rgb(64 158 255 / 10%);
    border-radius: var(--radius-lg);
  }

  /* ── 过滤规则全屏弹窗 ── */
  .filter-modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 200;
    display: flex;
    align-items: center;
    justify-content: center;
    background: rgb(0 0 0 / 55%);
    backdrop-filter: blur(4px);
  }

  .filter-modal-shell {
    display: flex;
    flex-direction: column;
    width: 92vw;
    max-width: 1400px;
    height: 88vh;
    overflow: hidden;
    background: var(--bg-panel, var(--default-box-color, #fff));
    border: 1px solid rgb(255 255 255 / 8%);
    border-radius: var(--radius-xl);
    box-shadow: var(--shadow-xl);
  }

  .filter-modal-header {
    display: flex;
    flex-shrink: 0;
    gap: 16px;
    align-items: flex-start;
    justify-content: space-between;
    padding: 20px 24px 16px;
    border-bottom: 1px solid rgb(255 255 255 / 6%);
  }

  .filter-modal-close {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    width: 32px;
    height: 32px;
    color: var(--text-muted);
    cursor: pointer;
    background: rgb(255 255 255 / 4%);
    border: none;
    border-radius: 8px;
    transition: all 0.15s;
  }

  .filter-modal-close:hover {
    color: var(--el-color-danger);
    background: rgb(245 108 108 / 15%);
  }

  .filter-modal-body {
    flex: 1;
    padding: 20px 24px 24px;
    overflow-y: auto;
  }

  /* ── 模态过渡动画 ── */
  .modal-fade-enter-active,
  .modal-fade-leave-active {
    transition: opacity 0.22s ease;
  }

  .modal-fade-enter-active .filter-modal-shell,
  .modal-fade-leave-active .filter-modal-shell {
    transition:
      transform 0.22s ease,
      opacity 0.22s ease;
  }

  .modal-fade-enter-from,
  .modal-fade-leave-to {
    opacity: 0;
  }

  .modal-fade-enter-from .filter-modal-shell,
  .modal-fade-leave-to .filter-modal-shell {
    opacity: 0;
    transform: scale(0.97);
  }

  @media (width <= 1440px) {
    .category-grid {
      grid-template-columns: repeat(6, minmax(0, 1fr));
    }
  }

  @media (width <= 1280px) {
    .stats-grid {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }

    .crawler-overview-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .category-grid {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }

    .console-main-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  @media (width <= 992px) {
    .stats-grid,
    .console-main-grid,
    .crawler-overview-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .category-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .stats-grid,
    .console-main-grid,
    .category-grid,
    .crawler-overview-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
