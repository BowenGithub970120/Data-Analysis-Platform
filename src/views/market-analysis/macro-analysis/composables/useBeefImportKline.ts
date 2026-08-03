/**
 * useBeefImportKline — 牛肉部位价格 K 线图 composable
 *
 * 数据流：
 * 1. 拉取综合价格数据全量 (market_prices.db)
 * 2. 过滤出牛产品相关数据
 * 3. 前端合并去重（同一 (供货类型, 产地, 部位, 日期) 保留最新时间戳）
 * 4. 按日期分组计算 OHLC + 中位数
 * 5. 支持 日/周/月 粒度聚合
 */

import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import isoWeek from 'dayjs/plugin/isoWeek'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { normalizePartName as normalizePart, extractOptions } from './usePartNameMap'

dayjs.extend(isoWeek)

// ==================== 类型 ====================

export interface MergedRecord {
  /** 数据来源 */
  dataSource: string
  /** 产地 */
  origin: string
  /** 部位 */
  part: string
  /** 厂号 */
  factoryCode: string
  /** 价格 */
  price: number
  /** 日期 (YYYY-MM-DD) */
  date: string
  /** 更新时间 */
  updatedAt: string
}

export interface KlineItem {
  date: string
  high: number
  low: number
  median: number
  average: number
  sourceCount: number
}

export type Granularity = 'day' | 'week' | 'month'

// ==================== 部位名称归一化 ====================
// 统一从 usePartNameMap 引入：见 ./usePartNameMap.ts
// 旧的内联 PART_NORMALIZE_MAP 与 normalizePart 函数已移除，避免多份不一致。

// ==================== Composable ====================

