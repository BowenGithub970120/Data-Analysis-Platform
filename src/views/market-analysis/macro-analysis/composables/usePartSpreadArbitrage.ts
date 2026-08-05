import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { normalizePartName as normalizePart, extractOptions } from './usePartNameMap'
import { applyForwardFill, type ForwardFillInput } from './useForwardFill'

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

export interface PartSpreadItem {
  date: string
  [factoryCode: string]: number | string // price or date
}

// 部位名称归一化已统一从 usePartNameMap 引入（见 ./usePartNameMap.ts）

function extractDate(raw: string): string {
  if (!raw) return ''
  const d = dayjs(raw)
  if (d.isValid()) return d.format('YYYY-MM-DD')
  const m = raw.match(/(\d{4})-?(\d{2})-?(\d{2})/)
  if (m) return `${m[1]}-${m[2]}-${m[3]}`
  return ''
}

export function usePartSpreadArbitrage() {
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // 筛选状态
  //   数据来源(多选) → 产地(多选) → 供货类型(多选) → 饲养方式(单选) → 部位(单选)
  // 数据来源已固定为必孚数据、牧集数据、阿巴圭
  const dataSources = ref<string[]>(['必孚数据', '牧集数据', '阿巴圭'])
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
      const pageSize = 10000
      const params: Record<string, unknown> = { page: 1, pageSize, productCategory: '牛产品' }
      if (startDate) params.startDate = startDate
      if (endDate) params.endDate = endDate

      const res = await getMarketPrices(params)
      if (!res || !res.data) throw new Error('获取综合价格数据失败')

      const allData = res.data || []
      const totalCount = res.total || 0
      const totalPages = Math.ceil(totalCount / pageSize)

      if (totalPages > 1) {
        for (let page = 2; page <= totalPages; page++) {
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
          feedingMode: String(r.feeding_mode ?? ''),
          part: normalizePart(String(r.product_name ?? '')),
          factoryCode: String(r.factory_code ?? '').trim() || '随机', // 空值处理为随机
          price: Number(r.price ?? 0),
          date: extractDate(String(r.date ?? ''))
        }))
        .filter((r) => r.date && r.price > 0)

      allRecords.value = records

      // 提取可选项 — 仅基于已过滤的牛产品 records，不再调用 getMarketPriceDistinct
      // （后者的 distinct-all 会混入猪/羊产品的 data_source / origin 等）
      allDataSources.value = extractOptions(records, 'dataSource')
      allOrigins.value = extractOptions(records, 'origin')
      allSupplyTypes.value = extractOptions(records, 'supplyType')
      allFeedingModes.value = extractOptions(records, 'feedingMode')
      allParts.value = extractOptions(records, 'part')

      // 数据来源固定为必孚数据、牧集数据、阿巴圭（已在初始化时设定，此处保持）
      if (!origins.value.length || !origins.value.every((o) => allOrigins.value.includes(o))) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origins.value = [defaultOrigin]
      }
      // 供货类型：默认预选"现货"，减少初始数据量
      // 饲养方式：默认预选"草饲"，减少初始数据量
      // 部位：默认预选"牛前八件套"，减少初始数据量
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
    return ds.filter((r) => supplyTypes.value.includes(r.supplyType))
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
