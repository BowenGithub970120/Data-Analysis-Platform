import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import { normalizePartName, extractOptions } from './usePartNameMap'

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
    matchKeywords: ['牛前八件套'],
    parts: [
      { part: '保乐肩', factoryCodes: [], weight: 5.94 },
      { part: '上脑心', factoryCodes: [], weight: 10.96 },
      { part: '脖肉', factoryCodes: [], weight: 19.56 },
      { part: '嫩肩肉', factoryCodes: [], weight: 16.13 },
      { part: '胸部肋条', factoryCodes: [], weight: 24.88 },
      { part: '前腱', factoryCodes: [], weight: 7.63 },
      { part: '板腱', factoryCodes: [], weight: 11.08 },
      { part: '胸肉', factoryCodes: [], weight: 3.82 }
    ]
  },
  {
    id: '7',
    name: '七件套',
    matchKeywords: ['牛前七件套'],
    parts: [
      { part: '嫩肩肉', factoryCodes: [], weight: 4.16 },
      { part: '板腱', factoryCodes: [], weight: 18.66 },
      { part: '肩胛', factoryCodes: [], weight: 21.29 },
      { part: '胸肉', factoryCodes: [], weight: 31.55 },
      { part: '保乐肩', factoryCodes: [], weight: 3.32 },
      { part: '前腱', factoryCodes: [], weight: 11.89 },
      { part: '脖肉', factoryCodes: [], weight: 9.13 }
    ]
  },
  {
    id: '6',
    name: '六件套',
    matchKeywords: ['牛前六件套'],
    parts: [
      { part: '肩胛', factoryCodes: [], weight: 8.15 },
      { part: '胸肉', factoryCodes: [], weight: 16.01 },
      { part: '保乐肩', factoryCodes: [], weight: 21.36 },
      { part: '前腱', factoryCodes: [], weight: 34.71 },
      { part: '脖肉', factoryCodes: [], weight: 10.7 },
      { part: '嫩肩肉', factoryCodes: [], weight: 9.07 }
    ]
  },
  {
    id: '5',
    name: '五件套',
    matchKeywords: ['牛前五件套'],
    parts: [
      { part: '肩胛', factoryCodes: [], weight: 31.19 },
      { part: '胸肉', factoryCodes: [], weight: 10.39 },
      { part: '保乐肩', factoryCodes: [], weight: 18.37 },
      { part: '前腱', factoryCodes: [], weight: 25.93 },
      { part: '脖肉', factoryCodes: [], weight: 14.12 }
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
  const rawConfigs: SetConfig[] = savedConfigs
    ? JSON.parse(savedConfigs)
    : JSON.parse(JSON.stringify(DEFAULT_SET_CONFIGS))
  // 所有配置（默认或 localStorage）统一归一化 matchKeywords + parts.part
  // 同时迁移旧版硬编码 factoryCodes: ['SIF42'] → []（匹配所有厂号）
  const initialConfigs = rawConfigs.map((c: SetConfig) => ({
    ...c,
    matchKeywords: c.matchKeywords.map((k: string) => normalizePartName(k)),
    parts: c.parts.map((p) => ({
      ...p,
      part: normalizePartName(p.part),
      factoryCodes:
        p.factoryCodes.length === 1 && p.factoryCodes[0] === 'SIF42' ? [] : p.factoryCodes
    }))
  }))
  const setConfigs = ref<SetConfig[]>(initialConfigs)

  const savedActiveSetId = localStorage.getItem('beefSetArbitrageActiveSetId')
  const activeSetId = ref<string>(savedActiveSetId || '8')

  // 所有可选值
  const allDataSources = ref<string[]>([])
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
      const pageSize = 10000
      const params: Record<string, unknown> = { page: 1, pageSize }
      if (startDate) params.startDate = startDate
      if (endDate) params.endDate = endDate
      params.productCategory = '牛产品'

      const res = await getMarketPrices(params)
      if (!res || !res.data) throw new Error('获取综合价格数据失败')

      const allData = res.data || []
      const totalCount = res.total || 0
      const totalPages = Math.ceil(totalCount / pageSize)

      if (totalPages > 1) {
        // 改为顺序请求，避免并发请求过多导致后端超时或数据库锁定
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

      const records = allData
        .filter((r: MarketPriceRecord) => {
          const cat = String(r.product_category ?? '')
          const supply = String(r.supply_type ?? '')
          return cat === '牛产品' && supply === '现货'
        })
        .map((r: MarketPriceRecord) => ({
          dataSource: String(r.data_source ?? ''),
          origin: String(r.origin ?? ''),
          // 品名归一化：使用统一映射表（见 ./usePartNameMap.ts）
          part: normalizePartName(String(r.product_name ?? '')),
          factoryCode: String(r.factory_code ?? ''),
          price: Number(r.price ?? 0),
          date: extractDate(String(r.date ?? ''))
        }))
        .filter((r) => r.date && r.price && r.price > 0)

      allRecords.value = records

      // 提取可选项 — 仅基于已过滤的牛产品 records
      allDataSources.value = extractOptions(records, 'dataSource')
      allOrigins.value = extractOptions(records, 'origin')
      allFactoryCodes.value = extractOptions(records, 'factoryCode')
      allParts.value = extractOptions(records, 'part')

      // 设置默认筛选值：dataSources 默选牧集+必孚，origins 默选巴西
      // —— 部位和厂号由用户从级联下拉里挑，不预选（避免选了全量里独有的值）
      if (
        !dataSources.value.length ||
        !dataSources.value.every((d) => allDataSources.value.includes(d))
      ) {
        const defaultSources = allDataSources.value.filter(
          (s) => s === '牧集数据' || s === '必孚数据'
        )
        if (defaultSources.length > 0) {
          dataSources.value = defaultSources
        } else {
          dataSources.value = []
        }
      }

      if (!origins.value.length || !origins.value.every((o) => allOrigins.value.includes(o))) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origins.value = [defaultOrigin]
      }

      // 部位：若已选项不在新全量里，清空让用户重选
      if (!setParts.value.every((p) => allParts.value.includes(p))) {
        setParts.value = []
      }
      // 厂号：若已选项不在新全量里，清空
      if (!setFactoryCodes.value.every((f) => allFactoryCodes.value.includes(f))) {
        setFactoryCodes.value = []
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  // 共用筛选后的数据
  // ==================== 筛选（级联） ====================

  /**
   * 按当前"数据来源"过滤后的记录
   * —— 产地 / 部位 / 厂号 三个下拉的级联源头
   */
  const recordsByDataSource = computed<any[]>(() => {
    if (!dataSources.value.length) return allRecords.value
    return allRecords.value.filter((r) => dataSources.value.includes(r.dataSource))
  })

  /**
   * 产地下拉：按"数据来源"过滤
   */
  const availableOrigins = computed(() => extractOptions(recordsByDataSource.value, 'origin'))

  /**
   * 按"数据来源 + 产地"过滤后的记录
   * —— 部位下拉的源头
   */
  const recordsByDataSourceAndOrigin = computed<any[]>(() => {
    const ds = recordsByDataSource.value
    if (!origins.value.length) return ds
    return ds.filter((r) => origins.value.includes(r.origin))
  })

  /**
   * 部位下拉：按"数据来源 + 产地"过滤
   * —— 部位影响厂号
   */
  const availableSetParts = computed(() =>
    extractOptions(recordsByDataSourceAndOrigin.value, 'part')
  )

  /**
   * 按"数据来源 + 产地 + 部位"过滤后的记录
   * —— 厂号下拉的源头
   */
  const recordsByAllPartLevel = computed<any[]>(() => {
    const dso = recordsByDataSourceAndOrigin.value
    if (!setParts.value.length) return dso
    return dso.filter((r) => setParts.value.includes(r.part))
  })

  /**
   * 厂号下拉：按"数据来源 + 产地 + 部位"过滤
   */
  const availableSetFactoryCodes = computed(() =>
    extractOptions(recordsByAllPartLevel.value, 'factoryCode')
  )

  /**
   * 共用筛选后剩余的记录（应用数据来源、产地、部位、厂号四级）
   * —— chartData 的源头
   */
  const sharedFilteredRecords = computed<any[]>(() => {
    const base = recordsByAllPartLevel.value
    if (!setFactoryCodes.value.length) return base
    return base.filter((r) => setFactoryCodes.value.includes(r.factoryCode))
  })

  const chartData = computed<ArbitrageChartData[]>(() => {
    // 件套成品：受 setParts + setFactoryCodes 筛选控制
    const setRecords = sharedFilteredRecords.value
    // 散件合成：仅受 dataSource + origin 筛选，不受 setParts/setFactoryCodes 影响
    // 散件的厂号由配置中每个部位自己的 factoryCodes 控制
    const synthRecords = recordsByDataSourceAndOrigin.value
    if (!setRecords.length && !synthRecords.length) return []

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

    // 第一遍：处理件套成品价格（受 setParts/setFactoryCodes 筛选）
    for (const r of setRecords) {
      if (!dateMap.has(r.date)) {
        dateMap.set(r.date, { setPrices: [], partPrices: {} })
      }
      const dayData = dateMap.get(r.date)!

      // 检查是否是件套成品
      let isSet = false
      for (let i = 0; i < matchKeywords.length; i++) {
        if (r.part === matchKeywords[i]) {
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
    }

    // 第二遍：处理散件合成价格（不受 setParts/setFactoryCodes 筛选）
    for (const r of synthRecords) {
      if (!dateMap.has(r.date)) {
        dateMap.set(r.date, { setPrices: [], partPrices: {} })
      }
      const dayData = dateMap.get(r.date)!

      // 检查是否是散件
      for (let i = 0; i < partsConfig.length; i++) {
        const pConfig = partsConfig[i]
        if (r.part === pConfig.part) {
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
    fetchAllRecords()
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
    availableOrigins,
    allFactoryCodes,
    allParts,
    dataSources,
    origins,
    setFactoryCodes,
    setParts,
    availableSetFactoryCodes,
    availableSetParts,
    recordsByDataSourceAndOrigin,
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
