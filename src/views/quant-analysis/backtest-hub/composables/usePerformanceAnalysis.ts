/**
 * usePerformanceAnalysis
 * 高级绩效分析 composable — 接入 performanceApi 5 个高级分析方法
 * 供 EvaluationTab 使用
 */
import { ref, onBeforeUnmount } from 'vue'
import { performanceApi } from '@/api/quant/performance'
import { echarts } from '@/plugins/echarts'
import type { ComputedRef } from 'vue'

type AnalysisKey = 'factorExposure' | 'attribution' | 'roundTrip' | 'capacity' | 'rolling'

interface AnalysisState {
  loading: Ref<boolean>
  result: Ref<unknown>
  run: () => Promise<void>
}

function createAnalysis(
  key: AnalysisKey,
  latestBacktestResult: ComputedRef<unknown>,
  initialCapital: ComputedRef<number>,
  chartRefKey: string,
  chartRefs: Record<string, Ref<HTMLElement | undefined>>,
  chartInstances: Record<string, ReturnType<typeof echarts.init> | null>
): AnalysisState {
  const loading = ref(false)
  const result = ref<unknown>(null)

  async function run() {
    if (!latestBacktestResult.value) return
    loading.value = true
    try {
      const r = latestBacktestResult.value as Record<string, unknown>
      const opts = { initialCapital: initialCapital.value }
      let res: unknown
      switch (key) {
        case 'factorExposure':
          res = await performanceApi.factorExposure(r, opts)
          break
        case 'attribution':
          res = await performanceApi.attribution(r, opts)
          break
        case 'roundTrip':
          res = await performanceApi.roundTrip(r, opts)
          break
        case 'capacity':
          res = await performanceApi.capacity(r, opts)
          break
        case 'rolling':
          res = await performanceApi.rolling(r, opts)
          break
      }
      result.value = res ?? null
      // 渲染 ECharts
      await renderChart(key, res, chartRefKey, chartRefs, chartInstances)
    } catch (error: unknown) {
      console.error('[usePerformanceAnalysis->opts] error:', error)
      result.value = null
    } finally {
      loading.value = false
    }
  }

  return { loading, result, run }
}

async function renderChart(
  key: AnalysisKey,
  res: unknown,
  _chartRefKey: string,
  chartRefs: Record<string, Ref<HTMLElement | undefined>>,
  chartInstances: Record<string, ReturnType<typeof echarts.init> | null>
) {
  if (!res || typeof res !== 'object') return
  const data = res as Record<string, unknown>

  // 确定 ECharts option 字段名
  const optionKeys: string[] = []
  switch (key) {
    case 'factorExposure':
      optionKeys.push('bar_chart', 'rolling_exposure')
      break
    case 'attribution':
      optionKeys.push('waterfall_chart')
      break
    case 'roundTrip':
      optionKeys.push('holding_days_chart', 'pnl_scatter')
      break
    case 'capacity':
      optionKeys.push('participation_chart', 'stress_capacity_chart')
      break
    case 'rolling':
      optionKeys.push('rolling_sharpe', 'rolling_beta', 'rolling_vol', 'rolling_drawdown')
      break
  }

  // 渲染找到的第一个有效 ECharts option
  for (const optionKey of optionKeys) {
    const chartOption = data[optionKey]
    if (!chartOption || typeof chartOption !== 'object') continue

    // 优先使用与 key 同名的 ref
    const refEl = chartRefs[key]?.value
    if (!refEl) continue

    // 清理旧实例
    if (chartInstances[key]) {
      chartInstances[key]?.dispose()
    }
    const instance = echarts.init(refEl)
    instance.setOption(chartOption as Parameters<typeof instance.setOption>[0])
    chartInstances[key] = instance
    break // 只渲染第一个有效图表
  }
}

export function usePerformanceAnalysis(
  latestBacktestResult: ComputedRef<unknown>,
  initialCapital: ComputedRef<number>
) {
  // 图表容器 ref
  const chartRefs: Record<string, Ref<HTMLElement | undefined>> = {
    factorExposure: ref<HTMLElement>(),
    attribution: ref<HTMLElement>(),
    roundTrip: ref<HTMLElement>(),
    capacity: ref<HTMLElement>(),
    rolling: ref<HTMLElement>()
  }

  // 图表实例
  const chartInstances: Record<string, ReturnType<typeof echarts.init> | null> = {
    factorExposure: null,
    attribution: null,
    roundTrip: null,
    capacity: null,
    rolling: null
  }

  // 各分析独立状态
  const factorExposure = createAnalysis(
    'factorExposure',
    latestBacktestResult,
    initialCapital,
    'factorExposure',
    chartRefs,
    chartInstances
  )
  const attribution = createAnalysis(
    'attribution',
    latestBacktestResult,
    initialCapital,
    'attribution',
    chartRefs,
    chartInstances
  )
  const roundTrip = createAnalysis(
    'roundTrip',
    latestBacktestResult,
    initialCapital,
    'roundTrip',
    chartRefs,
    chartInstances
  )
  const capacity = createAnalysis(
    'capacity',
    latestBacktestResult,
    initialCapital,
    'capacity',
    chartRefs,
    chartInstances
  )
  const rolling = createAnalysis(
    'rolling',
    latestBacktestResult,
    initialCapital,
    'rolling',
    chartRefs,
    chartInstances
  )

  const advancedAnalyses: Record<AnalysisKey, AnalysisState> = {
    factorExposure,
    attribution,
    roundTrip,
    capacity,
    rolling
  }

  function initCharts() {
    for (const [key, refEl] of Object.entries(chartRefs)) {
      if (refEl.value && !chartInstances[key]) {
        chartInstances[key] = echarts.init(refEl.value)
      }
    }
  }

  function disposeCharts() {
    for (const key of Object.keys(chartInstances)) {
      chartInstances[key]?.dispose()
      chartInstances[key] = null
    }
  }

  onBeforeUnmount(() => {
    disposeCharts()
  })

  return {
    advancedAnalyses,
    chartRefs,
    initCharts,
    disposeCharts
  }
}
