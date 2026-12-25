<template>
  <div ref="panelRef" class="cg-panel" data-console-domain="cg-global">
    <!-- 头部 -->
    <div class="cg-panel__header">
      <div>
        <h2 class="cg-panel__title">🌍 Cattle Global 数据源</h2>
        <p class="cg-panel__subtitle">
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
      <div class="cg-panel__header-right">
        <button
          v-auth="'system:crawler-console:fetch-all'"
          class="cg-panel__fetch-all-btn"
          :disabled="fetchAllLoading || isFetchAllRunning"
          @click="handleFetchAll"
        >
          <svg
            v-if="fetchAllLoading || isFetchAllRunning"
            class="cg-panel__spinner"
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.5"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <path d="M21 12a9 9 0 1 1-6.219-8.56" />
          </svg>
          <svg
            v-else
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
          </svg>
          <span>{{ fetchAllLoading || isFetchAllRunning ? '采集中...' : '一键采集全部' }}</span>
        </button>
        <div
          v-if="isFetchAllRunning && fetchAllProgress.total > 0"
          class="cg-panel__fetch-all-progress"
          aria-label="批量采集进度"
        >
          <ElProgress
            :percentage="Math.round((fetchAllProgress.completed / fetchAllProgress.total) * 100)"
            :stroke-width="4"
            :show-text="false"
          />
          <span>{{ fetchAllProgress.completed }}/{{ fetchAllProgress.total }}</span>
        </div>
        <div class="cg-panel__refresh">
          <span
            class="cg-panel__refresh-dot"
            :class="{ 'is-pulse': isDDDMode ? dddPolling : polling }"
          />
          <span class="cg-panel__refresh-text">{{
            isDDDMode ? (dddPolling ? '轮询中' : '已停止') : polling ? '轮询中' : '已停止'
          }}</span>
        </div>
      </div>
    </div>

    <!-- 四组折叠区域 -->
    <div class="cg-panel__groups">
      <CattleGlobalGroup
        title="📡 核心数据更新"
        :cards="coreCards"
        :ddd-cards="dddGroupedCards.core"
        :is-ddd-mode="isDDDMode"
        :expanded="expandedGroups.core"
        :status-map="statusMap"
        :ddd-status-map="dddStatusMap"
        @toggle="toggleGroup('core')"
        @start="onStart"
        @stop="onStop"
        @clear-logs="onClearLogs"
      />
      <CattleGlobalGroup
        title="🌦️ 气候数据更新"
        :cards="climateCards"
        :ddd-cards="dddGroupedCards.climate"
        :is-ddd-mode="isDDDMode"
        :expanded="expandedGroups.climate"
        :status-map="statusMap"
        :ddd-status-map="dddStatusMap"
        @toggle="toggleGroup('climate')"
        @start="onStart"
        @stop="onStop"
        @clear-logs="onClearLogs"
      />
      <CattleGlobalGroup
        title="📦 批量导入"
        ddd-title="📊 贸易与报告"
        :cards="importCards"
        :ddd-cards="dddGroupedCards.trade"
        :is-ddd-mode="isDDDMode"
        :expanded="expandedGroups.import"
        :status-map="statusMap"
        :ddd-status-map="dddStatusMap"
        @toggle="toggleGroup('import')"
        @start="onStart"
        @stop="onStop"
        @clear-logs="onClearLogs"
      />
      <CattleGlobalGroup
        title="🚢 海运运价数据"
        :cards="shippingCards"
        :ddd-cards="dddGroupedCards.shipping"
        :is-ddd-mode="isDDDMode"
        :expanded="expandedGroups.shipping"
        :status-map="statusMap"
        :ddd-status-map="dddStatusMap"
        @toggle="toggleGroup('shipping')"
        @start="onStart"
        @stop="onStop"
        @clear-logs="onClearLogs"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import {
    nextTick,
    onMounted,
    onUnmounted,
    onActivated,
    onDeactivated,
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
  import CattleGlobalGroup from './components/CattleGlobalGroup.vue'

  defineOptions({ name: 'CattleGlobalPanel' })

  // ── 数据源状态与卡片分组（DDD / 旧模式双套） ──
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

  // B4：移除独立 5s 轮询，消费唯一调度器的 viewModel
  const bridge = useConsoleBridge()
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      if (bridge) syncFromViewModel(bridge.viewModel.value)
    }
  )

  // ── 一键采集全部（WebSocket 驱动） ──
  const { fetchAllLoading, fetchAllProgress, isFetchAllRunning, handleFetchAll, dispose } =
    useCattleGlobalFetchAll({
      sourceCount: () => (isDDDMode.value ? dddTotalCardCount.value : CATTLE_GLOBAL_CARDS.length),
      onRefresh: refreshStatus
    })

  // ── 折叠状态 ──
  const expandedGroups = reactive({
    core: true,
    climate: false,
    import: false,
    shipping: false
  })

  function toggleGroup(group: 'core' | 'climate' | 'import' | 'shipping') {
    expandedGroups[group] = !expandedGroups[group]
  }

  // 「定位」联动：按注册表分组展开对应折叠区并滚动到卡片
  const panelRef = ref<HTMLElement | null>(null)
  const locateRequest = useConsoleLocateRequest()
  const GROUP_ALIASES: Record<string, 'core' | 'climate' | 'import' | 'shipping'> = {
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
    const target = panelRef.value?.querySelector<HTMLElement>(
      `[data-console-source-key="${escaped}"]`
    )
    target?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  })

  async function activate(): Promise<void> {
    await initMode()
    startPolling()
    if (bridge) syncFromViewModel(bridge.viewModel.value)
  }

  function release(): void {
    // 清理任务态 WebSocket 连接与兜底定时器，防止组件卸载后回调触发
    dispose()
    stopPolling()
  }

  onMounted(() => void activate())
  onActivated(() => void activate())
  onDeactivated(() => release())
  onUnmounted(() => release())

  // ── 卡片事件处理 ──
  async function onStart(key: string) {
    // 审计 #22：DDD 气候聚合卡（key='climate'）点击「运行」→ 一次触发全部气候子源
    // （优先传 sourceNames 数组，配合后端 sourceNames 子集采集契约，#12）。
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

    // 普通卡片：立即刷新状态
    refreshStatus()
  }

  function onStop(_key: string) {
    refreshStatus()
  }

  function onClearLogs(_key: string) {
    // 无需额外操作
  }
