/**
 * useCattleGlobalSources — Cattle Global 数据源状态与卡片分组
 *
 * 从 CattleGlobalPanel 抽出：
 *   1. DDD 模式（后端动态数据源）状态轮询 + 动态卡片分组（core/climate/trade/shipping）
 *   2. 旧模式（硬编码 CATTLE_GLOBAL_CARDS）状态轮询 + 静态分组
 * 两种模式互斥，由 isDDDMode 决定哪套状态生效。
 */

import { computed, ref } from 'vue'
import {
  getCattleGlobalAllStatus,
  CATTLE_GLOBAL_CARDS,
  isCGDDDMode,
  initCGDDDMode,
  fetchCGDDDSources,
  fetchShippingSources,
  type CattleGlobalStatus,
  type CattleGlobalCardConfig,
  type CGDDDSourceStatus
} from '@/api/system/crawler-manage'
import { CRAWLER_POLL_INTERVAL_MS } from '@/composables/useCrawlerPolling'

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

export function useCattleGlobalSources() {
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

  /**
   * 气候聚合卡的子源清单（DDD 模式）。审计 #22：
   * 点击聚合「气候」卡时一次触发全部子源（走 startCGDDDFetchAll(sourceNames)）。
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

  function startLegacyPolling() {
    polling.value = true
    fetchStatus()
    pollTimer = setInterval(() => {
      // WebSocket 已连接时跳过轮询，避免双重机制
      if (wsConnected.value) return
      fetchStatus()
    }, CRAWLER_POLL_INTERVAL_MS)
  }

  function stopLegacyPolling() {
    polling.value = false
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  /** P2-4: 从后端获取运行时 DDD 模式配置；后端不可达时保持编译时默认值 */
  async function initMode() {
    try {
      const dddMode = await initCGDDDMode()
      isDDDMode.value = dddMode
    } catch {
      isDDDMode.value = isCGDDDMode()
    }
  }

  function startPolling() {
    if (isDDDMode.value) {
      startDDDPolling()
    } else {
      startLegacyPolling()
    }
  }

  function stopPolling() {
    if (isDDDMode.value) {
      stopDDDPolling()
    } else {
      stopLegacyPolling()
    }
  }

  /** 按当前模式刷新一次状态（卡片 start/stop 后调用） */
  function refreshStatus() {
    if (isDDDMode.value) {
      fetchDDDStatus()
    } else {
      fetchStatus()
    }
  }

  return {
    isDDDMode,
    wsConnected,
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
    refreshStatus
  }
}
