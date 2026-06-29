import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import { getMarketPrices, type MarketPriceRecord } from '@/api/market/market-price'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'

export interface MergedRecord {
  dataSource: string
  supplyType: string
  origin: string
  part: string
  factoryCode: string
  price: number
  date: string
}

export interface PartSpreadItem {
  date: string
  [factoryCode: string]: number | string // price or date
}

// 部位名称归一化 (复用)
const PART_NORMALIZE_MAP: [RegExp, string][] = [
  [/牛脖肉|脖肉/, '脖肉'],
  [/牛霖|牛霖\s*97vl/i, '牛霖'],
  [/后腱/, '后腱'],
  [/上脑/, '上脑'],
  [/精修小米龙|小米龙\s*97vl|小米龙/i, '小米龙'],
  [/嫩肩肉|嫩肩/, '嫩肩'],
  [/精修大米龙|大米龙\s*97vl|大米龙/i, '大米龙'],
  [/西冷/, '西冷'],
  [/肩胛肉|肩肉\/背肩|背肩|肩胛/, '肩胛肉'],
  [/眼肉芯|眼肉\/眼肉心|眼肉/, '眼肉'],
  [/牛前后\s*90vl|牛前\/牛后\s*90vl|牛前后/i, '牛前后'],
  [/去盖针扒|去盖臀肉/, '去盖针扒']
]

function normalizePart(raw: string): string {
  if (!raw) return raw
  const trimmed = raw.trim()
  for (const [regex, standard] of PART_NORMALIZE_MAP) {
    if (regex.test(trimmed)) return standard
  }
  return trimmed
}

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
  const dataSources = ref<string[]>([])
  const origins = ref<string[]>([])
  const part = ref<string>('') // 单选

  // 所有可选值
  const allDataSources = ref<string[]>([])
  const allOrigins = ref<string[]>([])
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
          factoryCode: String(r.factory_code ?? '').trim() || '随机', // 空值处理为随机
          price: Number(r.price ?? 0),
          date: extractDate(String(r.date ?? ''))
        }))
        .filter((r) => r.date && r.price > 0)

      allRecords.value = records

      // 提取可选项
      const dataSourceSet = new Set<string>()
      const originSet = new Set<string>()
      const partSet = new Set<string>()

      try {
        const { getMarketPriceDistinct } = await import('@/api/market/market-price')
        const distinctRes = await getMarketPriceDistinct()
        if (distinctRes) {
          if (distinctRes.data_source)
            distinctRes.data_source.forEach((ds) => {
              if (ds) dataSourceSet.add(ds)
            })
          if (distinctRes.origin)
            distinctRes.origin.forEach((o) => {
              if (o) originSet.add(o)
            })
        }
      } catch (err) {
        console.warn('Failed to fetch distinct data sources:', err)
      }

      for (const r of records) {
        if (r.dataSource) dataSourceSet.add(r.dataSource)
        if (r.origin) originSet.add(r.origin)
        if (r.part) partSet.add(r.part)
      }

      allDataSources.value = Array.from(dataSourceSet).sort()
      allOrigins.value = Array.from(originSet).sort()
      allParts.value = Array.from(partSet).sort()

      // 设置默认值
      if (!part.value || !allParts.value.includes(part.value)) {
        part.value =
          allParts.value.find((p) => PART_NORMALIZE_MAP.some(([re]) => re.test(p))) ??
          allParts.value[0] ??
          ''
      }
      if (!origins.value.length || !origins.value.every((o) => allOrigins.value.includes(o))) {
        const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
        if (defaultOrigin) origins.value = [defaultOrigin]
      }
      if (
        !dataSources.value.length ||
        !dataSources.value.every((d) => allDataSources.value.includes(d))
      ) {
        const defaultSources = allDataSources.value.filter(
          (s) => s === '牧集数据' || s === '必孚数据'
        )
        dataSources.value = defaultSources.length > 0 ? defaultSources : []
      }
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      loading.value = false
    }
  }

  const filteredRecords = computed<MergedRecord[]>(() => {
    return allRecords.value.filter((r) => {
      if (dataSources.value.length && !dataSources.value.includes(r.dataSource)) return false
      if (origins.value.length && !origins.value.includes(r.origin)) return false
      if (part.value && r.part !== part.value) return false
      return true
    })
  })

  const chartData = computed<PartSpreadItem[]>(() => {
    const records = filteredRecords.value
    if (!records.length) {
      activeFactoryCodes.value = []
      return []
    }

    // 1. 收集所有出现的日期和厂号
    const dateSet = new Set<string>()
    const factorySet = new Set<string>()

    // 临时存储：{ date: { factoryCode: [price1, price2] } }
    const tempMap = new Map<string, Map<string, number[]>>()

    for (const r of records) {
      dateSet.add(r.date)
      factorySet.add(r.factoryCode)

      if (!tempMap.has(r.date)) tempMap.set(r.date, new Map())
      const dateMap = tempMap.get(r.date)!

      if (!dateMap.has(r.factoryCode)) dateMap.set(r.factoryCode, [])
      dateMap.get(r.factoryCode)!.push(r.price)
    }

    const sortedDates = Array.from(dateSet).sort()
    const factories = Array.from(factorySet).sort()
    activeFactoryCodes.value = factories

    // 2. 计算每天每个厂号的均值
    const dailyAverages = new Map<string, Map<string, number>>()
    for (const [date, dateMap] of tempMap.entries()) {
      const avgMap = new Map<string, number>()
      for (const [fc, prices] of dateMap.entries()) {
        const sum = prices.reduce((a, b) => a + b, 0)
        avgMap.set(fc, Number((sum / prices.length / 1000).toFixed(2))) // 转换为元/公斤
      }
      dailyAverages.set(date, avgMap)
    }

    // 3. 组装结果并进行前向填充 (Forward Fill)
    const result: PartSpreadItem[] = []
    const lastSeenPrices = new Map<string, number>()

    for (const date of sortedDates) {
      const item: PartSpreadItem = { date }
      const avgMap = dailyAverages.get(date)

      for (const fc of factories) {
        if (avgMap && avgMap.has(fc)) {
          const price = avgMap.get(fc)!
          item[fc] = price
          lastSeenPrices.set(fc, price) // 更新最后看到的价格
        } else if (lastSeenPrices.has(fc)) {
          // 前向填充
          item[fc] = lastSeenPrices.get(fc)!
        }
      }
      result.push(item)
    }

    return result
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
    allParts,
    dataSources,
    origins,
    part,
    activeFactoryCodes,
    chartData,
    fetchAllRecords
  }
}
