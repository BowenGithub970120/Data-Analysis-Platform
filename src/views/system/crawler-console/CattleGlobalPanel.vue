<template>
  <div class="cg-panel">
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
        <span
          v-if="isFetchAllRunning && fetchAllProgress.total > 0"
          class="cg-panel__fetch-all-progress"
        >
          {{ fetchAllProgress.completed }}/{{ fetchAllProgress.total }}
        </span>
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

    <!-- 三组折叠区域 -->
    <div class="cg-panel__groups">
      <!-- 核心数据更新 -->
      <div v-if="!isDDDMode || dddGroupedCards.core.length > 0" class="cg-panel__group">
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
          <span class="cg-panel__group-count"
            >{{ isDDDMode ? dddGroupedCards.core.length : coreCards.length }} 脚本</span
          >
        </button>
        <div v-show="expandedGroups.core" class="cg-panel__group-body">
          <template v-if="isDDDMode">
            <CattleGlobalCard
              v-for="card in dddGroupedCards.core"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="true"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
          <template v-else>
            <CattleGlobalCard
              v-for="card in coreCards"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="false"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
        </div>
      </div>

      <!-- 气候数据更新 -->
      <div v-if="!isDDDMode || dddGroupedCards.climate.length > 0" class="cg-panel__group">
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
          <span class="cg-panel__group-count"
            >{{ isDDDMode ? dddGroupedCards.climate.length : climateCards.length }} 脚本</span
          >
        </button>
        <div v-show="expandedGroups.climate" class="cg-panel__group-body">
          <template v-if="isDDDMode">
            <CattleGlobalCard
              v-for="card in dddGroupedCards.climate"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="true"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
          <template v-else>
            <CattleGlobalCard
              v-for="card in climateCards"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="false"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
        </div>
      </div>

      <!-- 批量导入 / 贸易与报告 -->
      <div v-if="!isDDDMode || dddGroupedCards.trade.length > 0" class="cg-panel__group">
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
          <span class="cg-panel__group-title">{{
            isDDDMode ? '📊 贸易与报告' : '📦 批量导入'
          }}</span>
          <span class="cg-panel__group-count"
            >{{ isDDDMode ? dddGroupedCards.trade.length : importCards.length }} 脚本</span
          >
        </button>
        <div v-show="expandedGroups.import" class="cg-panel__group-body">
          <template v-if="isDDDMode">
            <CattleGlobalCard
              v-for="card in dddGroupedCards.trade"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="true"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
          <template v-else>
            <CattleGlobalCard
              v-for="card in importCards"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="false"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
        </div>
      </div>

      <!-- 海运运价 -->
      <div v-if="!isDDDMode || dddGroupedCards.shipping.length > 0" class="cg-panel__group">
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
          <span class="cg-panel__group-count"
            >{{ isDDDMode ? dddGroupedCards.shipping.length : shippingCards.length }} 脚本</span
          >
        </button>
        <div v-show="expandedGroups.shipping" class="cg-panel__group-body">
          <template v-if="isDDDMode">
            <CattleGlobalCard
              v-for="card in dddGroupedCards.shipping"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="true"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
          <template v-else>
            <CattleGlobalCard
              v-for="card in shippingCards"
              :key="card.key"
              :config="card"
              :status="statusMap[card.key] ?? null"
              :ddd-status="dddStatusMap[card.key] ?? null"
              :is-ddd-mode="false"
              @start="onStart"
              @stop="onStop"
              @clear-logs="onClearLogs"
            />
          </template>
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
    isCGDDDMode,
    initCGDDDMode,
    fetchCGDDDSources,
    fetchShippingSources,
    startCGDDDFetchAll,
    getFetchAllStatus,
    createCGProgressWS,
    type CattleGlobalStatus,
    type CattleGlobalCardConfig,
    type CGDDDSourceStatus,
    type FetchAllStartResponse,
    type SourceProgressItem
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
        // 合并海运源状态（独立 shipping 模块，cattle-global /sources 不含）。
        // 合并后海运卡片不再显示空白「——」，而是真实的 lastFetched。
        try {
          const ship = await fetchShippingSources()
          if (ship.success && ship.data) {
            for (const s of ship.data) {
              map[s.source] = s as CGDDDSourceStatus
            }
          }
        } catch {
          // 海运模块不可达时静默，保留 cattle-global 状态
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

  // ── DDD 模式动态数据源分组 ──
  // DDD 模式下不再使用硬编码的 CATTLE_GLOBAL_CARDS，
  // 而是从后端数据源列表（dddStatusMap）动态生成卡片并按类型分组。
  //
  // 分组规则：
  //   - core:     国家数据源（按 country 识别）
  //   - climate:  气候/环境类（climate, drought, pasture_*, grain_futures, grace, us_drought 等）
  //   - trade:    贸易/报告类（comtrade, fao, wasde, fas_gats, fas_psd, wb_pink_sheet, imf_weo, ers_*）
  //   - shipping: 海运运价（shipping）

  /** 国家名称到国旗 emoji 的映射。 */
  const COUNTRY_EMOJI: Record<string, string> = {
    Argentina: '🇦🇷',
    Australia: '🇦🇺',
    Brazil: '🇧🇷',
    Canada: '🇨🇦',
    Europe: '🇪🇺',
    'New Zealand': '🇳🇿',
    Uruguay: '🇺🇾',
    UK: '🇬🇧',
    USA: '🇺🇸',
    Japan: '🇯🇵',
    Mexico: '🇲🇽',
    Paraguay: '🇵🇾',
    Korea: '🇰🇷',
    'South Africa': '🇿🇦'
  }

  /**
   * 气候/环境类数据源名称集合（DDD 模式分组用）。
   *
   * 这些是后端 _SOURCE_META 中实际存在的独立数据源，
   * 但都共享 climate 相关 collector，前端合并为一张卡片。
   * 2026-08-27 审计 #22：补全 pasture_* 系列（pasture_weather / pasture_pdsi /
   * pasture_spei / pasture_soil_moisture / pasture_weather_125），保证聚合卡触发全部子源。
   */
  const CLIMATE_SOURCES = new Set([
    'climate',
    'grain_futures',
    'grace',
    'us_drought',
    'pasture_weather',
    'pasture_pdsi',
    'pasture_spei',
    'pasture_soil_moisture',
    'pasture_weather_125'
  ])

  /**
   * 气候聚合卡的子源清单（DDD 模式）。审计 #22：
   * 点击聚合"气候"卡时一次触发全部子源（走 startCGDDDFetchAll(sourceNames)）。
   */
  const climateSubSources = computed(() => {
    const names: string[] = []
    for (const src of Object.values(dddStatusMap.value)) {
      if (getDDDGroup(src.source) === 'climate' && src.enabled) {
        names.push(src.source)
      }
    }
    return names
  })

  /** 贸易/报告类数据源名称集合（DDD 模式分组用）。 */
  const TRADE_SOURCES = new Set([
    'comtrade',
    'fao',
    'wasde',
    'fas_gats',
    'fas_psd',
    'wb_pink_sheet',
    'imf_weo',
    'ers_feed_grains',
    'ers_livestock_outlook'
  ])

  /**
   * DDD 模式下，根据数据源名称判断所属分组。
   * - shipping → 'shipping'
   * - 气候相关 → 'climate'
   * - 贸易/报告相关 → 'trade'
   * - 其他（国家数据源）→ 'core'
   */
  function getDDDGroup(sourceName: string): 'core' | 'climate' | 'trade' | 'shipping' {
    if (sourceName === 'shipping') return 'shipping'
    if (CLIMATE_SOURCES.has(sourceName)) return 'climate'
    if (TRADE_SOURCES.has(sourceName)) return 'trade'
    return 'core'
  }

  /** 国家排序优先级（越靠前越优先）。 */
  const COUNTRY_ORDER: Record<string, number> = {
    Argentina: 0,
    Brazil: 1,
    USA: 2,
    Australia: 3,
    Canada: 4,
    Europe: 5,
    'New Zealand': 6,
    Uruguay: 7,
    UK: 8,
    Japan: 9,
    Mexico: 10,
    Paraguay: 11,
    Korea: 12,
    'South Africa': 13
  }

  /**
   * DDD 模式动态数据源卡片分组。
   *
   * 从 dddStatusMap 构建 CattleGlobalCardConfig 兼容对象，
   * 按 group 分类后在各折叠区域展示。
   */
  const dddGroupedCards = computed(() => {
    const groups: Record<string, CattleGlobalCardConfig[]> = {
      core: [],
      climate: [],
      trade: [],
      shipping: []
    }

    // 气候子源聚合状态
    let climateEnabled = false
    let climateTableCount = 0
    let climateTotalRows = 0
    let climateLastFetched: string | null = null

    const sources = Object.values(dddStatusMap.value)
    for (const src of sources) {
      const group = getDDDGroup(src.source)

      if (group === 'climate') {
        // 气候子源 → 聚合为一张卡片
        if (src.enabled) climateEnabled = true
        climateTableCount += src.tableCount
        climateTotalRows += src.totalRows
        if (src.lastFetched && (!climateLastFetched || src.lastFetched > climateLastFetched)) {
          climateLastFetched = src.lastFetched
        }
        continue
      }

      const emoji = COUNTRY_EMOJI[src.country] || '🌐'
      const dbSuffix = src.source === 'shipping' ? 'shipping_freight' : src.source

      const card: CattleGlobalCardConfig = {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        key: src.source as any,
        displayName: `${emoji} ${src.country}${src.sourceType ? ' · ' + src.sourceType : ''}`,
        scriptName: src.source,
        targetDb: `cattle_${dbSuffix}.db`,
        estimatedDuration: '—',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        group: group as any,
        disabled: !src.enabled,
        badges: [],
        order: group === 'core' ? (COUNTRY_ORDER[src.country] ?? 99) : 99
      }

      groups[group].push(card)
    }

    // 合并气候卡片（如果后端返回了任何气候子源）
    if (climateTableCount > 0 || climateEnabled) {
      groups.climate.push({
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        key: 'climate' as any,
        displayName: '🌡️ 气候与环境数据',
        scriptName: 'climate',
        targetDb: 'cattle_climate.db',
        estimatedDuration: '—',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        group: 'climate' as any,
        disabled: false,
        badges: [`${climateTableCount} 表 · ${climateTotalRows.toLocaleString()} 行`],
        order: 0
      })
    }

    // 各组内排序
    for (const g of Object.keys(groups)) {
      groups[g].sort((a, b) => a.order - b.order)
    }

    return groups
  })

  /** DDD 模式下数据源卡片总数。 */
  const dddTotalCardCount = computed(() => {
    const g = dddGroupedCards.value
    return g.core.length + g.climate.length + g.trade.length + g.shipping.length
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

  onMounted(async () => {
    // P2-4: 先从后端获取运行时 DDD 模式配置
    try {
      const dddMode = await initCGDDDMode()
      isDDDMode.value = dddMode
    } catch {
      // 后端不可达，保持编译时默认值
      isDDDMode.value = isCGDDDMode()
    }

    if (isDDDMode.value) {
      startDDDPolling()
    } else {
      startPolling()
    }
  })

  onUnmounted(() => {
    // 清理 WebSocket 连接，防止组件卸载后回调触发
    if (progressWS) {
      // P1-5: 使用主动关闭避免触发自动重连
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      if (typeof (progressWS as any)._closeIntentional === 'function') {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        ;(progressWS as any)._closeIntentional()
      } else {
        progressWS.close(1000, 'Component unmount')
      }
      progressWS = null
    }
    if (fetchAllTimeout) {
      clearTimeout(fetchAllTimeout)
      fetchAllTimeout = null
    }
    if (isDDDMode.value) {
      stopDDDPolling()
    } else {
      stopPolling()
    }
  })

  // ── 一键采集全部（WebSocket 驱动，Fire-and-forget 模式）──

  const fetchAllLoading = ref(false)

  /** 单个数据源的采集进度映射（sourceName → SourceProgressItem）。 */
  const sourceProgressMap = ref<Record<string, SourceProgressItem>>({})

  /** 当前采集任务的 jobId，null 表示没有任务在运行。 */
  const fetchAllJobId = ref<string | null>(null)

  /** 采集总体进度计数。 */
  const fetchAllProgress = ref({ completed: 0, total: 0, succeeded: 0, failed: 0 })

  /** WebSocket 连接实例。 */
  let progressWS: WebSocket | null = null

  /** P1-5: 动态兜底超时配置。
   *
   * 不再硬编码 30s，而是根据采集器数量动态计算：
   *   - 基础超时: 60s（大多数采集器 30s 太短）
   *   - 每个采集器额外: 10s（大采集器如 Comtrade 需要更久）
   *   - 最小: 60s，最大: 600s (10 分钟)
   *
   * 超时后自动尝试 HTTP 轮询获取最终状态。
   *
   * 所有参数支持通过 Vite 环境变量覆盖（P1-2 外部化）：
   *   VITE_CG_FETCH_ALL_BASE_TIMEOUT_MS / _PER_SOURCE / _MIN / _MAX
   */
  const FETCH_ALL_BASE_TIMEOUT_MS =
    Number(import.meta.env.VITE_CG_FETCH_ALL_BASE_TIMEOUT_MS) || 60_000
  const FETCH_ALL_PER_SOURCE_TIMEOUT_MS =
    Number(import.meta.env.VITE_CG_FETCH_ALL_PER_SOURCE_TIMEOUT_MS) || 10_000
  const FETCH_ALL_MIN_TIMEOUT_MS =
    Number(import.meta.env.VITE_CG_FETCH_ALL_MIN_TIMEOUT_MS) || 60_000
  const FETCH_ALL_MAX_TIMEOUT_MS =
    Number(import.meta.env.VITE_CG_FETCH_ALL_MAX_TIMEOUT_MS) || 600_000

  /**
   * WS 兜底超时（毫秒），从环境变量 VITE_CG_WS_FALLBACK_TIMEOUT_MS 读取，默认 30_000。
   * 若 WS 断连或超时未收到 all_completed，自动恢复按钮。
   * 注意：当前已改用动态超时公式（FETCH_ALL_*），此常量保留供未来 WS 级别兜底使用。
   */
  const _WS_FALLBACK_TIMEOUT_MS = Number(import.meta.env.VITE_CG_WS_FALLBACK_TIMEOUT_MS) || 30_000

  /** WS 兜底定时器：若 WS 断连或超时未收到 all_completed，自动恢复按钮。 */
  let fetchAllTimeout: ReturnType<typeof setTimeout> | null = null

  /** 是否正在执行一键采集（按钮禁用条件）。 */
  const isFetchAllRunning = computed(() => fetchAllJobId.value !== null)

  /** 清除采集状态（关闭 WS、清除定时器、重置状态）。 */
  function resetFetchAllState() {
    if (fetchAllTimeout) {
      clearTimeout(fetchAllTimeout)
      fetchAllTimeout = null
    }
    if (progressWS) {
      // P1-5: 使用主动关闭避免触发自动重连
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      if (typeof (progressWS as any)._closeIntentional === 'function') {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        ;(progressWS as any)._closeIntentional()
      } else {
        progressWS.close(1000, 'Task complete')
      }
      progressWS = null
    }
    fetchAllLoading.value = false
    fetchAllJobId.value = null
  }

  async function handleFetchAll() {
    if (fetchAllLoading.value || fetchAllJobId.value) return

    fetchAllLoading.value = true
    sourceProgressMap.value = {}
    fetchAllProgress.value = { completed: 0, total: 0, succeeded: 0, failed: 0 }

    // P1-5: 动态兜底超时 — 根据采集器总数自动调整
    const sourceCount = isDDDMode.value ? dddTotalCardCount.value : CATTLE_GLOBAL_CARDS.length
    const timeoutMs = Math.min(
      Math.max(
        FETCH_ALL_BASE_TIMEOUT_MS + sourceCount * FETCH_ALL_PER_SOURCE_TIMEOUT_MS,
        FETCH_ALL_MIN_TIMEOUT_MS
      ),
      FETCH_ALL_MAX_TIMEOUT_MS
    )
    fetchAllTimeout = setTimeout(() => {
      if (fetchAllJobId.value) {
        console.warn(`[CG Panel] 采集超时（${(timeoutMs / 1000).toFixed(0)}s），自动恢复按钮`)
        // 尝试用 HTTP 轮询获取最终状态
        getFetchAllStatus(fetchAllJobId.value)
          .then((jobStatus) => {
            if (jobStatus.status === 'completed') {
              fetchAllProgress.value = {
                completed: jobStatus.completed,
                total: jobStatus.total,
                succeeded: jobStatus.succeeded,
                failed: jobStatus.failed
              }
            }
          })
          .catch(() => {
            /* 静默 */
          })
        resetFetchAllState()
      }
    }, timeoutMs)

    try {
      // 先建立 WebSocket 连接（确保不丢消息）
      progressWS = createCGProgressWS(
        // onProgress: 更新单个 source 的进度
        (msg) => {
          sourceProgressMap.value = {
            ...sourceProgressMap.value,
            [msg.sourceName]: {
              sourceName: msg.sourceName,
              status: msg.status,
              message: msg.message || '',
              timestamp: msg.timestamp || ''
            }
          }
        },
        // onAllCompleted: 全部完成
        async (msg) => {
          fetchAllProgress.value = {
            completed: msg.total,
            total: msg.total,
            succeeded: msg.succeeded,
            failed: msg.failed
          }
          // 完成提示
          if (msg.failed > 0) {
            ElMessage.warning(`采集完成：${msg.succeeded}/${msg.total} 成功，${msg.failed} 失败`)
          } else {
            ElMessage.success(`采集完成：${msg.succeeded}/${msg.total} 成功`)
          }
          // 清理 WS 和状态
          resetFetchAllState()
          // P2-1: 主动清除 Dashboard 缓存，避免用户需等 TTL 过期才能看到新数据
          try {
            const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
            useCattleGlobalStore().clearDashboardCache()
          } catch {
            // 缓存清除失败不影响主流程（如不在 Dashboard 页面时 store 可能未初始化）
          }
          // 刷新数据源列表
          if (isDDDMode.value) {
            fetchDDDStatus()
          } else {
            fetchStatus()
          }
        },
        // onError
        (event) => {
          console.error('[CG Panel] WS 错误:', event)
        },
        // onClose
        (event) => {
          if (event.code !== 1000) {
            console.warn('[CG Panel] WS 异常关闭:', event.code, event.reason)
          }
        }
      )

      // 调用 fire-and-forget API（立即返回 job_id）
      const result: FetchAllStartResponse = await startCGDDDFetchAll()
      fetchAllJobId.value = result.jobId
      fetchAllProgress.value.total = result.totalSources
      // 注意：fetchAllLoading 保持 true，由 WS 回调或超时兜底来恢复
    } catch (error: unknown) {
      console.error('[CG Panel] 一键采集全部失败:', error)
      resetFetchAllState()

      const err = error as {
        status?: number
        response?: { data?: { detail?: string } }
        message?: string
      }
      if (err?.status === 409) {
        ElMessage.warning(err?.response?.data?.detail || '已有采集任务在运行')
      } else {
        ElMessage.error('启动采集失败: ' + (err?.message || '未知错误'))
      }
    }
  }

  // ── 事件处理 ──
  async function onStart(key: string) {
    // 审计 #22：DDD 气候聚合卡（key='climate'）点击"运行" → 一次触发全部气候子源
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
      fetchDDDStatus()
      return
    }

    // 普通卡片：立即刷新状态
    if (isDDDMode.value) {
      fetchDDDStatus()
    } else {
      fetchStatus()
    }
  }

  function onStop(_key: string) {
    if (isDDDMode.value) {
      fetchDDDStatus()
    } else {
      fetchStatus()
    }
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
    flex-shrink: 0;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 500;
    color: var(--art-primary, #409eff);
    background: var(--art-bg-elevated, rgb(255 255 255 / 5%));
    border: 1px solid var(--art-border, rgb(255 255 255 / 10%));
    border-radius: 999px;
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
</style>
