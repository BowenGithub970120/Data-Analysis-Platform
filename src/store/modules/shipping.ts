/**
 * 海运运价模块 — Pinia Store
 *
 * 管理运价数据的状态，包括航线、运价、排行、统计、采集日志等。
 * 参考 cattle-global.ts 的 Composition API 风格。
 *
 * 用法：
 *   import { useShippingStore } from '@/store/modules/shipping'
 *   const store = useShippingStore()
 *   await store.loadDashboard()  // 一次性加载仪表盘所需数据
 */

import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type {
  ShippingRoute,
  ShippingPrice,
  LatestPrice,
  ShippingStats,
  CrawlLog,
  PriceQueryParams,
  RankingQueryParams
} from '@/types/shipping'
import {
  getRoutes,
  getPrices,
  getLatestPrices,
  getRanking,
  getStats,
  triggerCrawl,
  getCrawlLogs
} from '@/api/market/shipping'

export const useShippingStore = defineStore('shipping', () => {
  // ── State ───────────────────────────────────────────────────────────────

  /** 航线列表 */
  const routes = ref<ShippingRoute[]>([])

  /** 运价历史数据 */
  const prices = ref<ShippingPrice[]>([])

  /** 最新运价（KPI 卡片用） */
  const latestPrices = ref<LatestPrice[]>([])

  /** 涨跌幅排行 */
  const ranking = ref<LatestPrice[]>([])

  /** 数据概览统计 */
  const stats = ref<ShippingStats | null>(null)

  /** 采集日志 */
  const crawlLogs = ref<CrawlLog[]>([])

  /** 全局加载状态 */
  const loading = ref(false)

  /** 当前选中的数据源筛选 */
  const selectedSource = ref('')

  /** 当前选中的航线 ID 列表 */
  const selectedRouteIds = ref<number[]>([])

  // ── Getters ─────────────────────────────────────────────────────────────

  /** 按数据源分组后的航线 */
  const routesBySource = computed<Record<string, ShippingRoute[]>>(() => {
    const grouped: Record<string, ShippingRoute[]> = {}
    for (const route of routes.value) {
      const source = route.source || 'unknown'
      if (!grouped[source]) grouped[source] = []
      grouped[source].push(route)
    }
    return grouped
  })

  /** 按始发地（origin_region）分组后的航线 */
  const routesByRegion = computed<Record<string, ShippingRoute[]>>(() => {
    const grouped: Record<string, ShippingRoute[]> = {}
    for (const route of routes.value) {
      const region = route.originRegion || 'Global'
      if (!grouped[region]) grouped[region] = []
      grouped[region].push(route)
    }
    return grouped
  })

  /** 可用的数据源列表 */
  const availableSources = computed<string[]>(() => {
    return Object.keys(routesBySource.value)
  })

  /** 是否有正在加载的数据 */
  const isLoading = computed(() => loading.value)

  // ── Actions ─────────────────────────────────────────────────────────────

  /**
   * 获取航线列表
   * @param source - 可选，按数据源筛选
   */
  async function fetchRoutes(source?: string): Promise<void> {
    loading.value = true
    try {
      routes.value = await getRoutes(source)
    } catch (e: unknown) {
      console.error('[ShippingStore] fetchRoutes 失败:', e)
      routes.value = []
    } finally {
      loading.value = false
    }
  }

  /**
   * 查询运价历史数据
   * @param params - 查询参数
   */
  async function fetchPrices(params: PriceQueryParams = {}): Promise<void> {
    loading.value = true
    try {
      prices.value = await getPrices(params)
    } catch (e: unknown) {
      console.error('[ShippingStore] fetchPrices 失败:', e)
      prices.value = []
    } finally {
      loading.value = false
    }
  }

  /**
   * 获取最新运价（KPI 卡片用）
   */
  async function fetchLatestPrices(): Promise<void> {
    loading.value = true
    try {
      latestPrices.value = await getLatestPrices()
    } catch (e: unknown) {
      console.error('[ShippingStore] fetchLatestPrices 失败:', e)
      latestPrices.value = []
    } finally {
      loading.value = false
    }
  }

  /**
   * 获取涨跌幅排行
   * @param params - 排行参数
   */
  async function fetchRanking(params: RankingQueryParams = {}): Promise<void> {
    loading.value = true
    try {
      ranking.value = await getRanking(params)
    } catch (e: unknown) {
      console.error('[ShippingStore] fetchRanking 失败:', e)
      ranking.value = []
    } finally {
      loading.value = false
    }
  }

  /**
   * 获取数据概览统计
   */
  async function fetchStats(): Promise<void> {
    loading.value = true
    try {
      stats.value = await getStats()
    } catch (e: unknown) {
      console.error('[ShippingStore] fetchStats 失败:', e)
      stats.value = null
    } finally {
      loading.value = false
    }
  }

  /**
   * 手动触发数据采集
   * @param source - 数据源标识
   * @returns 采集结果
   */
  async function crawlSource(
    source: string
  ): Promise<{ recordsCount: number; status: string } | null> {
    loading.value = true
    try {
      return await triggerCrawl(source)
    } catch (e: unknown) {
      console.error('[ShippingStore] triggerCrawl 失败:', e)
      return null
    } finally {
      loading.value = false
    }
  }

  /**
   * 获取采集日志
   */
  async function fetchCrawlLogs(): Promise<void> {
    loading.value = true
    try {
      crawlLogs.value = await getCrawlLogs()
    } catch (e: unknown) {
      console.error('[ShippingStore] fetchCrawlLogs 失败:', e)
      crawlLogs.value = []
    } finally {
      loading.value = false
    }
  }

  /**
   * 一次性加载仪表盘所需的所有数据
   * 并行调用：routes + latestPrices + ranking + stats
   * 单个接口失败不影响其他接口
   */
  async function loadDashboard(): Promise<void> {
    loading.value = true
    try {
      const results = await Promise.allSettled([
        getRoutes(selectedSource.value || undefined),
        getLatestPrices(),
        getRanking({ limit: 20, sort: '-change_pct' }),
        getStats()
      ])

      const [routesResult, latestResult, rankingResult, statsResult] = results

      // 分别处理每个 Promise 的结果，失败的保持默认值
      if (routesResult.status === 'fulfilled') {
        routes.value = routesResult.value
      } else {
        console.error('[ShippingStore] loadDashboard routes 失败:', routesResult.reason)
      }

      if (latestResult.status === 'fulfilled') {
        latestPrices.value = latestResult.value
      } else {
        console.error('[ShippingStore] loadDashboard latestPrices 失败:', latestResult.reason)
      }

      if (rankingResult.status === 'fulfilled') {
        ranking.value = rankingResult.value
      } else {
        console.error('[ShippingStore] loadDashboard ranking 失败:', rankingResult.reason)
      }

      if (statsResult.status === 'fulfilled') {
        stats.value = statsResult.value
      } else {
        console.error('[ShippingStore] loadDashboard stats 失败:', statsResult.reason)
      }
    } finally {
      loading.value = false
    }
  }

  /** 重置所有状态 */
  function reset(): void {
    routes.value = []
    prices.value = []
    latestPrices.value = []
    ranking.value = []
    stats.value = null
    crawlLogs.value = []
    loading.value = false
    selectedSource.value = ''
    selectedRouteIds.value = []
  }

  return {
    // state
    routes,
    prices,
    latestPrices,
    ranking,
    stats,
    crawlLogs,
    loading,
    selectedSource,
    selectedRouteIds,

    // getters
    routesBySource,
    routesByRegion,
    availableSources,
    isLoading,

    // actions
    fetchRoutes,
    fetchPrices,
    fetchLatestPrices,
    fetchRanking,
    fetchStats,
    crawlSource,
    fetchCrawlLogs,
    loadDashboard,
    reset
  }
})
