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

dayjs.extend(isoWeek)

// ==================== 类型 ====================

export interface MergedRecord {
  /** 数据来源 */
  dataSource: string
  /** 供货类型 */
  supplyType: string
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

/**
 * 同产地、同供货类型下，以下变体视为同一部位，统一为标准名
 * 映射表：原始名包含关键词 → 统一标准名
 */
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

// ==================== Composable ====================

export function useBeefImportKline() {
  // 状态
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // 筛选状态（多选）
  const dataSources = ref<string[]>([])
  const supplyTypes = ref<string[]>([])
  const origins = ref<string[]>([])
  const parts = ref<string[]>([])
  const factoryCodes = ref<string[]>([])

  // 粒度
  const granularity = ref<Granularity>('day')

  // 所有可选值
  const allDataSources = ref<string[]>([])
  const allSupplyTypes = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allParts = ref<string[]>([])
  const allFactoryCodes = ref<string[]>([])

  // ==================== 数据拉取 ====================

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

      const res = await getMarketPrices(params)

      if (!res || !res.data) {
        throw new Error('获取综合价格数据失败')
      }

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
            // 继续加载其他页，尽量展示已有数据
          }
        }
      }

      // 过滤掉猪产品、羊产品等，只保留牛产品相关
      const records = allData
        .filter((r: MarketPriceRecord) => {
          const cat = String(r.product_category ?? '')
          return cat === '牛产品' || !cat || cat.includes('牛')
        })
        .map((r: MarketPriceRecord) => ({
          dataSource: String(r.data_source ?? ''),
          supplyType: String(r.supply_type ?? ''),
          origin: String(r.origin ?? ''),
          part: normalizePart(String(r.product_name ?? '')),
          factoryCode: String(r.factory_code ?? ''),
          price: Number(r.price ?? 0),
          date: extractDate(String(r.date ?? '')),
          updatedAt: String(r.created_at ?? r.date ?? '')
        }))

      const merged = mergeRecords(records)
      allRecords.value = merged

      // 提取可选项
      const dataSourceSet = new Set<string>()
      const supplySet = new Set<string>()
      const originSet = new Set<string>()
      const partSet = new Set<string>()
      const factoryCodeSet = new Set<string>()

      // 如果当前数据中没有包含所有可能的数据源，尝试从 distinct 接口获取
      try {
        const { getMarketPriceDistinct } = await import('@/api/market/market-price')
        const distinctRes = await getMarketPriceDistinct()
        if (distinctRes) {
          if (distinctRes.data_source) {
            distinctRes.data_source.forEach((ds) => {
              if (ds) dataSourceSet.add(ds)
            })
          }
          if (distinctRes.supply_type) {
            distinctRes.supply_type.forEach((st) => {
              if (st) supplySet.add(st)
            })
          }
          if (distinctRes.origin) {
            distinctRes.origin.forEach((o) => {
              if (o) originSet.add(o)
            })
          }
          if (distinctRes.factory_code) {
            distinctRes.factory_code.forEach((fc) => {
              if (fc) factoryCodeSet.add(fc)
            })
          }
        }
      } catch (err) {
        console.warn('Failed to fetch distinct data sources:', err)
      }

      for (const r of merged) {
        if (r.dataSource) dataSourceSet.add(r.dataSource)
        if (r.supplyType) supplySet.add(r.supplyType)
        if (r.origin) originSet.add(r.origin)
        if (r.part) partSet.add(r.part)
        if (r.factoryCode) factoryCodeSet.add(r.factoryCode)
      }

      allDataSources.value = Array.from(dataSourceSet).sort()
      allSupplyTypes.value = Array.from(supplySet).sort()
      allOrigins.value = Array.from(originSet).sort()
      allParts.value = Array.from(partSet).sort()
      allFactoryCodes.value = Array.from(factoryCodeSet).sort()

      // 设置默认筛选值：部位默认选中第一个匹配归一化规则的部位
      if (!parts.value.length || !parts.value.every((p) => allParts.value.includes(p))) {
        const defaultPart =
          allParts.value.find((p) => PART_NORMALIZE_MAP.some(([re]) => re.test(p))) ??
          allParts.value[0] ??
          ''
        parts.value = defaultPart ? [defaultPart] : []
      }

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

      // 数据来源默认选中牧集数据和必孚数据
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

      // 厂号默认全选（空数组代表全选）
      factoryCodes.value = []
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

  const filteredRecords = computed<MergedRecord[]>(() => {
    return allRecords.value.filter((r) => {
      if (dataSources.value.length && !dataSources.value.includes(r.dataSource)) return false
      if (supplyTypes.value.length && !supplyTypes.value.includes(r.supplyType)) return false
      if (origins.value.length && !origins.value.includes(r.origin)) return false
      if (parts.value.length && !parts.value.includes(r.part)) return false
      if (factoryCodes.value.length && !factoryCodes.value.includes(r.factoryCode)) return false
      return true
    })
  })

  // 筛选联动重置 (多选模式下，为了避免选项为空，直接返回所有选项，不进行级联过滤)
  const availableOrigins = computed(() => allOrigins.value)
  const availableParts = computed(() => allParts.value)

  function setSupplyTypes(val: string[]) {
    supplyTypes.value = val
  }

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
    allSupplyTypes,
    allOrigins,
    allParts,
    allFactoryCodes,
    availableOrigins,
    availableParts,
    dataSources,
    supplyTypes,
    origins,
    parts,
    factoryCodes,
    setDataSources,
    setSupplyTypes,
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
