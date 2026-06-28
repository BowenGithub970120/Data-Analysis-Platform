import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'

export interface SetPartConfig {
  part: string
  factoryCodes: string[]
  weight: number // 0-100
}

export interface SetConfig {
  id: string
  name: string
  matchKeywords: string[]
  parts: SetPartConfig[]
}

export const DEFAULT_SET_CONFIGS: SetConfig[] = [
  {
    id: '8',
    name: '八件套',
    matchKeywords: ['八件套', '8件套'],
    parts: [
      { part: '保乐肩', factoryCodes: ['SIF42'], weight: 5.94 },
      { part: '上脑心', factoryCodes: ['SIF42'], weight: 10.96 },
      { part: '脖肉', factoryCodes: ['SIF42'], weight: 19.56 },
      { part: '嫩肩肉', factoryCodes: ['SIF42'], weight: 16.13 },
      { part: '胸部肋条', factoryCodes: ['SIF42'], weight: 24.88 },
      { part: '前腱', factoryCodes: ['SIF42'], weight: 7.63 },
      { part: '板腱', factoryCodes: ['SIF42'], weight: 11.08 },
      { part: '胸肉', factoryCodes: ['SIF42'], weight: 3.82 }
    ]
  },
  {
    id: '7',
    name: '七件套',
    matchKeywords: ['七件套', '7件套'],
    parts: [
      { part: '嫩肩肉', factoryCodes: ['SIF42'], weight: 4.16 },
      { part: '板腱', factoryCodes: ['SIF42'], weight: 18.66 },
      { part: '肩胛', factoryCodes: ['SIF42'], weight: 21.29 },
      { part: '胸肉', factoryCodes: ['SIF42'], weight: 31.55 },
      { part: '保乐肩', factoryCodes: ['SIF42'], weight: 3.32 },
      { part: '前腱', factoryCodes: ['SIF42'], weight: 11.89 },
      { part: '脖肉', factoryCodes: ['SIF42'], weight: 9.13 }
    ]
  },
  {
    id: '6',
    name: '六件套',
    matchKeywords: ['六件套', '6件套'],
    parts: [
      { part: '肩胛', factoryCodes: ['SIF42'], weight: 8.15 },
      { part: '胸肉', factoryCodes: ['SIF42'], weight: 16.01 },
      { part: '保乐肩', factoryCodes: ['SIF42'], weight: 21.36 },
      { part: '前腱', factoryCodes: ['SIF42'], weight: 34.71 },
      { part: '脖肉', factoryCodes: ['SIF42'], weight: 10.7 },
      { part: '嫩肩肉', factoryCodes: ['SIF42'], weight: 9.07 }
    ]
  },
  {
    id: '5',
    name: '五件套',
    matchKeywords: ['五件套', '5件套'],
    parts: [
      { part: '肩胛', factoryCodes: ['SIF42'], weight: 31.19 },
      { part: '胸肉', factoryCodes: ['SIF42'], weight: 10.39 },
      { part: '保乐肩', factoryCodes: ['SIF42'], weight: 18.37 },
      { part: '前腱', factoryCodes: ['SIF42'], weight: 25.93 },
      { part: '脖肉', factoryCodes: ['SIF42'], weight: 14.12 }
    ]
  }
]

export interface ArbitrageChartData {
  date: string
  setPrice: number | null
  synthPrice: number | null
  spread: number | null
  isSetFilled: boolean
  isSynthFilled: boolean
}

