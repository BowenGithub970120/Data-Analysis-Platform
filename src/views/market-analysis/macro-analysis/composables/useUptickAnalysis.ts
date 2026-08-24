/**
 * 进口牛肉「每日涨跌统计」核心 composable
 *
 * 职责：
 * 1. 级联筛选链：数据来源(固定) → 供货类型(多选) → 饲养方式(多选) → 产地(单选) → 部位(单选)
 * 2. 终筛得 `filteredRecords = 产地 === origin ∧ 部位 === part`（决策 3：产地/部位均单选）
 * 3. `aggregateDailyAverage`：在 filteredRecords 内按 (factoryCode, date) 求日均价（元/公斤，不前向填充）
 * 4. `computeDailyUpticks`：逐厂号逐日 diff（对照日 = 上一有价日 prevAvailable，决策 1/2）
 * 5. 产出 `dailySummaries`（表格/卡片）与派生 `chartSource`（图表）
 *
 * 设计决策（详见设计文档第 9 节）：
 * - 涨跌基准默认 `prevAvailable`（上一有价日）
 * - 缺失日期不参与涨跌（真实日均价，不前向填充，缺口日不计入 totalCount）
 * - 金额单位 元/公斤（price/1000），忽略币种
 * - 持平阈值见 `uptick-theme.ts`（两位小数口径）
 */
import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { useMarketPricesStore } from '@/store/modules/market-prices/main'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { type MarketPriceRecord } from '@/api/market/market-price'
import { type MergedRecord, toMergedRecords, extractOptions } from './beef/merged-record'
import {
  type FactoryDailyPrice,
  type DailyUptickSummary,
  type UptickChartSource
} from './beef/uptick-types'
import { UPTICK_EPSILON } from './beef/uptick-theme'
import { BEEF_ALLOWED_DATA_SOURCES } from './beef/data-sources'

/** 图表标题常量 */
export const UPTICK_CHART_TITLE = '进口牛肉每日涨跌统计'

/** 涨跌对照模式 */
export type CompareMode = 'prevAvailable' | 'prevDay'

/** 原始价（元/吨级）→ 元/公斤 的换算除数 */
const PRICE_DIVISOR = 1000

/** 四舍五入到 2 位小数 */
function round2(n: number): number {
  return Math.round(n * 100) / 100
}

/**
 * 按 (factoryCode, date) 分组求日均价（元/公斤），不做前向填充。
 *
 * @param records 已筛选好的合并记录
 * @returns 每个厂号每日的均价列表
 */
export function aggregateDailyAverage(records: MergedRecord[]): FactoryDailyPrice[] {
  const map = new Map<string, { sum: number; count: number; factoryCode: string; date: string }>()

  for (const r of records) {
    const key = `${r.factoryCode}__${r.date}`
    const entry = map.get(key)
    if (entry) {
      entry.sum += r.price
      entry.count += 1
    } else {
      map.set(key, {
        sum: r.price,
        count: 1,
        factoryCode: r.factoryCode,
        date: r.date
      })
    }
  }

  const result: FactoryDailyPrice[] = []
  for (const e of map.values()) {
    result.push({
      factoryCode: e.factoryCode,
      date: e.date,
      avgPrice: round2(e.sum / e.count / PRICE_DIVISOR)
    })
  }
  return result
}

/**
 * 逐厂号逐日计算涨跌并汇总成每日聚合。
 *
 * 算法（决策 1/2）：
 * - 对每个厂号按日期升序，对照日取「该日期之前最近一个有均价的日期」（prevAvailable）
 *   或「上一日历日」（prevDay）。
 * - `diff = 今日均价 − 对照日均价`；round 后 > epsilon → 涨；< -epsilon → 跌；否则 → 平。
 * - 当日无价 → 该厂号当日不参与；对照日缺失（该厂号首个有价日）→ 不计入计数。
 *
 * @param factoryPrices 每个厂号每日的均价（来自 aggregateDailyAverage）
 * @param compareMode 对照模式，默认 'prevAvailable'
 * @returns 按日期升序的每日涨跌聚合
 */
