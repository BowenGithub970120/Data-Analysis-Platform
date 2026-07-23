<template>
  <div class="cg-panel">
    <!-- 头部 -->
    <div class="cg-panel__header">
      <div>
        <h2 class="cg-panel__title">🌍 Cattle Global 数据源</h2>
        <p class="cg-panel__subtitle"
          >{{ CATTLE_GLOBAL_CARDS.length }} 个可用脚本 · {{ shippingCards.length }} 个海运 ·
          {{ CATTLE_GLOBAL_UNREACHABLE.length }} 个不可达源 · 状态自动刷新</p
        >
      </div>
      <div class="cg-panel__header-right">
        <button
          v-auth="'system:crawler-console:fetch-all'"
          class="cg-panel__fetch-all-btn"
          :disabled="fetchAllLoading"
          @click="handleFetchAll"
        >
          <svg
            v-if="fetchAllLoading"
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
          <span>{{ fetchAllLoading ? '采集中...' : '一键采集全部' }}</span>
        </button>
        <div class="cg-panel__refresh">
          <span class="cg-panel__refresh-dot" :class="{ 'is-pulse': polling }" />
          <span class="cg-panel__refresh-text">{{ polling ? '轮询中' : '已停止' }}</span>
        </div>
      </div>
    </div>

    <!-- 三组折叠区域 -->
    <div class="cg-panel__groups">
      <!-- 核心数据更新 -->
      <div class="cg-panel__group">
        <button class="cg-panel__group-header" @click="toggleGroup('core')">
          <svg
            class="cg-panel__chevron"
            :class="{ 'is-open': expandedGroups.core }"
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.5"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <polyline points="9 18 15 12 9 6" />
          </svg>
          <span class="cg-panel__group-title">📡 核心数据更新</span>
          <span class="cg-panel__group-count">{{ coreCards.length }} 脚本</span>
        </button>
        <div v-show="expandedGroups.core" class="cg-panel__group-body">
          <CattleGlobalCard
            v-for="card in coreCards"
            :key="card.key"
            :config="card"
            :status="statusMap[card.key] ?? null"
            :ddd-status="isDDDMode ? (dddStatusMap[card.key] ?? null) : null"
            :is-ddd-mode="isDDDMode"
            @start="onStart"
            @stop="onStop"
            @clear-logs="onClearLogs"
          />
        </div>
      </div>

      <!-- 气候数据更新 -->
      <div class="cg-panel__group">
        <button class="cg-panel__group-header" @click="toggleGroup('climate')">
          <svg
            class="cg-panel__chevron"
            :class="{ 'is-open': expandedGroups.climate }"
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.5"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <polyline points="9 18 15 12 9 6" />
          </svg>
          <span class="cg-panel__group-title">🌦️ 气候数据更新</span>
          <span class="cg-panel__group-count">{{ climateCards.length }} 脚本</span>
        </button>
        <div v-show="expandedGroups.climate" class="cg-panel__group-body">
          <CattleGlobalCard
            v-for="card in climateCards"
            :key="card.key"
            :config="card"
            :status="statusMap[card.key] ?? null"
            :ddd-status="isDDDMode ? (dddStatusMap[card.key] ?? null) : null"
            :is-ddd-mode="isDDDMode"
            @start="onStart"
            @stop="onStop"
            @clear-logs="onClearLogs"
          />
        </div>
      </div>

      <!-- 批量导入 -->
      <div class="cg-panel__group">
        <button class="cg-panel__group-header" @click="toggleGroup('import')">
          <svg
            class="cg-panel__chevron"
            :class="{ 'is-open': expandedGroups.import }"
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.5"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <polyline points="9 18 15 12 9 6" />
          </svg>
          <span class="cg-panel__group-title">📦 批量导入</span>
          <span class="cg-panel__group-count">{{ importCards.length }} 脚本</span>
        </button>
        <div v-show="expandedGroups.import" class="cg-panel__group-body">
          <CattleGlobalCard
            v-for="card in importCards"
            :key="card.key"
            :config="card"
            :status="statusMap[card.key] ?? null"
            :ddd-status="isDDDMode ? (dddStatusMap[card.key] ?? null) : null"
            :is-ddd-mode="isDDDMode"
            @start="onStart"
            @stop="onStop"
            @clear-logs="onClearLogs"
          />
        </div>
      </div>

      <!-- 海运运价 -->
      <div class="cg-panel__group">
        <button class="cg-panel__group-header" @click="toggleGroup('shipping')">
          <svg
            class="cg-panel__chevron"
            :class="{ 'is-open': expandedGroups.shipping }"
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="2.5"
            stroke-linecap="round"
            stroke-linejoin="round"
          >
            <polyline points="9 18 15 12 9 6" />
          </svg>
          <span class="cg-panel__group-title">🚢 海运运价数据</span>
          <span class="cg-panel__group-count">{{ shippingCards.length }} 脚本</span>
        </button>
        <div v-show="expandedGroups.shipping" class="cg-panel__group-body">
          <CattleGlobalCard
            v-for="card in shippingCards"
            :key="card.key"
            :config="card"
            :status="statusMap[card.key] ?? null"
            :ddd-status="isDDDMode ? (dddStatusMap[card.key] ?? null) : null"
            :is-ddd-mode="isDDDMode"
            @start="onStart"
            @stop="onStop"
            @clear-logs="onClearLogs"
          />
        </div>
      </div>
    </div>

    <!-- 不可达源 -->
    <div v-if="unreachableSources.length > 0" class="cg-panel__unreachable">
      <div class="cg-panel__unreachable-header">
        <span class="cg-panel__unreachable-title">🚫 不可达数据源</span>
        <span class="cg-panel__unreachable-count">{{ unreachableSources.length }} 个</span>
      </div>
      <div class="cg-panel__unreachable-list">
        <div v-for="src in unreachableSources" :key="src.key" class="cg-panel__unreachable-item">
          <span class="cg-panel__unreachable-name">{{ src.displayName }}</span>
          <span class="cg-panel__unreachable-reason">{{ src.reason }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
  import { ElMessage } from '@/utils/element'
  import {
    getCattleGlobalAllStatus,
    CATTLE_GLOBAL_CARDS,
    CATTLE_GLOBAL_UNREACHABLE,
    isCGDDDMode,
    fetchCGDDDSources,
    startCGDDDFetchAll,
    type CattleGlobalStatus,
    type CGDDDSourceStatus
  } from '@/api/system/crawler-manage'
  import { CRAWLER_POLL_INTERVAL_MS } from '@/composables/useCrawlerPolling'
  import CattleGlobalCard from './components/CattleGlobalCard.vue'

  defineOptions({ name: 'CattleGlobalPanel' })

  // ── Feature Flag ──
  const isDDDMode = ref(isCGDDDMode())

  // ── WebSocket 连接状态 ──
  // 当任一 CG 脚本的 WebSocket 处于 OPEN 状态时设为 true，
  // 此时跳过轮询以避免双重更新机制。由外部（CrawlerManager）按需设置。
  const wsConnected = ref(false)

  // ── DDD 模式状态 ──
  const dddStatusMap = ref<Record<string, CGDDDSourceStatus>>({})
  const dddPolling = ref(false)
  let dddPollTimer: ReturnType<typeof setInterval> | null = null

  async function fetchDDDStatus() {
    try {
      const result = await fetchCGDDDSources()
      if (result.success && result.data) {
        const map: Record<string, CGDDDSourceStatus> = {}
        for (const src of result.data) {
          map[src.source] = src
        }
        dddStatusMap.value = map
      }
    } catch {
      // 静默失败，保留旧数据
    }
  }

  function startDDDPolling() {
    dddPolling.value = true
    fetchDDDStatus()
    dddPollTimer = setInterval(() => {
      // WebSocket 已连接时跳过轮询，避免双重机制
      if (wsConnected.value) return
      fetchDDDStatus()
    }, CRAWLER_POLL_INTERVAL_MS)
  }

  function stopDDDPolling() {
    dddPolling.value = false
    if (dddPollTimer) {
      clearInterval(dddPollTimer)
      dddPollTimer = null
    }
  }

  // ── 旧模式状态 ──
  const coreCards = computed(() =>
    CATTLE_GLOBAL_CARDS.filter((c) => c.group === 'core').sort((a, b) => a.order - b.order)
  )
  const climateCards = computed(() =>
    CATTLE_GLOBAL_CARDS.filter((c) => c.group === 'climate').sort((a, b) => a.order - b.order)
  )
  const importCards = computed(() =>
    CATTLE_GLOBAL_CARDS.filter((c) => c.group === 'import').sort((a, b) => a.order - b.order)
  )
  const shippingCards = computed(() =>
    CATTLE_GLOBAL_CARDS.filter((c) => c.group === 'shipping').sort((a, b) => a.order - b.order)
  )
  const unreachableSources = CATTLE_GLOBAL_UNREACHABLE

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

  // ── 旧模式状态 ──
  const statusMap = ref<Record<string, CattleGlobalStatus>>({})
  const polling = ref(false)
  let pollTimer: ReturnType<typeof setInterval> | null = null

  async function fetchStatus() {
    try {
      statusMap.value = await getCattleGlobalAllStatus()
    } catch {
      // 静默失败，保留旧数据
    }
  }

  function startPolling() {
    polling.value = true
    fetchStatus()
    pollTimer = setInterval(() => {
      // WebSocket 已连接时跳过轮询，避免双重机制
      if (wsConnected.value) return
      fetchStatus()
    }, CRAWLER_POLL_INTERVAL_MS)
  }

  function stopPolling() {
    polling.value = false
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  onMounted(() => {
    if (isDDDMode.value) {
      startDDDPolling()
    } else {
      startPolling()
    }
  })

  onUnmounted(() => {
    if (isDDDMode.value) {
      stopDDDPolling()
    } else {
      stopPolling()
    }
  })

  // ── 一键采集全部 ──
  const fetchAllLoading = ref(false)

  async function handleFetchAll() {
    if (fetchAllLoading.value) return

    fetchAllLoading.value = true
    try {
      const result = await startCGDDDFetchAll()
      if (result.success) {
        if (result.failed > 0) {
          ElMessage.warning(
            `采集完成：${result.succeeded}/${result.total} 成功，${result.failed} 失败`
          )
        } else {
          ElMessage.success(`采集完成：${result.succeeded}/${result.total} 成功`)
        }
      } else {
        ElMessage.error(result.error || '采集失败')
      }
      // 采集完成后刷新 DDD 状态
      if (isDDDMode.value) {
        await fetchDDDStatus()
      } else {
        await fetchStatus()
      }
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '网络错误，请稍后重试'
      ElMessage.error(msg)
    } finally {
      fetchAllLoading.value = false
    }
  }

  // ── 事件处理 ──
  function onStart(key: string) {
    // 立即刷新状态
    fetchStatus()
  }

  function onStop(key: string) {
    fetchStatus()
  }

  function onClearLogs(key: string) {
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

  /* ── 分组 ── */
  .cg-panel__groups {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .cg-panel__group {
    overflow: hidden;
    background: var(--art-bg-panel, rgb(255 255 255 / 2%));
    border: 1px solid var(--art-border, rgb(255 255 255 / 6%));
    border-radius: var(--radius-lg);
  }

  .cg-panel__group-header {
    display: flex;
    gap: 8px;
    align-items: center;
    width: 100%;
    padding: 10px 14px;
    color: var(--text-primary);
    cursor: pointer;
    background: transparent;
    border: none;
    transition: background 0.15s;

    &:hover {
      background: var(--art-bg-elevated, rgb(255 255 255 / 3%));
    }
  }

  .cg-panel__chevron {
    flex-shrink: 0;
    color: var(--text-muted);
    transition: transform 0.2s ease;

    &.is-open {
      transform: rotate(90deg);
    }
  }

  .cg-panel__group-title {
    flex: 1;
    font-size: 13px;
    font-weight: 600;
    text-align: left;
  }

  .cg-panel__group-count {
    padding: 2px 8px;
    font-size: 11px;
    color: var(--text-muted);
    background: var(--art-bg-elevated, rgb(255 255 255 / 5%));
    border-radius: 999px;
  }

  .cg-panel__group-body {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 4px 10px 10px;
  }

  /* ── 不可达源 ── */
  .cg-panel__unreachable {
    padding: 12px 14px;
    background: color-mix(in srgb, var(--text-muted) 3%, transparent);
    border: 1px solid color-mix(in srgb, var(--text-muted) 12%, transparent);
    border-radius: var(--radius-lg);
  }

  .cg-panel__unreachable-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 8px;
  }

  .cg-panel__unreachable-title {
    font-size: 12px;
    font-weight: 600;
    color: var(--text-muted);
  }

  .cg-panel__unreachable-count {
    font-size: 10px;
    color: var(--text-muted);
  }

  .cg-panel__unreachable-list {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  .cg-panel__unreachable-item {
    display: flex;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    padding: 6px 10px;
    background: var(--art-bg-panel, rgb(255 255 255 / 2%));
    border-radius: 6px;
  }

  .cg-panel__unreachable-name {
    font-size: 12px;
    color: var(--text-secondary);
  }

  .cg-panel__unreachable-reason {
    font-size: 11px;
    color: var(--text-muted);
    text-align: right;
  }
</style>
