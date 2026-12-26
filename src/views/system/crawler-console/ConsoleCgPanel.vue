<template>
  <div ref="panelRef" class="cc-cg" data-console-domain="cg-global">
    <div class="cc-cg__head">
      <div>
        <h3 class="cc-cg__title">Cattle Global 数据源</h3>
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

    <div class="cc-cg__groups">
      <CattleGlobalGroup
        v-for="group in GROUP_DEFS"
        :key="group.key"
        :title="group.title"
        :ddd-title="group.dddTitle"
        :cards="groupCards[group.key]"
        :ddd-cards="dddGroupedCards[group.key]"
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
  import { CATTLE_GLOBAL_CARDS, startCGDDDFetchAll } from '@/api/system/crawler-manage'
  import { useCattleGlobalSources } from './composables/useCattleGlobalSources'
  import { useCattleGlobalFetchAll } from './composables/useCattleGlobalFetchAll'
  import { useConsoleBridge } from './composables/useConsoleBridge'
  import { useConsoleLocateRequest } from './composables/useConsoleLocate'
  import ConsoleLineProgress from './ConsoleLineProgress.vue'
  import CattleGlobalGroup from './components/CattleGlobalGroup.vue'

  defineOptions({ name: 'ConsoleCgPanel' })

  type GroupKey = 'core' | 'climate' | 'import' | 'shipping'

  const GROUP_DEFS: Array<{ key: GroupKey; title: string; dddTitle?: string }> = [
    { key: 'core', title: '核心数据更新' },
    { key: 'climate', title: '气候数据更新' },
    { key: 'import', title: '批量导入', dddTitle: '贸易与报告' },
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

  function toggleGroup(group: GroupKey): void {
    expandedGroups[group] = !expandedGroups[group]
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
