import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { useMarketPricesStore } from '@/store/modules/market-prices/main'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { type MarketPriceRecord } from '@/api/market/market-price'
import { type MergedRecord, extractOptions, toMergedRecords } from './beef/merged-record'
import { applyForwardFill, type ForwardFillInput } from './useForwardFill'
import { BEEF_ALLOWED_DATA_SOURCES } from './beef/data-sources'

export interface PartSpreadItem {
  date: string
  [factoryCode: string]: number | string // price or date
}

export function usePartSpreadArbitrage() {
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // 筛选状态
  //   数据来源(多选) → 产地(多选) → 供货类型(多选) → 饲养方式(单选) → 部位(单选)
  // 数据来源已固定为牧集数据、必孚数据
  const dataSources = ref<string[]>([...BEEF_ALLOWED_DATA_SOURCES])
  const origins = ref<string[]>([])
  const supplyTypes = ref<string[]>(['现货'])
  const feedingMode = ref<string>('草饲') // 单选：草饲/谷饲/空=全部
  const part = ref<string>('牛前八件套') // 单选，默认预选以控制加载量

  // 所有可选值
  const allDataSources = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allSupplyTypes = ref<string[]>([])
  const allFeedingModes = ref<string[]>([])
  const allParts = ref<string[]>([])

  // 动态提取的厂号列表（用于图例和表格列）
  const activeFactoryCodes = ref<string[]>([])

  async function fetchAllRecords(startDate?: string, endDate?: string) {
    loading.value = true
    error.value = null

    try {
      const store = useMarketPricesStore()
      await store.fetchAll(startDate, endDate)

      const rawData: MarketPriceRecord[] = store.allRecords
      const records: MergedRecord[] = toMergedRecords(rawData)

      allRecords.value = records

      allDataSources.value = extractOptions(records, 'dataSource').filter((s) =>
        BEEF_ALLOWED_DATA_SOURCES.includes(s)
      )
      allOrigins.value = extractOptions(records, 'origin')
      allSupplyTypes.value = extractOptions(records, 'supplyType')
      allFeedingModes.value = extractOptions(records, 'feedingMode')
      allParts.value = extractOptions(records, 'part')

      if (!origins.value.length || !origins.value.every((o) => allOrigins.value.includes(o))) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origins.value = [defaultOrigin]
      }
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
  // 新链：数据来源 → 供货类型 → 饲养方式 → 产地 → 部位

  /**
   * 按当前"数据来源"过滤后的记录
   * —— 供货类型下拉的级联源头
   */
  const recordsByDataSource = computed<MergedRecord[]>(() => {
    if (!dataSources.value.length) return allRecords.value
    return allRecords.value.filter((r) => dataSources.value.includes(r.dataSource))
  })

  /**
   * 供货类型下拉：按"数据来源"过滤
   */
  const availableSupplyTypes = computed(() =>
    extractOptions(recordsByDataSource.value, 'supplyType')
  )

  /**
   * 按"数据来源 + 供货类型"过滤后的记录
   * —— 饲养方式下拉的源头
   */
  const recordsByDataSourceAndSupplyType = computed<MergedRecord[]>(() => {
    const ds = recordsByDataSource.value
    if (!supplyTypes.value.length) return ds
    return ds.filter((r) => supplyTypes.value.includes(r.supplyType ?? ''))
  })

  /**
   * 饲养方式下拉：按"数据来源 + 供货类型"过滤
   */
  const availableFeedingModes = computed(() =>
    extractOptions(recordsByDataSourceAndSupplyType.value, 'feedingMode')
  )

  /**
   * 按"数据来源 + 供货类型 + 饲养方式"过滤后的记录
   * —— 产地下拉的源头
   */
  const recordsByDataSourceSupplyTypeFeeding = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceAndSupplyType.value
    if (!feedingMode.value) return base
    return base.filter((r) => r.feedingMode === feedingMode.value)
  })

  /**
   * 产地下拉：按"数据来源 + 供货类型 + 饲养方式"过滤
   */
  const availableOrigins = computed(() =>
    extractOptions(recordsByDataSourceSupplyTypeFeeding.value, 'origin')
  )

  /**
   * 按"数据来源 + 供货类型 + 饲养方式 + 产地"过滤后的记录
   * —— 部位下拉的源头
   */
  const recordsByDataSourceSupplyTypeFeedingOrigin = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceSupplyTypeFeeding.value
    if (!origins.value.length) return base
    return base.filter((r) => origins.value.includes(r.origin))
  })

  /**
   * 部位下拉：按"数据来源 + 供货类型 + 饲养方式 + 产地"过滤
   */
  const availableParts = computed(() =>
    extractOptions(recordsByDataSourceSupplyTypeFeedingOrigin.value, 'part')
  )

  /**
   * 最终筛选记录：再按部位过滤
   */
  const filteredRecords = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceSupplyTypeFeedingOrigin.value
    if (!part.value) return []
    return base.filter((r) => r.part === part.value)
  })

  const chartData = computed<PartSpreadItem[]>(() => {
    const records = filteredRecords.value
    if (!records.length) {
      activeFactoryCodes.value = []
      return []
    }

    const inputs: ForwardFillInput[] = records.map((r) => ({
      date: r.date,
      dimension: r.factoryCode,
      price: r.price
    }))

    return applyForwardFill<PartSpreadItem>(inputs, activeFactoryCodes)
  })

  const isFilterReady = computed(() => !!part.value)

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
    origins,
    supplyTypes,
    feedingMode,
    part,
    setPart: (p: string) => {
      part.value = p
    },
    activeFactoryCodes,
    chartData,
    fetchAllRecords
  }
}
