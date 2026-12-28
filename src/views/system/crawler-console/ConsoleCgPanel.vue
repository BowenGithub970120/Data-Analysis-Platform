<template>
  <div ref="panelRef" class="cc-cg" data-console-domain="cg-global">
    <div class="cc-cg__head">
      <div class="cc-cg__head-text">
        <p class="cc-cg__subtitle">
          <template v-if="isDDDMode">
            {{ dddTotalCardCount }} 个数据源 · {{ dddGroupedCards.shipping.length }} 个海运 ·
            状态自动刷新
          </template>
          <template v-else>
            {{ CATTLE_GLOBAL_CARDS.length }} 个可用脚本 · {{ shippingCards.length }} 个海运 ·
            状态自动刷新
          </template>
        </p>
      </div>
      <div class="cc-cg__head-right">
        <button
          v-auth="'system:crawler-console:fetch-all'"
          type="button"
          class="cc-cg__fetch-all"
          :disabled="fetchAllLoading || isFetchAllRunning"
          @click="handleFetchAll()"
        >
          {{ fetchAllLoading || isFetchAllRunning ? '采集中...' : '一键采集全部' }}
        </button>
        <div
          v-if="isFetchAllRunning && fetchAllProgress.total > 0"
          class="cc-cg__fetch-progress"
          aria-label="批量采集进度"
        >
          <ConsoleLineProgress
            variant="batch"
            tone="running"
            :percent="(fetchAllProgress.completed / fetchAllProgress.total) * 100"
            label="Cattle Global 批量采集进度"
          />
          <span class="cc-cg__fetch-count"
            >{{ fetchAllProgress.completed }}/{{ fetchAllProgress.total }}</span
          >
        </div>
        <div class="cc-cg__refresh">
          <span
            class="cc-cg__refresh-dot"
            :class="{ 'is-pulse': isDDDMode ? dddPolling : polling }"
          />
          <span class="cc-cg__refresh-text">{{
            isDDDMode ? (dddPolling ? '轮询中' : '已停止') : polling ? '轮询中' : '已停止'
          }}</span>
        </div>
      </div>
    </div>

    <div class="cc-cg__toolbar">
      <div class="cc-cg__search">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          aria-hidden="true"
        >
          <circle cx="11" cy="11" r="7" />
          <path d="M20 20l-3.5-3.5" />
        </svg>
        <input
          v-model="keyword"
          type="search"
          class="cc-cg__search-input"
          placeholder="搜索数据源 / 脚本 / 数据库…"
          aria-label="搜索 Cattle Global 数据源"
        />
      </div>
      <div class="cc-cg__segmented" role="group" aria-label="状态筛选">
        <button
          v-for="opt in STATUS_OPTIONS"
          :key="opt.value"
          type="button"
          :class="{ 'is-active': statusFilter === opt.value }"
          :aria-pressed="statusFilter === opt.value"
          @click="statusFilter = opt.value"
        >
          {{ opt.label }}
        </button>
      </div>
      <span class="cc-cg__toolbar-spacer" />
      <button type="button" class="cc-cg__collapse" @click="toggleAllGroups">
        {{ allGroupsExpanded ? '折叠全部' : '展开全部' }}
      </button>
    </div>

    <div class="cc-cg__groups">
      <CattleGlobalGroup
        v-for="group in GROUP_DEFS"
        :key="group.key"
        :group-key="group.key"
        :title="group.title"
        :ddd-title="group.dddTitle"
        :cards="filteredCards(groupCards[group.key])"
        :ddd-cards="filteredCards(dddGroupedCards[group.dddKey ?? group.key])"
        :is-ddd-mode="isDDDMode"
        :expanded="expandedGroups[group.key]"
        :status-map="statusMap"
        :ddd-status-map="dddStatusMap"
        @toggle="toggleGroup(group.key)"
        @start="onStart"
        @stop="onStop"
        @clear-logs="onClearLogs"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleCgPanel — Cattle Global 域面板（源 CattleGlobalPanel.vue 427 行瘦身）
   * 批次 4px 进度统一用 ConsoleLineProgress（variant="batch"）；去 emoji，分组标题纯文字。
   */
  import {
    computed,
    nextTick,
    onActivated,
    onDeactivated,
    onMounted,
    onUnmounted,
    reactive,
    ref,
    watch
  } from 'vue'
  import { ElMessage } from '@/utils/element'
  import {
    CATTLE_GLOBAL_CARDS,
    startCGDDDFetchAll,
    type CattleGlobalCardConfig
  } from '@/api/system/crawler-manage'
  import { useCattleGlobalSources } from './composables/useCattleGlobalSources'
  import { useCattleGlobalFetchAll } from './composables/useCattleGlobalFetchAll'
  import { useConsoleBridge } from './composables/useConsoleBridge'
  import { useConsoleLocateRequest } from './composables/useConsoleLocate'
  import ConsoleLineProgress from './ConsoleLineProgress.vue'
  import CattleGlobalGroup from './components/CattleGlobalGroup.vue'

  defineOptions({ name: 'ConsoleCgPanel' })

  type GroupKey = 'core' | 'climate' | 'import' | 'shipping'
  type DddGroupKey = 'core' | 'climate' | 'trade' | 'shipping'

  const GROUP_DEFS: Array<{
    key: GroupKey
    title: string
    dddTitle?: string
    dddKey?: DddGroupKey
  }> = [
    { key: 'core', title: '核心数据更新' },
    { key: 'climate', title: '气候数据更新' },
    { key: 'import', title: '批量导入', dddTitle: '贸易与报告', dddKey: 'trade' },
    { key: 'shipping', title: '海运运价数据' }
  ]

  const {
    isDDDMode,
    dddStatusMap,
    dddPolling,
    statusMap,
    polling,
    coreCards,
    climateCards,
    importCards,
    shippingCards,
    climateSubSources,
    dddGroupedCards,
    dddTotalCardCount,
    initMode,
    startPolling,
    stopPolling,
    refreshStatus,
    syncFromViewModel
  } = useCattleGlobalSources()

  const groupCards = computed(() => ({
    core: coreCards.value,
    climate: climateCards.value,
    import: importCards.value,
    shipping: shippingCards.value
  }))

  // B4：消费唯一调度器的 viewModel
  const bridge = useConsoleBridge()
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      if (bridge) syncFromViewModel(bridge.viewModel.value)
    }
  )

  const { fetchAllLoading, fetchAllProgress, isFetchAllRunning, handleFetchAll, dispose } =
    useCattleGlobalFetchAll({
      sourceCount: () => (isDDDMode.value ? dddTotalCardCount.value : CATTLE_GLOBAL_CARDS.length),
      onRefresh: refreshStatus
    })

  const expandedGroups = reactive<Record<GroupKey, boolean>>({
    core: true,
    climate: false,
    import: false,
    shipping: false
  })

  async function toggleGroup(group: GroupKey): Promise<void> {
    expandedGroups[group] = !expandedGroups[group]
    if (!expandedGroups[group]) return
    await nextTick()
    // 展开后把卡片区带进舞台滚动视口，避免只露出分组头
    panelRef.value
      ?.querySelector<HTMLElement>(`[data-console-group="${group}"] .cg-group__body`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }

  /** 本地数据源检索与状态筛选（纯 UI，不触发任何采集请求） */
  const keyword = ref('')
  const statusFilter = ref<'all' | 'running' | 'error'>('all')
  const STATUS_OPTIONS: Array<{ value: 'all' | 'running' | 'error'; label: string }> = [
    { value: 'all', label: '全部' },
    { value: 'running', label: '运行中' },
    { value: 'error', label: '异常' }
  ]
  const allGroupsExpanded = computed(() => GROUP_DEFS.every((g) => expandedGroups[g.key]))

  function toggleAllGroups(): void {
    const expand = !allGroupsExpanded.value
    for (const g of GROUP_DEFS) expandedGroups[g.key] = expand
  }

  function cardStatus(card: CattleGlobalCardConfig): 'running' | 'error' | 'done' | 'idle' {
    if (isDDDMode.value) {
      const status = dddStatusMap.value[card.key as string]
      if (status?.status === 'running') return 'running'
      if (status?.status === 'error') return 'error'
      return (status?.tableCount ?? 0) > 0 ? 'done' : 'idle'
    }
    const status = statusMap.value[card.key as string]
    if (status?.running) return 'running'
    if (status?.start_error) return 'error'
    return 'idle'
  }

  function filteredCards(cards?: CattleGlobalCardConfig[]): CattleGlobalCardConfig[] {
    if (!cards?.length) return []
    const q = keyword.value.trim().toLowerCase()
    return cards.filter((card) => {
      const hitKeyword =
        !q ||
        [card.displayName, card.scriptName, card.targetDb, ...(card.badges ?? [])]
          .join(' ')
          .toLowerCase()
          .includes(q)
      const hitStatus = statusFilter.value === 'all' || cardStatus(card) === statusFilter.value
      return hitKeyword && hitStatus
    })
  }

  // 「定位」联动：按注册表分组展开对应折叠区并滚动到卡片
  const panelRef = ref<HTMLElement | null>(null)
  const locateRequest = useConsoleLocateRequest()
  const GROUP_ALIASES: Record<string, GroupKey> = {
    core: 'core',
    climate: 'climate',
    trade: 'import',
    import: 'import',
    shipping: 'shipping'
  }
  watch(locateRequest, async (request) => {
    if (!request) return
    const group = GROUP_ALIASES[request.group]
    if (group) expandedGroups[group] = true
    await nextTick()
    const escaped = typeof CSS !== 'undefined' && CSS.escape ? CSS.escape(request.key) : request.key
    panelRef.value
      ?.querySelector<HTMLElement>(`[data-console-source-key="${escaped}"]`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })

  async function activate(): Promise<void> {
    await initMode()
    startPolling()
    if (bridge) syncFromViewModel(bridge.viewModel.value)
  }

  function release(): void {
    dispose()
    stopPolling()
  }

  onMounted(() => void activate())
  onActivated(() => void activate())
  onDeactivated(() => release())
  onUnmounted(() => release())

  async function onStart(key: string): Promise<void> {
    // DDD 气候聚合卡点击「运行」→ 一次触发全部气候子源（审计 #22 / #12 契约）
    if (isDDDMode.value && key === 'climate') {
      const subSources = climateSubSources.value
      if (subSources.length > 0) {
        try {
          const result = await startCGDDDFetchAll(subSources)
          ElMessage.success(`已触发 ${subSources.length} 个气候数据源采集 (jobId=${result.jobId})`)
        } catch (error: unknown) {
          const err = error as { status?: number; message?: string }
          if (err?.status === 409) {
            ElMessage.warning('已有采集任务在运行，请等待完成后再试')
          } else {
            ElMessage.error('触发气候数据源采集失败: ' + (err?.message || '未知错误'))
          }
        }
      } else {
        ElMessage.info('暂无可触发的气候数据源')
      }
      refreshStatus()
      return
    }
    refreshStatus()
  }

  function onStop(_key: string): void {
    refreshStatus()
  }

  function onClearLogs(_key: string): void {
    // 无需额外操作
  }
</script>

<style scoped lang="scss" src="./styles/console-cg.scss"></style>