</script>

<style scoped lang="scss">
  .cg-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  /* ── 头部 ── */
  .cg-panel__header {
    display: flex;
    gap: 12px;
    align-items: flex-start;
    justify-content: space-between;
  }

  .cg-panel__title {
    margin: 0;
    font-size: 15px;
    font-weight: 600;
    line-height: 1.4;
    color: var(--text-primary);
  }

  .cg-panel__subtitle {
    margin: 2px 0 0;
    font-size: 11px;
    color: var(--text-muted);
  }

  /* ── 头部右侧区域 ── */
  .cg-panel__header-right {
    display: flex;
    flex-shrink: 0;
    gap: 10px;
    align-items: center;
  }

  /* ── 一键采集全部按钮 ── */
  .cg-panel__fetch-all-btn {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 500;
    line-height: 1.4;
    color: var(--text-primary);
    cursor: pointer;
    background: var(--art-bg-elevated, rgb(255 255 255 / 5%));
    border: 1px solid var(--art-border, rgb(255 255 255 / 10%));
    border-radius: var(--radius-md, 6px);
    transition:
      background 0.15s,
      border-color 0.15s,
      opacity 0.15s;

    &:hover:not(:disabled) {
      background: var(--art-bg-panel, rgb(255 255 255 / 8%));
      border-color: var(--art-primary, #409eff);
    }

    &:active:not(:disabled) {
      background: var(--art-bg-panel, rgb(255 255 255 / 10%));
    }

    &:disabled {
      cursor: not-allowed;
      opacity: 0.6;
    }
  }

  .cg-panel__spinner {
    animation: cg-panel-spin 0.9s linear infinite;
  }

  @keyframes cg-panel-spin {
    from {
      transform: rotate(0deg);
    }

    to {
      transform: rotate(360deg);
    }
  }

  .cg-panel__fetch-all-progress {
    display: flex;
    flex-shrink: 0;
    gap: 8px;
    align-items: center;
    min-width: 96px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 500;
    color: var(--art-primary, #409eff);
    background: var(--art-bg-elevated, rgb(255 255 255 / 5%));
    border: 1px solid var(--art-border, rgb(255 255 255 / 10%));
    border-radius: var(--radius-md);
  }

  .cg-panel__refresh {
    display: flex;
    flex-shrink: 0;
    gap: 6px;
    align-items: center;
  }

  .cg-panel__refresh-dot {
    width: 7px;
    height: 7px;
    background: var(--text-muted);
    border-radius: 50%;
    transition: background 0.2s;

    &.is-pulse {
      background: var(--art-success, #67c23a);
      animation: cg-panel-pulse 1.8s ease-in-out infinite;
    }
  }

  @keyframes cg-panel-pulse {
    0%,
    100% {
      opacity: 1;
    }

    50% {
      opacity: 0.35;
    }
  }

  .cg-panel__refresh-text {
    font-size: 11px;
    color: var(--text-muted);
  }

  /* ── 分组容器（分组本体样式见 CattleGlobalGroup.vue） ── */
  .cg-panel__groups {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
</style>
