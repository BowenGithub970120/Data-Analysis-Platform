import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { normalizePartName as normalizePart, extractOptions } from './usePartNameMap'
import { applyForwardFill, type ForwardFillInput } from './useForwardFill'

/** 图表标题常量 */
export const SAME_FACTORY_PART_CHART_TITLE = '同厂号部位图'

export interface MergedRecord {
  dataSource: string
  origin: string
  supplyType: string
  feedingMode: string
  part: string
  factoryCode: string
  price: number
  date: string
}

export interface SameFactoryPartItem {
  date: string
  [partName: string]: number | string // price or date
}

function extractDate(raw: string): string {
  if (!raw) return ''
  const d = dayjs(raw)
  if (d.isValid()) return d.format('YYYY-MM-DD')
  const m = raw.match(/(\d{4})-?(\d{2})-?(\d{2})/)
  if (m) return `${m[1]}-${m[2]}-${m[3]}`
  return ''
}

export function useSameFactoryPart() {
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // 筛选状态
  //   数据来源(多选) → 产地(多选) → 供货类型(多选) → 饲养方式(多选) → 厂号(单选)
  const dataSources = ref<string[]>([])
  const origins = ref<string[]>([])
  const supplyTypes = ref<string[]>([])
  const feedingModes = ref<string[]>([])
  const factoryCode = ref<string>('') // 单选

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
      const pageSize = 10000
      const params: Record<string, unknown> = { page: 1, pageSize, productCategory: '牛产品' }
      if (startDate) params.startDate = startDate
      if (endDate) params.endDate = endDate

      const res = await getMarketPrices(params)
      if (currentSeq !== fetchSeq) return // 请求已过期，忽略结果
      if (!res || !res.data) throw new Error('获取综合价格数据失败')

      const allData = res.data || []
      const totalCount = res.total || 0
      const totalPages = Math.ceil(totalCount / pageSize)

      if (totalPages > 1) {
        for (let page = 2; page <= totalPages; page++) {
          if (currentSeq !== fetchSeq) return // 请求已过期，忽略结果
          try {
            const result = await getMarketPrices({ ...params, page })
            if (result && result.data) {
              for (const item of result.data) {
                allData.push(item)
              }
            }
          } catch (err) {
            console.warn(`Failed to fetch page ${page}:`, err)
          }
        }
      }

      const records: MergedRecord[] = (allData as MarketPriceRecord[])
        .filter((r: MarketPriceRecord) => {
          const cat = String(r.product_category ?? '')
          return cat === '牛产品' || !cat || cat.includes('牛')
        })
        .map((r: MarketPriceRecord) => ({
          dataSource: String(r.data_source ?? ''),
          origin: String(r.origin ?? ''),
          supplyType: String(r.supply_type ?? ''),
          feedingMode: String(r.feeding_mode ?? '').trim() || '未标注',
          part: normalizePart(String(r.product_name ?? '')),
          factoryCode: String(r.factory_code ?? '').trim() || '随机',
          price: Number(r.price ?? 0),
          date: extractDate(String(r.date ?? ''))
        }))
        .filter((r) => r.date && r.price > 0)

      if (currentSeq !== fetchSeq) return // 请求已过期，忽略结果
      allRecords.value = records

      allDataSources.value = extractOptions(records, 'dataSource')
      allOrigins.value = extractOptions(records, 'origin')
      allSupplyTypes.value = extractOptions(records, 'supplyType')
      allFeedingModes.value = extractOptions(records, 'feedingMode')
      allFactoryCodes.value = extractOptions(records, 'factoryCode')

      // 设置默认值
      if (
        !dataSources.value.length ||
        !dataSources.value.every((d) => allDataSources.value.includes(d))
      ) {
        const defaultSources = allDataSources.value.filter(
          (s) => s === '牧集数据' || s === '必孚数据'
        )
        dataSources.value = defaultSources.length > 0 ? defaultSources : []
      }
      if (!origins.value.length || !origins.value.every((o) => allOrigins.value.includes(o))) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origins.value = [defaultOrigin]
      }
      if (
        !feedingModes.value.length ||
        !feedingModes.value.every((f) => allFeedingModes.value.includes(f))
      ) {
        feedingModes.value = [] // 默认不选，显示全部
      }
      // 厂号：让用户从级联后的下拉里挑，初始不预选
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

  /** 按当前"数据来源"过滤后的记录 */
  const recordsByDataSource = computed<MergedRecord[]>(() => {
    if (!dataSources.value.length) return allRecords.value
    return allRecords.value.filter((r) => dataSources.value.includes(r.dataSource))
  })

  /** 产地下拉：按"数据来源"过滤 */
  const availableOrigins = computed(() => extractOptions(recordsByDataSource.value, 'origin'))

  /** 按"数据来源 + 产地"过滤后的记录 */
  const recordsByDataSourceAndOrigin = computed<MergedRecord[]>(() => {
    const ds = recordsByDataSource.value
    if (!origins.value.length) return ds
    return ds.filter((r) => origins.value.includes(r.origin))
  })

  /** 供货类型下拉：按"数据来源 + 产地"过滤 */
  const availableSupplyTypes = computed(() =>
    extractOptions(recordsByDataSourceAndOrigin.value, 'supplyType')
  )

  /** 按"数据来源 + 产地 + 供货类型"过滤后的记录 */
  const recordsByDataSourceOriginSupply = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceAndOrigin.value
    if (!supplyTypes.value.length) return base
    return base.filter((r) => supplyTypes.value.includes(r.supplyType))
  })

  /** 饲养方式下拉：按"数据来源 + 产地 + 供货类型"过滤 */
  const availableFeedingModes = computed(() =>
    extractOptions(recordsByDataSourceOriginSupply.value, 'feedingMode')
  )

  /** 按"数据来源 + 产地 + 供货类型 + 饲养方式"过滤后的记录 */
  const recordsByDataSourceOriginSupplyFeeding = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceOriginSupply.value
    if (!feedingModes.value.length) return base
    return base.filter((r) => feedingModes.value.includes(r.feedingMode))
  })

  /** 厂号下拉：按"数据来源 + 产地 + 供货类型 + 饲养方式"过滤 */
  const availableFactoryCodes = computed(() =>
    extractOptions(recordsByDataSourceOriginSupplyFeeding.value, 'factoryCode')
  )

  /** 最终筛选记录：再按厂号过滤 */
  const filteredRecords = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceOriginSupplyFeeding.value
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
