/**
 * useWasdeData — WASDE 供需报告数据逻辑
 *
 * 调用 WASDE API 获取品种/指标/数据/库存消费比，构建 ECharts option。
 * 由 WasdeSection（专题 tab）和 CornWasdeSection（US tab）消费。
 *
 * @param dateRange - 可选的数据周期 ref，为 null 时拉取全部数据（向后兼容）
 */

import { ref, computed, watch, type Ref, type ComputedRef } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import type { WasdeDataPoint, WasdeStockToUsePoint } from '@/types/cattle-global/wasde'
import {
  getWasdeCommodities,
  getWasdeMetrics,
  getWasdeData,
  getWasdeStockToUse
} from '@/api/market/cattle-global'
import {
  WASDE_COMMODITY_LABELS,
  WASDE_METRIC_LABELS,
  WASDE_COMMODITY_ORDER,
  buildWasdeChartOption,
  buildStockToUseOption
} from '@/utils/cattle-global/wasde-data'

export interface UseWasdeDataReturn {
  // 筛选器
  selectedCommodity: Ref<string>
  selectedMetrics: Ref<string[]>

  // 可用选项
  availableCommodities: ComputedRef<string[]>
  availableMetrics: ComputedRef<string[]>

  // 状态
  loading: Ref<boolean>
  error: Ref<string | null>
  hasData: ComputedRef<boolean>

  // 图表
  chartOption: ComputedRef<EChartsCoreOption | null>
  stockToUseOption: ComputedRef<EChartsCoreOption | null>

  // 元信息
  commodityLabel: ComputedRef<string>
  metaUnit: ComputedRef<string>
}

export function useWasdeData(
  dateRange?: Ref<{ start: string; end: string } | null>
): UseWasdeDataReturn {
  // ── 筛选器 ──────────────────────────────────────────────────────────────
  const selectedCommodity = ref<string>('Corn')
  const selectedMetrics = ref<string[]>(['Production', 'Ending Stocks', 'Domestic Consumption'])

  // ── 可用选项（从 API 拉取）─────────────────────────────────────────────
  const availableCommodities = ref<string[]>([])
  const availableMetrics = ref<string[]>([])

  // ── 数据 ────────────────────────────────────────────────────────────────
  const wasdeData = ref<WasdeDataPoint[]>([])
  const stockToUseData = ref<WasdeStockToUsePoint[]>([])

  const loading = ref(false)
  const error = ref<string | null>(null)

  const hasData = computed(() => wasdeData.value.length > 0)

  // ── 派生 ────────────────────────────────────────────────────────────────
  const commodityLabel = computed(
    () => WASDE_COMMODITY_LABELS[selectedCommodity.value] ?? selectedCommodity.value
  )

  const metaUnit = computed(() => {
    if (selectedMetrics.value.length === 0) return '百万蒲式耳'
    // 豆粕单位是短吨
    if (selectedCommodity.value === 'Soybean Meal') return '千短吨'
    return '百万蒲式耳'
  })

  // ── 图表 ────────────────────────────────────────────────────────────────
  const chartOption = computed<EChartsCoreOption | null>(() =>
    buildWasdeChartOption(wasdeData.value, selectedCommodity.value, selectedMetrics.value)
  )

  const stockToUseOption = computed<EChartsCoreOption | null>(() =>
    buildStockToUseOption(stockToUseData.value, selectedCommodity.value)
  )

  // ── 数据获取 ────────────────────────────────────────────────────────────
  async function fetchCommodities() {
    try {
      const commodities = await getWasdeCommodities()
      if (commodities.length) {
        // 按预设顺序排列
        availableCommodities.value = WASDE_COMMODITY_ORDER.filter((c) => commodities.includes(c))
        if (!availableCommodities.value.length) {
          availableCommodities.value = commodities
        }
      }
    } catch {
      // 静默失败，使用默认值
      availableCommodities.value = ['Corn', 'Soybeans', 'Soybean Meal', 'Wheat']
    }
  }

  async function fetchMetrics() {
    try {
      const metrics = await getWasdeMetrics(selectedCommodity.value)
      if (metrics.length) {
        availableMetrics.value = metrics
      }
    } catch {
      availableMetrics.value = []
    }
  }

  async function fetchWasdeData() {
    loading.value = true
    error.value = null
    try {
      const params: { commodity: string; start_date?: string; end_date?: string } = {
        commodity: selectedCommodity.value
      }
      if (dateRange?.value) {
        params.start_date = dateRange.value.start
        params.end_date = dateRange.value.end
      }
      const data = await getWasdeData(params)
      // 默认只展示全球总计 (region='World') 数据
      wasdeData.value = data.filter((d) => !d.region || d.region === 'World')
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'WASDE 数据加载失败'
      wasdeData.value = []
    } finally {
      loading.value = false
    }
  }

  async function fetchStockToUse() {
    try {
      const data = await getWasdeStockToUse(selectedCommodity.value)
      stockToUseData.value = data
    } catch {
      stockToUseData.value = []
    }
  }

  // ── 品种切换 → 重拉数据 ─────────────────────────────────────────────────
  watch(selectedCommodity, () => {
    fetchMetrics()
    fetchWasdeData()
    fetchStockToUse()
  })

  // ── 数据周期切换 → 重拉 WASDE 数据 ────────────────────────────────────────
  if (dateRange) {
    watch(
      () => ({ start: dateRange.value?.start, end: dateRange.value?.end }),
      () => {
        fetchWasdeData()
        fetchStockToUse()
      }
    )
  }

  // ── 初始化 ──────────────────────────────────────────────────────────────
  fetchCommodities()
  fetchMetrics()
  fetchWasdeData()
  fetchStockToUse()

  return {
    selectedCommodity,
    selectedMetrics,
    availableCommodities: computed(() => availableCommodities.value),
    availableMetrics: computed(() => availableMetrics.value),
    loading,
    error,
    hasData,
    chartOption,
    stockToUseOption,
    commodityLabel,
    metaUnit
  }
}