export function computeDailyUpticks(
  factoryPrices: FactoryDailyPrice[],
  compareMode: CompareMode = 'prevAvailable'
): DailyUptickSummary[] {
  // 按厂号分组：factory -> (date -> avgPrice)
  const byFactory = new Map<string, Map<string, number>>()
  const dateSet = new Set<string>()

  for (const fp of factoryPrices) {
    if (!byFactory.has(fp.factoryCode)) byFactory.set(fp.factoryCode, new Map())
    byFactory.get(fp.factoryCode)!.set(fp.date, fp.avgPrice)
    dateSet.add(fp.date)
  }

  // 每个厂号的有价日期升序列表（用于 prevAvailable 回溯）
  const sortedDatesByFactory = new Map<string, string[]>()
  for (const [fac, m] of byFactory.entries()) {
    sortedDatesByFactory.set(fac, Array.from(m.keys()).sort())
  }

  const dates = Array.from(dateSet).sort()
  const summaries: DailyUptickSummary[] = []

  for (const date of dates) {
    let upCount = 0
    let downCount = 0
    let flatCount = 0

    const upEntries: Array<{ factory: string; amount: number; pct: number }> = []
    const downEntries: Array<{ factory: string; amount: number; pct: number }> = []

    for (const [fac, m] of byFactory.entries()) {
      const today = m.get(date)
      if (today === undefined) continue // 当日无价 → 不参与

      // 查找对照日均价
      let refPrice: number | undefined
      if (compareMode === 'prevDay') {
        const prevDate = dayjs(date).subtract(1, 'day').format('YYYY-MM-DD')
        refPrice = m.get(prevDate)
      } else {
        // prevAvailable：该日期之前最近一个有均价的日期
        const sorted = sortedDatesByFactory.get(fac)!
        const idx = sorted.indexOf(date)
        if (idx > 0) {
          for (let i = idx - 1; i >= 0; i--) {
            const d = sorted[i]
            if (m.has(d)) {
              refPrice = m.get(d)
              break
            }
          }
        }
      }

      if (refPrice === undefined) continue // 对照日缺失 → 不计入

      const diff = round2(today - refPrice)
      const pct = round2((diff / refPrice) * 100)

      if (diff > UPTICK_EPSILON) {
        upCount++
        upEntries.push({ factory: fac, amount: diff, pct })
      } else if (diff < -UPTICK_EPSILON) {
        downCount++
        downEntries.push({ factory: fac, amount: diff, pct })
      } else {
        flatCount++
      }
    }

    const totalCount = upCount + downCount + flatCount
    const upRatio = totalCount ? upCount / totalCount : 0
    const downRatio = totalCount ? downCount / totalCount : 0
    const flatRatio = totalCount ? flatCount / totalCount : 0
    const netCount = upCount - downCount

    // 最大涨：amount 最大
    let maxUpFactory = ''
    let maxUpAmount = 0
    let maxUpPct = 0
    if (upEntries.length) {
      const top = upEntries.reduce((a, b) => (b.amount > a.amount ? b : a))
      maxUpFactory = top.factory
      maxUpAmount = top.amount
      maxUpPct = top.pct
    }

    // 最大跌：amount 最小（最负）
    let maxDownFactory = ''
    let maxDownAmount = 0
    let maxDownPct = 0
    if (downEntries.length) {
      const bottom = downEntries.reduce((a, b) => (b.amount < a.amount ? b : a))
      maxDownFactory = bottom.factory
      maxDownAmount = bottom.amount
      maxDownPct = bottom.pct
    }

    const avgUpAmount = upEntries.length
      ? round2(upEntries.reduce((s, e) => s + e.amount, 0) / upEntries.length)
      : undefined
    const avgDownAmount = downEntries.length
      ? round2(downEntries.reduce((s, e) => s + e.amount, 0) / downEntries.length)
      : undefined

    summaries.push({
      date,
      upCount,
      downCount,
      flatCount,
      totalCount,
      upRatio,
      downRatio,
      flatRatio,
      netCount,
      maxUpFactory,
      maxUpAmount,
      maxUpPct,
      maxDownFactory,
      maxDownAmount,
      maxDownPct,
      avgUpAmount,
      avgDownAmount
    })
  }

  return summaries
}

