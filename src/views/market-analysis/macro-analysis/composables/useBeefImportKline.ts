/**
 * useBeefImportKline — 牛肉部位价格 K 线图 composable
 *
 * 数据流：
 * 1. 先用 distinct-all 取一次筛选项（数据量极小）
 * 2. 按当前筛选条件让后端过滤行情记录（不再把 95 万行拉进浏览器）
 * 3. 前端过滤出牛产品现货，并把原始品名归一为展示用标准部位名
 * 4. 按日期分组计算 OHLC + 中位数
 * 5. 支持 日/周/月 粒度聚合
 */

import { ref, shallowRef, computed, onMounted, watch } from 'vue'
import dayjs from 'dayjs'
import isoWeek from 'dayjs/plugin/isoWeek'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import {
  getMarketPriceDistinct,
  getMarketPrices,
  type MarketPriceRecord
} from '@/api/market/market-price'
import {
  normalizePartName as normalizePart,
  normalizePartNameList,
  expandPartNamesToRaw
} from './usePartNameMap'
import { extractDate, type MergedRecord } from './beef/merged-record'
import { BEEF_ALLOWED_DATA_SOURCES } from './beef/data-sources'

dayjs.extend(isoWeek)

// ==================== 类型 ====================
// MergedRecord 已收敛到 ./beef/merged-record 统一层（含可选的 updatedAt），本文件不再重复定义。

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
// 统一从 usePartNameMap 引入：见 ./usePartNameMap.ts
// 旧的内联 PART_NORMALIZE_MAP 与 normalizePart 函数已移除，避免多份不一致。

// ==================== Composable ====================

