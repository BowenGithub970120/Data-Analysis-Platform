// ── useOrthogonal.ts ──────────────────────────────────────────────────────
// 因子正交化分析 composable（状态 + 操作 + 图表）
// =============================================================================

import { ref, reactive, computed, nextTick, watch } from 'vue'
import { echarts } from '@/plugins/echarts'
import { ElMessage } from '@/utils/element'
import { factorApi } from '@/api/quant/factor'
import type { OrthogonalResult as ApiOrthogonalResult } from '@/api/quant/factor'
import { useQuantDataSource } from '@/composables/useQuantDataSource'
import { safeInitChart } from '../core/useFactorFormatters'
import { factorCatalog, loadFactorCatalog } from '../core/useFactorState'
import type { OrthogonalParams, OrthogonalResult } from '../../types/factor'

const { activeDataSource } = useQuantDataSource()

// ── State ──────────────────────────────────────────────────────────────

export const params = reactive<OrthogonalParams>({
  targetFactor: 'alpha001',
  controlFactors: ['alpha007', 'alpha009'],
  symbols: ['000001.SZ', '600036.SH', '000300.SH'],
  period: '1d',
  count: 250,
  source: 'akshare',
  method: 'ols',
  quantiles: 5
})

export const result = ref<OrthogonalResult | null>(null)
export const loading = ref(false)

// 图表 ref
export const residualChartRef = ref<HTMLElement>()
export const incrementalChartRef = ref<HTMLElement>()

// 图表实例
type ChartInstance = ReturnType<typeof echarts.init>
let residualChart: ChartInstance | null = null
let incrementalChart: ChartInstance | null = null

// ── Computed ───────────────────────────────────────────────────────────

/** 因子目录选项（从 useFactorState.factorCatalog 共享，含未实现因子） */
export const factorOptions = computed(() =>
  factorCatalog.value.map((f, index) => ({
    value: f.value || `factor_${index}`,
    label: f.label || `因子 ${index + 1}`,
    category: f.category
  }))
)

/** 增量信息卡片 */
export const incrementalInfoCards = computed(() => {
  if (!result.value?.incremental_info) return []
  const info = result.value.incremental_info
  return [
    {
      label: '增量 IC',
      value: info.incremental_ic.toFixed(4),
      hint: info.incremental_ic > 0.02 ? '增量贡献显著' : '增量有限',
      tone: info.incremental_ic > 0.02 ? 'positive' : ''
    },
    {
      label: '增量 ICIR',
      value: info.incremental_icir.toFixed(4),
      hint: Math.abs(info.incremental_icir) > 0.5 ? '稳定增量' : '增量不稳定',
      tone: Math.abs(info.incremental_icir) > 0.5 ? 'positive' : ''
    },
    {
      label: '解释比例',
      value: (info.explained_ratio * 100).toFixed(2) + '%',
      hint: '控制因子对目标因子的解释程度',
      tone: ''
    }
  ]
})

/** 冗余检验行 */
export const redundancyTestRows = computed(() => {
  if (!result.value?.redundancy_test) return []
  const test = result.value.redundancy_test
  return [
    { metric: 'VIF（方差膨胀因子）', value: test.vif.toFixed(4), warning: test.vif > 10 },
    { metric: '容忍度', value: test.tolerance.toFixed(4), warning: test.tolerance < 0.1 },
    {
      metric: '是否冗余',
      value: test.is_redundant ? '是（存在多重共线性风险）' : '否（可安全纳入）',
      warning: test.is_redundant
    }
  ]
})

/** 增量评估结论 */
export const incrementalVerdict = computed(() => {
  const info = result.value?.incremental_info
  if (!info) return null
  const ic = info.incremental_ic
  const icir = info.incremental_icir
  if (Math.abs(ic) > 0.03 && Math.abs(icir) > 0.5) {
    return { tone: 'success' as const, label: '增量贡献显著，建议纳入' }
  }
  if (Math.abs(ic) > 0.02) {
    return { tone: 'warning' as const, label: '增量贡献一般，可酌情纳入' }
  }
  return { tone: 'danger' as const, label: '增量贡献不足，不建议纳入' }
})

/** 冗余检验结论 */
export const redundancyVerdict = computed(() => {
  const test = result.value?.redundancy_test
  if (!test) return null
  if (test.vif > 10) {
    return { tone: 'danger' as const, label: '高度冗余（VIF>10）' }
  }
  if (test.vif > 5) {
    return { tone: 'warning' as const, label: '中度冗余（VIF>5）' }
  }
  return { tone: 'success' as const, label: '无冗余风险' }
})

// ── Chart Renderers ────────────────────────────────────────────────────

function renderResidualChart() {
  if (!residualChartRef.value) return
  const chartData = result.value?.residual_chart
  if (!chartData?.dates?.length) return

  if (residualChart) residualChart.dispose()
  const { clientWidth, clientHeight } = residualChartRef.value
  if (clientWidth <= 0 || clientHeight <= 0) return
  residualChart = echarts.init(residualChartRef.value)

  residualChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ value?: number }>) => `残差: ${(p[0]?.value ?? 0).toFixed(4)}`
    },
    grid: { left: '8%', right: '4%', top: '10%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: chartData.dates,
      axisLabel: { fontSize: 10, rotate: 30, formatter: (v: string) => v.slice(5) },
      boundaryGap: false
    },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}' } },
    series: [
      {
        name: '正交残差',
        type: 'line',
        data: chartData.values,
        smooth: true,
        areaStyle: { color: 'rgba(99,102,241,0.15)' },
        lineStyle: { color: '#6366f1', width: 1.5 },
        symbol: 'none',
        markLine: {
          silent: true,
          data: [{ yAxis: 0, lineStyle: { color: '#999', type: 'dashed' } }]
        }
      }
    ]
  })
}