export function useUptickAnalysis() {
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // ==================== 筛选状态 ====================
  // 数据来源(固定) → 供货类型(多选) → 饲养方式(多选) → 产地(单选) → 部位(单选)
  const dataSources = ref<string[]>([...BEEF_ALLOWED_DATA_SOURCES])
  const supplyTypes = ref<string[]>(['现货']) // 多选，默认现货
  const feedingModes = ref<string[]>(['草饲']) // 多选，默认草饲
  const origin = ref<string>('') // 单选（决策 3）
  const part = ref<string>('') // 单选，默认空 → 提示「请选择部位」
  const compareMode = ref<CompareMode>('prevAvailable') // 决策 1

  // 所有可选值
  const allDataSources = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allSupplyTypes = ref<string[]>([])
  const allFeedingModes = ref<string[]>([])
  const allParts = ref<string[]>([])

  // 请求去重：记录请求序号，防止快速切换筛选项时产生重复请求
  let fetchSeq = 0

  async function fetchAllRecords(startDate?: string, endDate?: string) {
    const currentSeq = ++fetchSeq
    loading.value = true
    error.value = null

    try {
      const store = useMarketPricesStore()
      await store.fetchAll(startDate, endDate)
      if (currentSeq !== fetchSeq) return // 请求已过期，忽略结果

      const rawData: MarketPriceRecord[] = store.allRecords
      const records: MergedRecord[] = toMergedRecords(rawData)
      if (currentSeq !== fetchSeq) return // 请求已过期，忽略结果

      allRecords.value = records

      allDataSources.value = extractOptions(records, 'dataSource').filter((s) =>
        BEEF_ALLOWED_DATA_SOURCES.includes(s)
      )
      allOrigins.value = extractOptions(records, 'origin')
      allSupplyTypes.value = extractOptions(records, 'supplyType')
      allFeedingModes.value = extractOptions(records, 'feedingMode')
      allParts.value = extractOptions(records, 'part')

      // 产地默认取含「巴西」的项（决策 3），仅当尚未选择时设置
      if (!origin.value) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origin.value = defaultOrigin
      }
      // 部位若不在可选范围内则清空（需用户手动选择）
      if (part.value && !allParts.value.includes(part.value)) {
        part.value = ''
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  // ==================== 筛选（级联） ====================
  // 链：数据来源 → 供货类型 → 饲养方式 → 产地 → 部位

  /** 按当前「数据来源」过滤后的记录 */
  const recordsByDataSource = computed<MergedRecord[]>(() => {
    if (!dataSources.value.length) return allRecords.value
    return allRecords.value.filter((r) => dataSources.value.includes(r.dataSource))
  })

  /** 供货类型下拉：按「数据来源」过滤 */
  const availableSupplyTypes = computed(() =>
    extractOptions(recordsByDataSource.value, 'supplyType')
  )

  /** 按「数据来源 + 供货类型」过滤后的记录 */
  const recordsByDataSourceAndSupplyType = computed<MergedRecord[]>(() => {
    const ds = recordsByDataSource.value
    if (!supplyTypes.value.length) return ds
    return ds.filter((r) => supplyTypes.value.includes(r.supplyType ?? ''))
  })

  /** 饲养方式下拉：按「数据来源 + 供货类型」过滤 */
  const availableFeedingModes = computed(() =>
    extractOptions(recordsByDataSourceAndSupplyType.value, 'feedingMode')
  )

  /** 按「数据来源 + 供货类型 + 饲养方式」过滤后的记录 */
  const recordsByDataSourceSupplyTypeFeeding = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceAndSupplyType.value
    if (!feedingModes.value.length) return base
    return base.filter((r) => feedingModes.value.includes(r.feedingMode ?? ''))
  })

  /** 产地下拉（单选）：按「数据来源 + 供货类型 + 饲养方式」过滤 */
  const availableOrigins = computed(() =>
    extractOptions(recordsByDataSourceSupplyTypeFeeding.value, 'origin')
  )

  /** 按「数据来源 + 供货类型 + 饲养方式 + 产地」过滤后的记录 */
  const recordsByDataSourceSupplyTypeFeedingOrigin = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceSupplyTypeFeeding.value
    if (!origin.value) return base
    return base.filter((r) => r.origin === origin.value)
  })

  /** 部位下拉：按「数据来源 + 供货类型 + 饲养方式 + 产地」过滤 */
  const availableParts = computed(() =>
    extractOptions(recordsByDataSourceSupplyTypeFeedingOrigin.value, 'part')
  )

  /**
   * 最终筛选记录：产地 === origin ∧ 部位 === part（决策 3）
   * 产地或部位为空 → []
   */
  const filteredRecords = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceSupplyTypeFeedingOrigin.value
    if (!origin.value || !part.value) return []
    return base.filter((r) => r.origin === origin.value && r.part === part.value)
  })

  // ==================== 聚合 ====================

  /** 每日涨跌聚合（表格数据源） */
  const dailySummaries = computed<DailyUptickSummary[]>(() => {
    const factoryPrices = aggregateDailyAverage(filteredRecords.value)
    return computeDailyUpticks(factoryPrices, compareMode.value)
  })

  /** 图表数据源（由 dailySummaries 派生） */
  const chartSource = computed<UptickChartSource>(() => {
    const summaries = dailySummaries.value
    return {
      dates: summaries.map((s) => s.date),
      upSeries: summaries.map((s) => s.upCount),
      downSeries: summaries.map((s) => s.downCount),
      flatSeries: summaries.map((s) => s.flatCount),
      upRatioSeries: summaries.map((s) => round2(s.upRatio * 100))
    }
  })

  const isFilterReady = computed(() => !!part.value)

  // ==================== 数据加载触发 ====================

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
    allSupplyTypes,
    allFeedingModes,
    allParts,
    availableOrigins,
    availableSupplyTypes,
    availableFeedingModes,
    availableParts,
    dataSources,
    origins: origin,
    supplyTypes,
    feedingModes,
    part,
    compareMode,
    filteredRecords,
    dailySummaries,
    chartSource,
    fetchAllRecords
  }
}