export function useBeefImportKline() {
  // 状态
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // 筛选状态（多选）
  // 注意：按用户最新要求，此图不显示"供货类型"下拉，固定只看现货
  // —— 移除 supplyTypes 筛选状态
  // 数据来源已固定为必孚数据、牧集数据、阿巴圭
  const dataSources = ref<string[]>(['必孚数据', '牧集数据', '阿巴圭'])
  // 默认聚焦：产地=巴西、厂号=全部（空即全部）、部位=牛前八件套
  // —— 避免页面刷新时把全产地×全部位×全厂号的汇总数据一次性渲染出来
  const origins = ref<string[]>(['巴西'])
  const factoryCodes = ref<string[]>([])
  const parts = ref<string[]>(['牛前八件套'])

  // 粒度
  const granularity = ref<Granularity>('day')

  // 所有可选值（按已过滤的牛产品 records 提取，详见 fetchAllRecords）
  const allDataSources = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allFactoryCodes = ref<string[]>([])
  const allParts = ref<string[]>([])

  // ==================== 数据拉取 ====================

  /**
   * 将原始 API 记录映射并过滤为 MergedRecord
   */
  function transformRecords(allData: MarketPriceRecord[]): MergedRecord[] {
    const records = allData
      .filter((r: MarketPriceRecord) => {
        const cat = String(r.product_category ?? '')
        const supply = String(r.supply_type ?? '')
        return (cat === '牛产品' || !cat || cat.includes('牛')) && supply === '现货'
      })
      .map((r: MarketPriceRecord) => ({
        dataSource: String(r.data_source ?? ''),
        origin: String(r.origin ?? ''),
        part: normalizePart(String(r.product_name ?? '')),
        factoryCode: String(r.factory_code ?? ''),
        price: Number(r.price ?? 0),
        date: extractDate(String(r.date ?? '')),
        updatedAt: String(r.created_at ?? r.date ?? '')
      }))
    return mergeRecords(records)
  }

  /**
   * 从已合并的 records 刷新所有下拉筛选项
   */
  function refreshFilterOptions(merged: MergedRecord[]) {
    allDataSources.value = extractOptions(merged, 'dataSource')
    allOrigins.value = extractOptions(merged, 'origin')
    allFactoryCodes.value = extractOptions(merged, 'factoryCode')
    allParts.value = extractOptions(merged, 'part')

    // 仅当已选值不在当前可选集合中时才清空（默认 巴西 / 牛前八件套 为常见值，正常保留）
    if (!origins.value.every((o) => allOrigins.value.includes(o))) {
      origins.value = []
    }
    if (!factoryCodes.value.every((f) => allFactoryCodes.value.includes(f))) {
      factoryCodes.value = []
    }
    if (!parts.value.every((p) => allParts.value.includes(p))) {
      parts.value = []
    }
  }

  async function fetchAllRecords(startDate?: string, endDate?: string) {
    loading.value = true
    error.value = null

    try {
      const pageSize = 10000
      const params: Record<string, unknown> = { page: 1, pageSize }
      if (startDate) params.startDate = startDate
      if (endDate) params.endDate = endDate

      // 明确指定只拉取牛产品数据，避免拉取过多无关数据
      params.productCategory = '牛产品'

      // ===== 第1页：首屏优先 =====
      const firstPage = await getMarketPrices(params)

      if (!firstPage || !firstPage.data) {
        throw new Error('获取综合价格数据失败')
      }

      const firstPageData: MarketPriceRecord[] = firstPage.data || []
      const totalCount = firstPage.total || 0
      const totalPages = Math.ceil(totalCount / pageSize)

      // 首屏数据立即处理，让筛选项秒出
      const firstMerged = transformRecords(firstPageData)
      allRecords.value = firstMerged
      refreshFilterOptions(firstMerged)

      // ===== 后续页：并发分页拉取 =====
      if (totalPages > 1) {
        const CONCURRENCY = 5
        // 收集后续页的原始数据，用于最终全量更新
        const subsequentData: MarketPriceRecord[] = []

        for (let batch = 2; batch <= totalPages; batch += CONCURRENCY) {
          const batchEnd = Math.min(batch + CONCURRENCY - 1, totalPages)
          const promises: Promise<{ data?: MarketPriceRecord[]; total?: number }>[] = []

          for (let page = batch; page <= batchEnd; page++) {
            promises.push(getMarketPrices({ ...params, page }))
          }

          const results = await Promise.allSettled(promises)
          for (const r of results) {
            if (r.status === 'fulfilled' && r.value?.data?.length) {
              subsequentData.push(...r.value.data)
            } else if (r.status === 'rejected') {
              console.warn('Failed to fetch a page batch:', r.reason)
            }
          }

          // 渐进渲染：每批数据追加到图表
          if (subsequentData.length) {
            const batchMerged = transformRecords(subsequentData)
            // 与首屏合并（mergeRecords 已在 transformRecords 中调用，此处直接拼接）
            const combined = [...firstMerged, ...batchMerged]
            allRecords.value = combined
          }
        }

        // 全量数据到位后刷新筛选项（后续页可能有新的产地/厂号/部位）
        const allMerged = transformRecords([...firstPageData, ...subsequentData])
        refreshFilterOptions(allMerged)
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  // ==================== 数据合并 ====================

  function extractDate(raw: string): string {
    if (!raw) return ''
    // 尝试多种格式: YYYY-MM-DD, YYYY/MM/DD, YYYYMMDD, timestamp
    const d = dayjs(raw)
    if (d.isValid()) return d.format('YYYY-MM-DD')
    // 尝试 8 位数字
    const m = raw.match(/(\d{4})-?(\d{2})-?(\d{2})/)
    if (m) return `${m[1]}-${m[2]}-${m[3]}`
    return ''
  }

  function mergeRecords(records: MergedRecord[]): MergedRecord[] {
    // 不做去重 — 同一数据源同一天同一部位会有多个价格（不同厂号），全部保留
    // 只过滤无效数据
    return records.filter((r) => r.date && r.price && r.price > 0)
  }

  // ==================== 筛选 ====================

  /**
   * 按当前"数据来源"过滤后的记录
   * —— 是产地下拉的级联源头
   */
  const recordsByDataSource = computed<MergedRecord[]>(() => {
    if (!dataSources.value.length) return allRecords.value
    return allRecords.value.filter((r) => dataSources.value.includes(r.dataSource))
  })

  /**
   * 产地下拉：按"数据来源"过滤
   * —— 产地影响厂号
   */
  const availableOrigins = computed(() => extractOptions(recordsByDataSource.value, 'origin'))

  /**
   * 按"数据来源 + 产地"过滤后的记录
   * —— 是厂号下拉的级联源头
   */
  const recordsByDataSourceAndOrigin = computed<MergedRecord[]>(() => {
    const ds = recordsByDataSource.value
    if (!origins.value.length) return ds
    return ds.filter((r) => origins.value.includes(r.origin))
  })

  /**
   * 厂号下拉：按"数据来源 + 产地"过滤
   * —— 厂号影响部位
   */
  const availableFactoryCodes = computed(() =>
    extractOptions(recordsByDataSourceAndOrigin.value, 'factoryCode')
  )

  /**
   * 按"数据来源 + 产地 + 厂号"过滤后的记录
   * —— 是部位下拉的级联源头
   */
  const recordsByDataSourceOriginAndFactory = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceAndOrigin.value
    if (!factoryCodes.value.length) return base
    return base.filter((r) => factoryCodes.value.includes(r.factoryCode))
  })

  /**
   * 部位下拉：按"数据来源 + 产地 + 厂号"过滤
   * —— 部位是最后一级
   */
  const availableParts = computed(() =>
    extractOptions(recordsByDataSourceOriginAndFactory.value, 'part')
  )

  /**
   * 最终筛选记录：在 recordsByDataSourceOriginAndFactory 基础上应用部位
   */
  const filteredRecords = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceOriginAndFactory.value
    if (!parts.value.length) return base
    return base.filter((r) => parts.value.includes(r.part))
  })

  function setOrigins(val: string[]) {
    origins.value = val
  }

  function setParts(val: string[]) {
    parts.value = val
  }

  function setDataSources(val: string[]) {
    dataSources.value = val
  }

  function setFactoryCodes(val: string[]) {
    factoryCodes.value = val
  }

  // ==================== OHLC 计算 ====================

  function median(values: number[]): number {
    if (!values.length) return 0
    const sorted = [...values].sort((a, b) => a - b)
    const mid = Math.floor(sorted.length / 2)
    if (sorted.length % 2 === 0) {
      return (sorted[mid - 1] + sorted[mid]) / 2
    }
    return sorted[mid]
  }

  function getPeriodKey(date: string, gran: Granularity): string {
    const d = dayjs(date)
    if (!d.isValid()) return date
    switch (gran) {
      case 'week':
        return d.format('YYYY-[W]WW')
      case 'month':
        return d.format('YYYY-MM')
      default:
        return d.format('YYYY-MM-DD')
    }
  }

  const klineData = computed<KlineItem[]>(() => {
    const records = filteredRecords.value
    if (!records.length) return []

    // 按日期分组 — 同一部位同一天的多个厂号价格全部保留，用于计算 high/low/median
    const grouped = new Map<string, number[]>()

    for (const r of records) {
      const periodKey = getPeriodKey(r.date, granularity.value)
      if (!grouped.has(periodKey)) {
        grouped.set(periodKey, [])
      }
      grouped.get(periodKey)!.push(r.price)
    }

    const sortedKeys = Array.from(grouped.keys()).sort()
    const result: KlineItem[] = []

    for (const key of sortedKeys) {
      const prices = grouped.get(key)!
      const sum = prices.reduce((a, b) => a + b, 0)
      // 原数据单位是"元/吨"，换算为"元/公斤"
      result.push({
        date: key,
        high: Number((Math.max(...prices) / 1000).toFixed(2)),
        low: Number((Math.min(...prices) / 1000).toFixed(2)),
        median: Number((median(prices) / 1000).toFixed(2)),
        average: Number((sum / prices.length / 1000).toFixed(2)),
        sourceCount: prices.length
      })
    }

    return result
  })

  // 三个筛选条件是否都已选择 (多选模式下，只要有数据即可，或者要求至少选一个部位等。这里放宽限制)
  const isFilterReady = computed(() => {
    return true // 允许不选，不选代表全选
  })

  // 数据更新时间
  const lastUpdatedAt = computed(() => {
    if (!allRecords.value.length) return ''
    const latest = allRecords.value.reduce(
      (a, b) => (b.updatedAt > a.updatedAt ? b : a),
      allRecords.value[0]
    )
    return latest.updatedAt
  })

  // ==================== 初始化 ====================

  const cpiStore = useMacroAnalysisStore()

  onMounted(() => {
    const start = cpiStore.displayDateStart || dayjs().subtract(1, 'year').format('YYYY-MM-DD')
    const end = cpiStore.displayDateEnd || dayjs().format('YYYY-MM-DD')
    fetchAllRecords(start, end)
  })

  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    ([start, end]) => {
      if (start && end) fetchAllRecords(start, end)
    }
  )

  return {
    loading,
    error,
    isFilterReady,
    allDataSources,
    allOrigins,
    allParts,
    allFactoryCodes,
    availableOrigins,
    availableParts,
    availableFactoryCodes,
    dataSources,
    origins,
    parts,
    factoryCodes,
    setDataSources,
    setOrigins,
    setParts,
    setFactoryCodes,
    granularity,
    setGranularity: (g: Granularity) => {
      granularity.value = g
    },
    klineData,
    filteredRecords,
    lastUpdatedAt,
    fetchAllRecords
  }
}