export function useBeefImportKline() {
  // 状态
  const loading = ref(false)
  const error = ref<string | null>(null)
  const allRecords = shallowRef<MergedRecord[]>([])

  // 筛选状态（多选）
  // 注意：按用户最新要求，此图不显示"供货类型"下拉，固定只看现货
  // —— 移除 supplyTypes 筛选状态
  // 数据来源已固定为牧集数据、必孚数据
  const dataSources = ref<string[]>([...BEEF_ALLOWED_DATA_SOURCES])
  // 默认聚焦：产地=巴西、厂号=全部（空即全部）、部位=牛前八件套
  // —— 避免页面刷新时把全产地×全部位×全厂号的汇总数据一次性渲染出来
  const origins = ref<string[]>(['巴西'])
  const factoryCodes = ref<string[]>([])
  const parts = ref<string[]>(['牛前八件套'])

  // 粒度
  const granularity = ref<Granularity>('day')

  // 所有可选值（由 distinct-all 一次性提供，与当前筛选无关）
  const allDataSources = ref<string[]>([])
  const allOrigins = ref<string[]>([])
  const allFactoryCodes = ref<string[]>([])
  const allParts = ref<string[]>([])

  const cpiStore = useMacroAnalysisStore()

  /** 去重键：日期范围或任一筛选条件变化时才重新请求 */
  let lastRequestKey = ''
  let inflightRequestKey = ''

  function activeDateRange(): [string, string] {
    return [
      cpiStore.displayDateStart || dayjs().subtract(1, 'year').format('YYYY-MM-DD'),
      cpiStore.displayDateEnd || dayjs().format('YYYY-MM-DD')
    ]
  }

  function multiValue(values: string[]): string | undefined {
    const cleaned = values.map((v) => String(v ?? '').trim()).filter(Boolean)
    return cleaned.length ? cleaned.join(',') : undefined
  }

  // ==================== 数据拉取 ====================

  /**
   * 将原始 API 记录映射并过滤为 MergedRecord
   */
  function transformRecords(allData: MarketPriceRecord[]): MergedRecord[] {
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
        factoryCode: String(r.factory_code ?? ''),
        price: Number(r.price ?? 0),
        date: extractDate(String(r.date ?? '')),
        updatedAt: String(r.created_at ?? r.date ?? '')
      }))
    return mergeRecords(records)
  }

  /**
   * 一次性拉取筛选项。distinct-all 只返回去重值，不返回行情明细，开销极小。
   */
  async function fetchDistinctOptions() {
    const res = await getMarketPriceDistinct({
      productCategory: '牛产品',
      dataSource: BEEF_ALLOWED_DATA_SOURCES.join(',')
    })
    allDataSources.value = (res.data_source ?? [])
      .filter((s) => BEEF_ALLOWED_DATA_SOURCES.includes(s))
      .sort()
    allOrigins.value = (res.origin ?? []).filter(Boolean).sort()
    allFactoryCodes.value = (res.factory_code ?? []).filter(Boolean).sort()
    allParts.value = normalizePartNameList(res.product_name ?? [])
  }

  /**
   * 按当前筛选条件拉取记录：后端先过滤，避免把约 95 万行行情拉进浏览器。
   * 默认「巴西 + 牛前八件套」从 95 万行降到约 6 千行，首屏即可出图。
   */
  async function fetchAllRecords(startDate?: string, endDate?: string) {
    const [defaultStart, defaultEnd] = activeDateRange()
    const start = startDate ?? defaultStart
    const end = endDate ?? defaultEnd
    const key = JSON.stringify([
      start,
      end,
      dataSources.value,
      origins.value,
      factoryCodes.value,
      parts.value
    ])
    if (key === lastRequestKey || key === inflightRequestKey) return
    inflightRequestKey = key
    loading.value = true
    error.value = null

    try {
      if (!allOrigins.value.length || !allParts.value.length) {
        await fetchDistinctOptions()
      }

      const pageSize = 10000
      const baseParams: Record<string, unknown> = {
        page: 1,
        pageSize,
        productCategory: '牛产品',
        supplyType: '现货',
        dataSource: multiValue(dataSources.value) ?? BEEF_ALLOWED_DATA_SOURCES.join(',')
      }
      const origin = multiValue(origins.value)
      const factoryCode = multiValue(factoryCodes.value)
      // 下拉里是归一化后的标准名；展开为数据库原始名后再交给后端精确匹配
      const productName = multiValue(expandPartNamesToRaw(parts.value))
      if (origin) baseParams.origin = origin
      if (factoryCode) baseParams.factoryCode = factoryCode
      if (productName) baseParams.productName = productName
      if (start) baseParams.startDate = start
      if (end) baseParams.endDate = end

      const first = await getMarketPrices(baseParams)
      if (!first || !first.data) throw new Error('获取综合价格数据失败')

      const allData: MarketPriceRecord[] = [...first.data]
      let cursorDate: string | null = allData.length
        ? String(allData[allData.length - 1].date ?? '')
        : null
      let cursorId: number | null = allData.length
        ? Number(allData[allData.length - 1].id ?? 0)
        : null
      const totalPages = Math.ceil((first.total || 0) / pageSize)

      for (let p = 2; p <= totalPages; p++) {
        if (!cursorDate || !cursorId) break
        try {
          const pageRes = await getMarketPrices({ ...baseParams, cursorDate, cursorId })
          if (!pageRes || !pageRes.data || pageRes.data.length === 0) break
          allData.push(...pageRes.data)
          const last = pageRes.data[pageRes.data.length - 1]
          cursorDate = String(last.date ?? '')
          cursorId = Number(last.id ?? 0)
        } catch (err) {
          console.warn(`[beefKline] cursor page ${p} failed:`, err)
          break
        }
      }

      allRecords.value = transformRecords(allData)
      lastRequestKey = key
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '数据加载失败'
    } finally {
      loading.value = false
      inflightRequestKey = ''
    }
  }

  // ==================== 数据合并 ====================

  function mergeRecords(records: MergedRecord[]): MergedRecord[] {
    // 不做去重 — 同一数据源同一天同一部位会有多个价格（不同厂号），全部保留
    // 只过滤无效数据
    return records.filter((r) => r.date && r.price && r.price > 0)
  }

  // ==================== 筛选 ====================

  // 筛选项由 distinct-all 提供，不再从当前返回的少量记录里推导
  // （否则选中某个部位后，部位下拉就只剩它自己）
  const availableOrigins = computed(() => allOrigins.value)
  const availableFactoryCodes = computed(() => allFactoryCodes.value)
  const availableParts = computed(() => allParts.value)

  /**
   * 兜底再按当前筛选条件过滤一次，保证服务端筛选结果与前端展示一致。
   * 服务端已经过滤过，这里基本是幂等操作。
   */
  const filteredRecords = computed<MergedRecord[]>(() => {
    let base = allRecords.value
    if (dataSources.value.length) {
      base = base.filter((r) => dataSources.value.includes(r.dataSource))
    }
    if (origins.value.length) {
      base = base.filter((r) => origins.value.includes(r.origin))
    }
    if (factoryCodes.value.length) {
      base = base.filter((r) => factoryCodes.value.includes(r.factoryCode))
    }
    if (parts.value.length) {
      base = base.filter((r) => parts.value.includes(r.part))
    }
    return base
  })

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
      (a, b) => ((b.updatedAt ?? '') > (a.updatedAt ?? '') ? b : a),
      allRecords.value[0]
    )
    return latest.updatedAt ?? ''
  })

  // ==================== 初始化 ====================

  onMounted(() => {
    fetchAllRecords()
  })

  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    ([start, end]) => {
      if (start && end) fetchAllRecords(start, end)
    }
  )

  // 筛选条件变化后立即用新条件重新取数（去重键会拦掉重复触发）
  watch(
    () => [dataSources.value, origins.value, factoryCodes.value, parts.value] as const,
    () => fetchAllRecords(),
    { deep: true }
  )

  return {
    loading,
    error,
    isFilterReady,
    allDataSources,
    allOrigins,
    allParts,
    allFactoryCodes,
    availableOrigins,
    availableParts,
    availableFactoryCodes,
    dataSources,
    origins,
    parts,
    factoryCodes,
    setDataSources,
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
