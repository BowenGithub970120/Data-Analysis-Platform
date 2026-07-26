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
  const dataSources = ref<string[]>([])
  const origins = ref<string[]>([])
  const supplyTypes = ref<string[]>([])
  const feedingMode = ref<string>('') // 单选：草饲/谷饲/空=全部
  const part = ref<string>('') // 单选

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
      // 供货类型：初始不预选，显示全部
      // 饲养方式：初始不预选，显示全部
      // 部位：让用户从级联后的下拉里挑，初始不预选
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

  /**
   * 按当前"数据来源"过滤后的记录
   * —— 产地 / 部位 三个下拉的级联源头
   */
  const recordsByDataSource = computed<MergedRecord[]>(() => {
    if (!dataSources.value.length) return allRecords.value
    return allRecords.value.filter((r) => dataSources.value.includes(r.dataSource))
  })

  /**
   * 产地下拉：按"数据来源"过滤
   */
  const availableOrigins = computed(() => extractOptions(recordsByDataSource.value, 'origin'))

  /**
   * 按"数据来源 + 产地"过滤后的记录
   * —— 供货类型下拉的源头
   */
  const recordsByDataSourceAndOrigin = computed<MergedRecord[]>(() => {
    const ds = recordsByDataSource.value
    if (!origins.value.length) return ds
    return ds.filter((r) => origins.value.includes(r.origin))
  })

  /**
   * 供货类型下拉：按"数据来源 + 产地"过滤
   */
  const availableSupplyTypes = computed(() =>
    extractOptions(recordsByDataSourceAndOrigin.value, 'supplyType')
  )

  /**
   * 按"数据来源 + 产地 + 供货类型"过滤后的记录
   * —— 饲养方式下拉的源头
   */
  const recordsByDataSourceOriginSupply = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceAndOrigin.value
    if (!supplyTypes.value.length) return base
    return base.filter((r) => supplyTypes.value.includes(r.supplyType))
  })

  /**
   * 饲养方式下拉：按"数据来源 + 产地 + 供货类型"过滤
   */
  const availableFeedingModes = computed(() =>
    extractOptions(recordsByDataSourceOriginSupply.value, 'feedingMode')
  )

  /**
   * 按"数据来源 + 产地 + 供货类型 + 饲养方式"过滤后的记录
   * —— 部位下拉的源头
   */
  const recordsByDataSourceOriginSupplyFeeding = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceOriginSupply.value
    if (!feedingMode.value) return base
    return base.filter((r) => r.feedingMode === feedingMode.value)
  })

  /**
   * 部位下拉：按"数据来源 + 产地 + 供货类型 + 饲养方式"过滤
   */
  const availableParts = computed(() =>
    extractOptions(recordsByDataSourceOriginSupplyFeeding.value, 'part')
  )

  /**
   * 最终筛选记录：再按部位过滤
   */
  const filteredRecords = computed<MergedRecord[]>(() => {
    const base = recordsByDataSourceOriginSupplyFeeding.value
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
