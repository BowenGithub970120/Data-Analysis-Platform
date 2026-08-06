/**
 * 综合价格数据共享 Store
 *
 * 进口牛肉分析 tab 中 4 个 composable（件套套利 / K线 / 部位价差 / 同厂号部位）
 * 原本各自独立调用 getMarketPrices 做全量拉取，产生 4×32 次重复请求。
 *
 * 此 Store 提供单一数据加载点：
 * - fetchAll() 防重复请求（多 composable 并发调用只发一次）
 * - allRecords 存原始 MarketPriceRecord[]（不转换，各 composable 自行过滤映射）
 * - beefRecords / beefSpotRecords 为便捷过滤计算属性
 */
import { ref, shallowRef, computed } from 'vue'
import { defineStore } from 'pinia'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'

export const useMarketPricesStore = defineStore('market-prices', () => {
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MarketPriceRecord[]>([]) // 原始 API 数据，不做转换

  let _fetchPromise: Promise<void> | null = null

  /**
   * 拉取全量综合价格数据（防重复）
   * 分页顺序加载，pageSize=10000，避免 SQLite 并发锁定。
   */
  async function fetchAll(startDate?: string, endDate?: string) {
    if (_fetchPromise) return _fetchPromise
    loading.value = true
    error.value = null
    _fetchPromise = (async () => {
      try {
        const pageSize = 10000
        const params: Record<string, unknown> = {
          page: 1,
          pageSize,
          productCategory: '牛产品'
        }
        if (startDate) params.startDate = startDate
        if (endDate) params.endDate = endDate

        const res = await getMarketPrices(params)
        if (!res || !res.data) throw new Error('获取综合价格数据失败')

        const allData: MarketPriceRecord[] = [...res.data]
        const totalPages = Math.ceil((res.total || 0) / pageSize)

        for (let page = 2; page <= totalPages; page++) {
          try {
            const result = await getMarketPrices({ ...params, page })
            if (result?.data) allData.push(...result.data)
          } catch (err) {
            console.warn(`[marketPrices] page ${page} failed:`, err)
          }
        }

        allRecords.value = allData
      } catch (e: unknown) {
        error.value = e instanceof Error ? e.message : '数据加载失败'
      } finally {
        loading.value = false
        _fetchPromise = null
      }
    })()
    return _fetchPromise
  }

  /** 牛产品记录（product_category === '牛产品'） */
  const beefRecords = computed(() =>
    allRecords.value.filter((r) => String(r.product_category ?? '') === '牛产品')
  )

  /** 牛产品 + 现货 记录 */
  const beefSpotRecords = computed(() =>
    beefRecords.value.filter((r) => String(r.supply_type ?? '') === '现货')
  )

  return { loading, error, allRecords, beefRecords, beefSpotRecords, fetchAll }
})
