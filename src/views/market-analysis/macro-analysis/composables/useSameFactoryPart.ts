import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { useMarketPricesStore } from '@/store/modules/market-prices/main'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { type MarketPriceRecord } from '@/api/market/market-price'
import { type MergedRecord, extractOptions, toMergedRecords } from './beef/merged-record'
import { applyForwardFill, type ForwardFillInput } from './useForwardFill'
import { BEEF_ALLOWED_DATA_SOURCES } from './beef/data-sources'

/** 图表标题常量 */
export const SAME_FACTORY_PART_CHART_TITLE = '同厂号部位图'

export function useSameFactoryPart() {
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // 筛选状态
  //   数据来源(多选) → 产地(多选) → 供货类型(多选) → 饲养方式(多选) → 厂号(单选)
  // 数据来源已固定为牧集数据、必孚数据
  const dataSources = ref<string[]>([...BEEF_ALLOWED_DATA_SOURCES])
  const origins = ref<string[]>([])
  const supplyTypes = ref<string[]>(['现货'])
  const feedingModes = ref<string[]>(['草饲'])
  const factoryCode = ref<string>('SIF42') // 单选，默认预选以控制加载量

  // 所有可选值
  const allDataSources = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allSupplyTypes = ref<string[]>([])
  const allFeedingModes = ref<string[]>([])
  const allFactoryCodes = ref<string[]>([])

  // 动态提取的部位列表（用于图例和表格列）
  const activeParts = ref<string[]>([])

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
      allFactoryCodes.value = extractOptions(records, 'factoryCode')

      if (!origins.value.length || !origins.value.every((o) => allOrigins.value.includes(o))) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origins.value = [defaultOrigin]
      }
      if (
        !feedingModes.value.length ||
        !feedingModes.value.every((f) => allFeedingModes.value.includes(f))
      ) {
        feedingModes.value = ['草饲']
      }
      if (factoryCode.value && !allFactoryCodes.value.includes(factoryCode.value)) {
        factoryCode.value = ''
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  // ==================== 筛选（级联） ====================
  // 新链：数据来源 → 供货类型 → 饲养方式 → 产地 → 厂号

  /** 按当前"数据来源"过滤后的记录 */
  const recordsByDataSource = computed<MergedRecord[]>(() => {
    if (!dataSources.value.length) return allRecords.value
    return allRecords.value.filter((r) => dataSources.value.includes(r.dataSource))
  })

  /** 供货类型下拉：按"数据来源"过滤 */
  const availableSupplyTypes = computed(() =>
    extractOptions(recordsByDataSource.value, 'supplyType')
  )

  /** 按"数据来源 + 供货类型"过滤后的记录 */
  const recordsByDataSourceAndSupplyType = computed<MergedRecord[]>(() => {
    const ds = recordsByDataSource.value
    if (!supplyTypes.value.length) return ds
    return ds.filter((r) => supplyTypes.value.includes(r.supplyType ?? ''))
  })

  /** 饲养方式下拉：按"数据来源 + 供货类型"过滤 */
  const availableFeedingModes = computed(() =>
    extractOptions(recordsByDataSourceAndSupplyType.value, 'feedingMode')
  )

  /** 按"数据来源 + 供货类型 + 饲养方式"过滤后的记录 */
  const recordsByDataSourceSupplyTypeFeeding = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceAndSupplyType.value
    if (!feedingModes.value.length) return base
    return base.filter((r) => feedingModes.value.includes(r.feedingMode ?? ''))
  })

  /** 产地下拉：按"数据来源 + 供货类型 + 饲养方式"过滤 */
  const availableOrigins = computed(() =>
    extractOptions(recordsByDataSourceSupplyTypeFeeding.value, 'origin')
  )

  /** 按"数据来源 + 供货类型 + 饲养方式 + 产地"过滤后的记录 */
  const recordsByDataSourceSupplyTypeFeedingOrigin = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceSupplyTypeFeeding.value
    if (!origins.value.length) return base
    return base.filter((r) => origins.value.includes(r.origin))
  })

  /** 厂号下拉：按"数据来源 + 供货类型 + 饲养方式 + 产地"过滤 */
  const availableFactoryCodes = computed(() =>
    extractOptions(recordsByDataSourceSupplyTypeFeedingOrigin.value, 'factoryCode')
  )

  /** 最终筛选记录：再按厂号过滤 */
  const filteredRecords = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceSupplyTypeFeedingOrigin.value
    if (!factoryCode.value) return []
    return base.filter((r) => r.factoryCode === factoryCode.value)
  })

  const chartData = computed<SameFactoryPartItem[]>(() => {
    const records = filteredRecords.value
    if (!records.length) {
      activeParts.value = []
      return []
    }

    const inputs: ForwardFillInput[] = records.map((r) => ({
      date: r.date,
      dimension: r.part,
      price: r.price
    }))

    return applyForwardFill<SameFactoryPartItem>(inputs, activeParts)
  })

  const isFilterReady = computed(() => !!factoryCode.value)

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
    allFactoryCodes,
    availableOrigins,
    availableSupplyTypes,
    availableFeedingModes,
    availableFactoryCodes,
    dataSources,
    origins,
    supplyTypes,
    feedingModes,
    factoryCode,
    activeParts,
    chartData,
    fetchAllRecords
  }
}

/** 同厂号部位图行结构（按部位展开为列） */
export interface SameFactoryPartItem {
  date: string
  [partName: string]: number | string // price or date
}
