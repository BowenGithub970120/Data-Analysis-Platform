// @ts-nocheck
/**
 * useBeefImportKline — 牛肉部位价格 K 线图 composable
 *
 * 数据流：
 * 1. 并行拉取必孚数据 + 牧集数据全量
 * 2. 前端合并去重（同一 (供货类型, 产地, 部位, 日期) 保留最新时间戳）
 * 3. 按日期分组计算 OHLC + 中位数
 * 4. 支持 日/周/月 粒度聚合
 */

import { ref, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import isoWeek from 'dayjs/plugin/isoWeek'
import { getBeefoChinaProducts, type BeefoChinaProductData } from '@/api/beef/beefo-data'
import { getMooketPrices, type MooketPriceData } from '@/api/other/mooket-data'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'

dayjs.extend(isoWeek)

// ==================== 类型 ====================

export interface MergedRecord {
  /** 供货类型 */
  supplyType: string
  /** 产地 */
  origin: string
  /** 部位 */
  part: string
  /** 价格 */
  price: number
  /** 日期 (YYYY-MM-DD) */
  date: string
  /** 数据来源 */
  source: 'beefo' | 'mooket'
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
  const allRecords = ref<MergedRecord[]>([])

  // 三级筛选（默认：现货 + 巴西 + 牛八件套）
  const supplyType = ref<string>('')
  const origin = ref<string>('')
  const parts = ref<string>('')

  // 粒度
  const granularity = ref<Granularity>('day')

  // 所有可选值
  const allSupplyTypes = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allParts = ref<string[]>([])

  // ==================== 数据拉取 ====================

  async function fetchAllRecords(startDate?: string, endDate?: string) {
    loading.value = true
    error.value = null

    try {
      const mooketParams: Record<string, unknown> = { page: 1, pageSize: 50000 }
      if (startDate) mooketParams.startDate = startDate
      if (endDate) mooketParams.endDate = endDate

      const [beefoResult, mooketResult] = await Promise.all([
        getBeefoChinaProducts({ page: 1, pageSize: 50000 }),
        getMooketPrices(mooketParams)
      ])

      if (beefoResult.error) {
        /* 必孚数据拉取失败 */
      }
      if (mooketResult.error) {
        /* 牧集数据拉取失败 */
      }

      const beefoRecords = (beefoResult.data || []).map((r: BeefoChinaProductData) => ({
        supplyType: String(r.供货类型 ?? ''),
        origin: String(r.产地 ?? ''),
        part: normalizePart(String(r.部位 ?? '')),
        price: Number(r.价格 ?? 0),
        date: extractDate(String(r.更新时间 ?? '')),
        source: 'beefo' as const,
        updatedAt: String(r.更新时间 ?? '')
      }))

      // 牧集数据：product_name 就是部位，origin 就是产地，排除猪产品
      const mooketRecords = (mooketResult.data || [])
        .filter((r: MooketPriceData) => String(r.product_category ?? '') !== '猪产品')
        .map((r: MooketPriceData) => ({
          supplyType: String(r.supply_type ?? ''),
          origin: String(r.origin ?? ''),
          part: normalizePart(String(r.product_name ?? '')),
          price: Number(r.spot_price ?? 0),
          date: extractDate(String(r.date ?? '')),
          source: 'mooket' as const,
          updatedAt: String(r.updated_at ?? r.date ?? '')
        }))

      const merged = mergeRecords(beefoRecords.concat(mooketRecords))
      allRecords.value = merged

      // 提取可选项
      const supplySet = new Set<string>()
      const originSet = new Set<string>()
      const partSet = new Set<string>()

      for (const r of merged) {
        if (r.supplyType) supplySet.add(r.supplyType)
        if (r.origin) originSet.add(r.origin)
        if (r.part) partSet.add(r.part)
      }

      allSupplyTypes.value = Array.from(supplySet).sort()
      allOrigins.value = Array.from(originSet).sort()
      allParts.value = Array.from(partSet).sort()

      // 设置默认筛选值：部位默认选中第一个匹配归一化规则的部位
      const defaultPart =
        allParts.value.find((p) => PART_NORMALIZE_MAP.some(([re]) => re.test(p))) ??
        allParts.value[0] ??
        ''
      parts.value = defaultPart
      const defaultSupply = allSupplyTypes.value.find((s) => s.includes('现货'))
      const defaultOrigin = allOrigins.value.find((o) => o.includes('巴西'))
      if (defaultSupply) supplyType.value = defaultSupply
      if (defaultOrigin) origin.value = defaultOrigin
    } catch (e: unknown) {
      error.value = e?.message || '数据加载失败'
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
    let records = allRecords.value

    if (supplyType.value) {
      records = records.filter((r) => r.supplyType === supplyType.value)
    }
    if (origin.value) {
      records = records.filter((r) => r.origin === origin.value)
    }
    if (parts.value) {
      records = records.filter((r) => r.part === parts.value)
    }

    return records
  })

  // 根据当前筛选联动更新可选选项
  const availableOrigins = computed(() => {
    let records = allRecords.value
    if (supplyType.value) {
      records = records.filter((r) => r.supplyType === supplyType.value)
    }
    return Array.from(new Set(records.map((r) => r.origin).filter(Boolean))).sort()
  })

  const availableParts = computed(() => {
    let records = allRecords.value
    if (supplyType.value) {
      records = records.filter((r) => r.supplyType === supplyType.value)
    }
    if (origin.value) {
      records = records.filter((r) => r.origin === origin.value)
    }
    return Array.from(new Set(records.map((r) => r.part).filter(Boolean))).sort()
  })

  // 筛选联动重置
  function setSupplyType(val: string) {
    supplyType.value = val
    origin.value = ''
    parts.value = ''
  }

  function setOrigin(val: string) {
    origin.value = val
    parts.value = ''
  }

  function setParts(val: string) {
    parts.value = val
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

  // 三个筛选条件是否都已选择
  const isFilterReady = computed(() => {
    return !!supplyType.value && !!origin.value && !!parts.value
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
    const start =
      cpiStore.displayDateStart || dayjs().subtract(1, 'year').startOf('month').format('YYYY-MM-DD')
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
    allSupplyTypes,
    allOrigins,
    allParts,
    availableOrigins,
    availableParts,
    supplyType,
    origin,
    parts,
    setSupplyType,
    setOrigin,
    setParts,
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