function renderIncrementalChart() {
  if (!incrementalChartRef.value) return
  const cards = incrementalInfoCards.value
  if (cards.length === 0) return

  if (incrementalChart) incrementalChart.dispose()
  const { clientWidth, clientHeight } = incrementalChartRef.value
  if (clientWidth <= 0 || clientHeight <= 0) return
  incrementalChart = echarts.init(incrementalChartRef.value)

  incrementalChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: '8%', right: '4%', top: '10%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: cards.map((c) => c.label),
      axisLabel: { fontSize: 12 }
    },
    yAxis: { type: 'value', name: '值' },
    series: [
      {
        type: 'bar',
        data: cards.map((c) => ({
          value: parseFloat(c.value) || 0,
          itemStyle: {
            color: c.tone === 'positive' ? '#22c55e' : '#6366f1'
          }
        })),
        label: { show: true, position: 'top', fontSize: 11 }
      }
    ]
  })
}

export function handleResize() {
  residualChart?.resize()
  incrementalChart?.resize()
}

// ── Actions ────────────────────────────────────────────────────────────

export async function runAnalysis() {
  if (!params.targetFactor) {
    ElMessage.warning('请选择目标因子')
    return
  }
  if (params.controlFactors.length === 0) {
    ElMessage.warning('请至少选择 1 个控制因子')
    return
  }
  if (params.symbols.length < 2) {
    ElMessage.warning('请至少输入 2 个标的代码')
    return
  }

  loading.value = true
  result.value = null
  try {
    const apiResult = await factorApi.analyzeOrthogonal({
      target_factor: params.targetFactor,
      control_factors: params.controlFactors,
      symbols: params.symbols,
      period: params.period,
      count: params.count,
      source: activeDataSource.value,
      method: params.method,
      quantiles: params.quantiles
    })

    // 将 API 结果映射到本地类型
    result.value = mapApiResultToLocal(apiResult)
    ElMessage.success('正交化分析完成')

    // #15 修复：正交化完成后标记进度
    import('../core/useGlobalParams').then(({ useGlobalParams }) => {
      useGlobalParams().markStepComplete('orthogonal')
    })

    await nextTick()
    renderResidualChart()
    renderIncrementalChart()
  } catch (error: unknown) {
    ElMessage.error(error instanceof Error ? error.message : '正交化分析失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

/** 将 API 的 OrthogonalResult 映射到本地类型 */
function mapApiResultToLocal(apiResult: ApiOrthogonalResult): OrthogonalResult {
  return {
    target_factor: apiResult.target_factor,
    control_factors: apiResult.control_factors,
    method: apiResult.method,
    residual_stats: {
      ic_mean: apiResult.residual_stats.ic_mean,
      icir: apiResult.residual_stats.icir,
      ic_win_rate: apiResult.residual_stats.ic_win_rate,
      data_points: apiResult.residual_stats.data_points
    },
    residual_chart: {
      type: apiResult.residual_chart.type,
      dates: apiResult.residual_chart.dates,
      values: apiResult.residual_chart.values,
      title: apiResult.residual_chart.title
    },
    incremental_info: {
      incremental_ic: apiResult.incremental_info.incremental_ic,
      incremental_icir: apiResult.incremental_info.incremental_icir,
      explained_ratio: apiResult.incremental_info.explained_ratio
    },
    redundancy_test: {
      vif: apiResult.redundancy_test.vif,
      tolerance: apiResult.redundancy_test.tolerance,
      is_redundant: apiResult.redundancy_test.is_redundant
    }
  }
}

// ── Cleanup ────────────────────────────────────────────────────────────

export function clearResult() {
  result.value = null
}

export function disposeCharts() {
  residualChart?.dispose()
  incrementalChart?.dispose()
  residualChart = null
  incrementalChart = null
}

// ── Composable 入口 ────────────────────────────────────────────────────

// 全局参数同步标记（避免多次注册 watch）
let _orthGlobalParamsWatchRegistered = false

export function useOrthogonal() {
  // #12 修复：Orthogonal 参数与全局参数同步
  if (!_orthGlobalParamsWatchRegistered) {
    _orthGlobalParamsWatchRegistered = true
    import('../core/useGlobalParams').then(({ useGlobalParams }) => {
      const { state: globalState } = useGlobalParams()
      watch(
        () => ({
          symbol: globalState.symbol,
          period: globalState.period,
          count: globalState.count
        }),
        ({ symbol, period, count }) => {
          if (symbol && !params.symbols.includes(symbol)) {
            params.symbols = [symbol, ...params.symbols.slice(0, -1)]
          }
          if (period) params.period = period
          if (count) params.count = count
        },
        { deep: false }
      )
    })
  }

  return {
    // state
    params,
    result,
    loading,
    residualChartRef,
    incrementalChartRef,
    // computed
    factorOptions,
    incrementalInfoCards,
    redundancyTestRows,
    incrementalVerdict,
    redundancyVerdict,
    // actions
    runAnalysis,
    handleResize,
    clearResult,
    disposeCharts
  }
}