export function useBeefSetArbitrage() {
  const loading = ref(false)
  const error = ref<string | null>(null)
  // 使用 shallowRef 避免 Vue 对大量数据进行深度代理，极大提升性能
  const allRecords = shallowRef<any[]>([])

  // 共用筛选状态
  const savedDataSources = localStorage.getItem('beefSetArbitrageDataSources')
  const dataSources = ref<string[]>(savedDataSources ? JSON.parse(savedDataSources) : [])

  const savedSupplyTypes = localStorage.getItem('beefSetArbitrageSupplyTypes')
  const supplyTypes = ref<string[]>(savedSupplyTypes ? JSON.parse(savedSupplyTypes) : [])

  const savedOrigins = localStorage.getItem('beefSetArbitrageOrigins')
  const origins = ref<string[]>(savedOrigins ? JSON.parse(savedOrigins) : [])

  // 单独筛选状态
  const savedSetFactoryCodes = localStorage.getItem('beefSetArbitrageSetFactoryCodes')
  const setFactoryCodes = ref<string[]>(
    savedSetFactoryCodes ? JSON.parse(savedSetFactoryCodes) : []
  )

  const savedSetParts = localStorage.getItem('beefSetArbitrageSetParts')
  const setParts = ref<string[]>(savedSetParts ? JSON.parse(savedSetParts) : [])

  // 件套配置状态
  const savedConfigs = localStorage.getItem('beefSetArbitrageConfigs')
  const initialConfigs = savedConfigs
    ? JSON.parse(savedConfigs)
    : JSON.parse(JSON.stringify(DEFAULT_SET_CONFIGS))
  const setConfigs = ref<SetConfig[]>(initialConfigs)

  const savedActiveSetId = localStorage.getItem('beefSetArbitrageActiveSetId')
  const activeSetId = ref<string>(savedActiveSetId || '8')

  // 所有可选值
  const allDataSources = ref<string[]>([])
  const allSupplyTypes = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allFactoryCodes = ref<string[]>([])
  const allParts = ref<string[]>([]) // 用于配置弹窗中选择部位

  const cpiStore = useMacroAnalysisStore()

  function extractDate(raw: string): string {
    if (!raw) return ''
    const d = dayjs(raw)
    if (d.isValid()) return d.format('YYYY-MM-DD')
    const m = raw.match(/(\d{4})-?(\d{2})-?(\d{2})/)
    if (m) return `${m[1]}-${m[2]}-${m[3]}`
    return ''
  }

  async function fetchAllRecords(startDate?: string, endDate?: string) {
    loading.value = true
    error.value = null

    try {
      const pageSize = 50000
      const params: Record<string, unknown> = { page: 1, pageSize }
      if (startDate) params.startDate = startDate
      if (endDate) params.endDate = endDate
      params.productCategory = '牛产品'

      const res = await getMarketPrices(params)
      if (!res || !res.data) throw new Error('获取综合价格数据失败')

      let allData = res.data || []
      const totalCount = res.total || 0
      const totalPages = Math.ceil(totalCount / pageSize)

      if (totalPages > 1) {
        const remainingPages = Array.from({ length: totalPages - 1 }, (_, i) => i + 2)
        const results = await Promise.all(
          remainingPages.map((page) => getMarketPrices({ ...params, page }))
        )
        for (const result of results) {
          if (result && result.data) {
            allData = allData.concat(result.data)
          }
        }
      }

      const records = allData
        .filter((r: MarketPriceRecord) => {
          const cat = String(r.product_category ?? '')
          return cat === '牛产品'
        })
        .map((r: MarketPriceRecord) => ({
          dataSource: String(r.data_source ?? ''),
          supplyType: String(r.supply_type ?? ''),
          origin: String(r.origin ?? ''),
          part: String(r.product_name ?? '').trim(), // 不做归一化，保留原始名称用于匹配件套和散件
          factoryCode: String(r.factory_code ?? ''),
          price: Number(r.price ?? 0),
          date: extractDate(String(r.date ?? ''))
        }))
        .filter((r) => r.date && r.price && r.price > 0)

      allRecords.value = records

      // 提取可选项
      const dataSourceSet = new Set<string>()
      const supplySet = new Set<string>()
      const originSet = new Set<string>()
      const factoryCodeSet = new Set<string>()
      const partSet = new Set<string>()

      for (const r of records) {
        if (r.dataSource) dataSourceSet.add(r.dataSource)
        if (r.supplyType) supplySet.add(r.supplyType)
        if (r.origin) originSet.add(r.origin)
        if (r.factoryCode) factoryCodeSet.add(r.factoryCode)
        if (r.part) partSet.add(r.part)
      }

      allDataSources.value = Array.from(dataSourceSet).sort()
      allSupplyTypes.value = Array.from(supplySet).sort()
      allOrigins.value = Array.from(originSet).sort()
      allFactoryCodes.value = Array.from(factoryCodeSet).sort()
      allParts.value = Array.from(partSet).sort()

      // 尝试从 distinct 接口获取更全的选项
      try {
        const { getMarketPriceDistinct } = await import('@/api/market/market-price')
        const distinctRes = await getMarketPriceDistinct()
        if (distinctRes) {
          if (distinctRes.data_source) {
            distinctRes.data_source.forEach((ds) => {
              if (ds) dataSourceSet.add(ds)
            })
            allDataSources.value = Array.from(dataSourceSet).sort()
          }
          // 注意：distinct 接口返回的是所有产品的部位，这里不再合并，
          // 而是完全依赖前面从过滤后的 records 中提取的 partSet，
          // 这样就能保证 allParts 里只有牛产品的部位。
        }
      } catch (err) {
        console.warn('Failed to fetch distinct data sources:', err)
      }

      // 设置默认筛选值
      if (
        !supplyTypes.value.length ||
        !supplyTypes.value.every((s) => allSupplyTypes.value.includes(s))
      ) {
        const defaultSupply = allSupplyTypes.value.find((s) => s.includes('现货'))
        if (defaultSupply) supplyTypes.value = [defaultSupply]
      }

      if (!origins.value.length || !origins.value.every((o) => allOrigins.value.includes(o))) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origins.value = [defaultOrigin]
      }

      if (
        !setFactoryCodes.value.length ||
        !setFactoryCodes.value.every((f) => allFactoryCodes.value.includes(f))
      ) {
        const defaultFactory = allFactoryCodes.value.find((f) => f === 'SIF42')
        if (defaultFactory) setFactoryCodes.value = [defaultFactory]
      }

      if (!setParts.value.length || !setParts.value.every((p) => allParts.value.includes(p))) {
        const defaultPart = allParts.value.find((p) => p.includes('牛前八件套'))
        if (defaultPart) setParts.value = [defaultPart]
      }

      if (!dataSources.value.every((d) => allDataSources.value.includes(d))) {
        dataSources.value = []
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  // 共用筛选后的数据
  const sharedFilteredRecords = computed(() => {
    const dsSet = new Set(dataSources.value)
    const stSet = new Set(supplyTypes.value)
    const orSet = new Set(origins.value)

    return allRecords.value.filter((r) => {
      if (dsSet.size > 0 && !dsSet.has(r.dataSource)) return false
      if (stSet.size > 0 && !stSet.has(r.supplyType)) return false
      if (orSet.size > 0 && !orSet.has(r.origin)) return false
      return true
    })
  })

  // 依据共用筛选后剩余的结果，提取厂号和部位（相互依赖）
  const availableSetFactoryCodes = computed(() => {
    const set = new Set<string>()
    const spCodes = setParts.value.length > 0 ? new Set(setParts.value) : null
    for (const r of sharedFilteredRecords.value) {
      if (spCodes && !spCodes.has(r.part)) continue
      if (r.factoryCode) set.add(r.factoryCode)
    }
    return Array.from(set).sort()
  })

  const availableSetParts = computed(() => {
    const set = new Set<string>()
    const sfCodes = setFactoryCodes.value.length > 0 ? new Set(setFactoryCodes.value) : null
    for (const r of sharedFilteredRecords.value) {
      if (sfCodes && !sfCodes.has(r.factoryCode)) continue
      if (r.part) set.add(r.part)
    }
    return Array.from(set).sort()
  })

  const chartData = computed<ArbitrageChartData[]>(() => {
    const records = sharedFilteredRecords.value
    if (!records.length) return []

    const activeConfig = setConfigs.value.find((c) => c.id === activeSetId.value)
    if (!activeConfig) return []

    // 预处理配置，避免在循环中重复读取响应式数据和执行低效操作
    const matchKeywords = activeConfig.matchKeywords
    const partsConfig = activeConfig.parts.map((p) => ({
      part: p.part,
      factoryCodes: p.factoryCodes && p.factoryCodes.length > 0 ? new Set(p.factoryCodes) : null
    }))
    const sfCodes = setFactoryCodes.value.length > 0 ? new Set(setFactoryCodes.value) : null
    const spCodes = setParts.value.length > 0 ? new Set(setParts.value) : null

    // 按日期分组
    const dateMap = new Map<string, { setPrices: number[]; partPrices: Record<string, number[]> }>()

    for (const r of records) {
      if (!dateMap.has(r.date)) {
        dateMap.set(r.date, { setPrices: [], partPrices: {} })
      }
      const dayData = dateMap.get(r.date)!

      // 检查是否是件套成品
      let isSet = false
      for (let i = 0; i < matchKeywords.length; i++) {
        if (r.part.includes(matchKeywords[i])) {
          isSet = true
          break
        }
      }

      if (isSet) {
        const matchFactory = !sfCodes || sfCodes.has(r.factoryCode)
        const matchPart = !spCodes || spCodes.has(r.part)
        if (matchFactory && matchPart) {
          dayData.setPrices.push(r.price)
        }
      }

      // 检查是否是散件
      for (let i = 0; i < partsConfig.length; i++) {
        const pConfig = partsConfig[i]
        if (r.part.includes(pConfig.part)) {
          const matchFactory = !pConfig.factoryCodes || pConfig.factoryCodes.has(r.factoryCode)
          if (matchFactory) {
            if (!dayData.partPrices[pConfig.part]) {
              dayData.partPrices[pConfig.part] = []
            }
            dayData.partPrices[pConfig.part].push(r.price)
          }
        }
      }
    }

    const sortedDates = Array.from(dateMap.keys()).sort()
    const result: ArbitrageChartData[] = []

    // 用于前向填充散件价格
    const lastKnownPartPrices: Record<string, number> = {}
    let lastKnownSetPrice: number | null = null

    for (const date of sortedDates) {
      const dayData = dateMap.get(date)!

      // 计算件套成品均价
      let setPrice: number | null = null
      let isSetFilled = false
      if (dayData.setPrices.length > 0) {
        const sum = dayData.setPrices.reduce((a, b) => a + b, 0)
        setPrice = Number((sum / dayData.setPrices.length / 1000).toFixed(2)) // 转换为元/公斤
        lastKnownSetPrice = setPrice
      } else if (lastKnownSetPrice !== null) {
        setPrice = lastKnownSetPrice
        isSetFilled = true
      }

      // 计算散件合成价格
      let synthPrice: number | null = null
      let allPartsAvailable = true
      let currentSynthSum = 0
      let isSynthFilled = false

      for (const pConfig of activeConfig.parts) {
        const prices = dayData.partPrices[pConfig.part]
        let partAvgPrice: number | null = null

        if (prices && prices.length > 0) {
          const sum = prices.reduce((a, b) => a + b, 0)
          partAvgPrice = sum / prices.length
          lastKnownPartPrices[pConfig.part] = partAvgPrice // 更新最新已知价格
        } else if (lastKnownPartPrices[pConfig.part] !== undefined) {
          partAvgPrice = lastKnownPartPrices[pConfig.part] // 使用前向填充
          isSynthFilled = true
        } else {
          allPartsAvailable = false // 缺失某个部位且没有历史数据
          break
        }

        if (partAvgPrice !== null) {
          currentSynthSum += partAvgPrice * (pConfig.weight / 100)
        }
      }

      if (allPartsAvailable && activeConfig.parts.length > 0) {
        synthPrice = Number((currentSynthSum / 1000).toFixed(2)) // 转换为元/公斤
      }

      let spread: number | null = null
      if (setPrice !== null && synthPrice !== null) {
        spread = Number((synthPrice - setPrice).toFixed(2))
      }

      // 只有当至少有一个价格存在时才加入图表
      if (setPrice !== null || synthPrice !== null) {
        result.push({ date, setPrice, synthPrice, spread, isSetFilled, isSynthFilled })
      }
    }

    return result
  })

  // 计算统计数据
  const latestSpread = computed(() => {
    if (!chartData.value.length) return 0
    // 从后往前找，直到找到一个 spread 不为 null 的数据点
    for (let i = chartData.value.length - 1; i >= 0; i--) {
      const item = chartData.value[i]
      if (item.spread !== null) {
        return item.spread
      }
    }
    return 0
  })

  const avgSpread = computed(() => {
    const validData = chartData.value.filter((d) => d.spread !== null)
    if (!validData.length) return 0
    const sum = validData.reduce((acc, d) => acc + d.spread!, 0)
    return sum / validData.length
  })

  const avgSpreadRate = computed(() => {
    const validData = chartData.value.filter(
      (d) => d.setPrice !== null && d.synthPrice !== null && d.setPrice > 0
    )
    if (!validData.length) return 0
    const sum = validData.reduce((acc, d) => acc + (d.synthPrice! - d.setPrice!) / d.setPrice!, 0)
    return (sum / validData.length) * 100
  })

  const spreadQuantile = computed(() => {
    const validSpreads = chartData.value.map((d) => d.spread).filter((s) => s !== null) as number[]
    if (validSpreads.length === 0) return 0
    const latest = latestSpread.value
    const lowerCount = validSpreads.filter((s) => s < latest).length
    return (lowerCount / validSpreads.length) * 100
  })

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

  // 监听筛选条件变化并持久化
  watch(
    dataSources,
    (val) => localStorage.setItem('beefSetArbitrageDataSources', JSON.stringify(val)),
    { deep: true }
  )
  watch(
    supplyTypes,
    (val) => localStorage.setItem('beefSetArbitrageSupplyTypes', JSON.stringify(val)),
    { deep: true }
  )
  watch(origins, (val) => localStorage.setItem('beefSetArbitrageOrigins', JSON.stringify(val)), {
    deep: true
  })
  watch(
    setFactoryCodes,
    (val) => localStorage.setItem('beefSetArbitrageSetFactoryCodes', JSON.stringify(val)),
    { deep: true }
  )
  watch(setParts, (val) => localStorage.setItem('beefSetArbitrageSetParts', JSON.stringify(val)), {
    deep: true
  })
  watch(activeSetId, (val) => localStorage.setItem('beefSetArbitrageActiveSetId', val))

  return {
    loading,
    error,
    allDataSources,
    allSupplyTypes,
    allOrigins,
    allFactoryCodes,
    allParts,
    dataSources,
    supplyTypes,
    origins,
    setFactoryCodes,
    setParts,
    availableSetFactoryCodes,
    availableSetParts,
    sharedFilteredRecords,
    setConfigs,
    activeSetId,
    chartData,
    latestSpread,
    avgSpread,
    avgSpreadRate,
    spreadQuantile,
    fetchAllRecords
  }
}
