/**
 * useTearSheetReport — Tear Sheet 绩效报告数据加载
 *
 * 从 QuantTearSheetPanel 抽出：主报告（/api/performance/report）+ 三个懒加载 Tab
 * （Round-Trip / 容量分析 / 绩效归因）的独立状态与加载函数。
 * 图表渲染已下沉到 TearSheetChartBlock，因此这里只负责数据。
 */

import { computed, ref, toValue, watch } from 'vue'
import type { MaybeRefOrGetter } from 'vue'
import { ElMessage } from '@/utils/element'
import type { BacktestResult } from '@/api/quant/backtrader'
import {
  performanceApi,
  type PerformanceReport,
  type RoundTripAnalysisResult,
  type CapacityAnalysisResult,
  type AttributionAnalysisResult
} from '@/api/quant/performance'

export function useTearSheetReport(options: {
  result: MaybeRefOrGetter<BacktestResult | null | undefined>
  initialCapital: MaybeRefOrGetter<number>
  rollingWindow: MaybeRefOrGetter<number>
}) {
  const loading = ref(false)
  const error = ref('')
  const report = ref<PerformanceReport | null>(null)

  // 三个 Tab 的独立数据状态
  const roundTripLoading = ref(false)
  const roundTripError = ref('')
  const roundTripData = ref<RoundTripAnalysisResult | null>(null)

  const capacityLoading = ref(false)
  const capacityError = ref('')
  const capacityData = ref<CapacityAnalysisResult | null>(null)

  const attributionLoading = ref(false)
  const attributionError = ref('')
  const attributionData = ref<AttributionAnalysisResult | null>(null)

  const hasResult = computed(() => !!toValue(options.result)?.equity_curve?.length)
  const topDrawdowns = computed(() => report.value?.tearsheets?.drawdown?.top_drawdowns ?? [])

  async function loadReport() {
    const result = toValue(options.result)
    if (!result?.equity_curve?.length) return
    loading.value = true
    error.value = ''
    try {
      report.value = await performanceApi.report(result, {
        initialCapital: toValue(options.initialCapital),
        rollingWindow: toValue(options.rollingWindow)
      })
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '绩效计算失败'
      ElMessage.warning(`Tear Sheet 计算失败：${error.value}`)
    } finally {
      loading.value = false
    }
  }

  // 懒加载：Round-Trip
  async function loadRoundTrip() {
    const result = toValue(options.result)
    if (roundTripData.value || roundTripLoading.value || !result) return
    roundTripLoading.value = true
    roundTripError.value = ''
    try {
      roundTripData.value = await performanceApi.roundTrip(result, {
        initialCapital: toValue(options.initialCapital)
      })
    } catch (e: unknown) {
      roundTripError.value = e instanceof Error ? e.message : 'Round-Trip 分析失败'
    } finally {
      roundTripLoading.value = false
    }
  }

  // 懒加载：容量分析
  async function loadCapacity() {
    const result = toValue(options.result)
    if (capacityData.value || capacityLoading.value || !result) return
    capacityLoading.value = true
    capacityError.value = ''
    try {
      capacityData.value = await performanceApi.capacity(result, {
        initialCapital: toValue(options.initialCapital)
      })
    } catch (e: unknown) {
      capacityError.value = e instanceof Error ? e.message : '容量分析失败'
    } finally {
      capacityLoading.value = false
    }
  }

  // 懒加载：绩效归因
  async function loadAttribution() {
    const result = toValue(options.result)
    if (attributionData.value || attributionLoading.value || !result) return
    attributionLoading.value = true
    attributionError.value = ''
    try {
      attributionData.value = await performanceApi.attribution(result, {
        initialCapital: toValue(options.initialCapital)
      })
    } catch (e: unknown) {
      attributionError.value = e instanceof Error ? e.message : '绩效归因计算失败'
    } finally {
      attributionLoading.value = false
    }
  }

  /** Tab 切换入口：按需触发对应懒加载 */
  function ensureTabData(key: string) {
    switch (key) {
      case 'roundtrip':
        loadRoundTrip()
        break
      case 'capacity':
        loadCapacity()
        break
      case 'attribution':
        loadAttribution()
        break
    }
  }

  // 回测结果变化 → 重置懒加载数据并重新拉取主报告
  watch(
    () => toValue(options.result),
    (newResult) => {
      if (newResult?.equity_curve?.length) {
        roundTripData.value = null
        capacityData.value = null
        attributionData.value = null
        loadReport()
      }
    },
    { deep: false }
  )

  return {
    loading,
    error,
    report,
    roundTripLoading,
    roundTripError,
    roundTripData,
    capacityLoading,
    capacityError,
    capacityData,
    attributionLoading,
    attributionError,
    attributionData,
    hasResult,
    topDrawdowns,
    loadReport,
    ensureTabData
  }
}
