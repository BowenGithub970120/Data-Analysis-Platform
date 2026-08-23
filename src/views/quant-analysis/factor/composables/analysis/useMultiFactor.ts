// ── useMultiFactor.ts ─────────────────────────────────────────────────────
// 多因子分析 composable（状态 + 操作）
// 合并原 PortfolioAnalysis + AlphalensAnalysis + FactorCorrelation 的全部数据和操作
// v3.0: 图表渲染已拆至 useAlphaCharts
// =============================================================================

import { ref, reactive, computed, nextTick, watch } from 'vue'
import { ElMessage } from '@/utils/element'
import { factorApi } from '@/api/quant/factor'
import type {
  PriceItem,
  FactorItem,
  MultiFactorResult,
  TearSheetResult,
  EventStudyResult
} from '@/api/quant/factor'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { useQuantFactorStore } from '@/store/modules/quant-factor'
import { useQuantDataSource } from '@/composables/useQuantDataSource'
import {
  buildICSummaryCards,
  buildABTable,
  buildMultiFactorICRows,
  mergeSymbolOptions,
  formatNum
} from '../core/useFactorFormatters'
import type { MultiFactorSourceType, SymbolOption } from '../../types/factor'
import {
  factorCatalog,
  factorList,
  loadFactorCatalog,
  activeAsset,
  sharedFactorLibrary
} from '../core/useFactorState'
import { handleSaveAndGoBacktest as _handleSaveAndGoBacktest } from './useFactorExport'
import {
  multiReturnsChartEl,
  alphaIcChartRef,
  alphaQuantileRetRef,
  alphaCumRetRef,
  alphaTurnoverRef,
  alphaEventStudyRef,
  alphaFACRef,
  correlationMatrixRef,
  renderMultiReturnsChart,
  renderAllAlphaCharts,
  resizeAllAlphaCharts,
  clearAlphalensCharts,
  clearMultiReturnsChart,
  disposeAllAlphaCharts
} from './useAlphaCharts'
import {
  correlationResult,
  correlationSelectedFactorIds,
  correlationIcThreshold,
  correlationLoading,
  correlationAvailableFactors,
  correlationFilteredFactors,
  highCorrelationPairs,
  correlationSuggestedGroups,
  runCorrelation,
  toggleCorrelationFactor,
  clearCorrelation
} from './useFactorCorrelation'

const { activeDataSource } = useQuantDataSource()

// ── State ──────────────────────────────────────────────────────────────

// 多因子参数
export const multiParams = reactive({
  method: 'equal' as 'equal' | 'ir' | 'custom',
  symbols: ['000001.SZ', '600036.SH', '000300.SH'] as string[],
  period: '1d',
  count: 250,
  quantiles: 5,
  selectedFactors: ['alpha001', 'alpha007', 'alpha009'] as string[],
  selectionSourceMap: {
    alpha001: 'builtin',
    alpha007: 'builtin',
    alpha009: 'builtin'
  } as Record<string, MultiFactorSourceType>,
  customWeights: [1.0, 1.0, 1.0, 1.0, 1.0, 1.0] as number[]
})

// Alphalens 参数
export const alphaParams = reactive({
  symbols: ['000001.SZ', '600036.SH', '000300.SH'] as string[],
  factorName: 'alpha001',
  period: '1d',
  count: 250,
  quantiles: 5,
  periods: [1, 5, 10] as number[],
  demeaned: true,
  group_adjust: false,
  zero_aware: false
})

// 图表 Tab
export const alphaChartTab = ref<string>('ic-ts')

// 加载状态
export const multiLoading = ref(false)
export const alphaLoading = ref(false)
export const symbolPickerLoading = ref(false)

// 标的选项
export const stockSymbolOptions = ref<SymbolOption[]>([])
export const futuresSymbolOptions = ref<SymbolOption[]>([])
export const optionSymbolOptions = ref<SymbolOption[]>([])

// 多因子结果
export const multiResult = ref<MultiFactorResult | null>(null)

// Alphalens 结果
export const alphalensResult = ref<TearSheetResult | null>(null)
export const alphaEventStudyResult = ref<EventStudyResult | null>(null)

// ── Computed ───────────────────────────────────────────────────────────

const _dsStore = useQuantDataSourceStore()
const _factorStore = useQuantFactorStore()

export const builtinFactorOptions = computed(() =>
  factorList.value.map((factor) => ({
    id: `builtin:${factor.value}`,
    label: factor.label,
    value: factor.value,
    sourceType: 'builtin' as const,
    assetType: activeAsset.value,
    description: factor.description
  }))
)

export const libraryFactorOptions = computed(() =>
  sharedFactorLibrary.value
    .filter((factor) => factor.assetType === activeAsset.value)
    .map((factor) => ({
      id: `library:${factor.id}`,
      label: `${factor.name}${factor.symbol ? ` · ${factor.symbol}` : ''}`,
      value: factor.name,
      sourceType: 'library' as const,
      sourceId: factor.id,
      assetType: factor.assetType,
      description: factor.description || factor.researchConclusion,
      symbol: factor.symbol
    }))
)

export const multiFactorSelectionOptions = computed(() => [
  ...builtinFactorOptions.value,
  ...libraryFactorOptions.value
])

export const multiSelectedFactorOptions = computed(() => {
  const optionMap = new Map(multiFactorSelectionOptions.value.map((item) => [item.value, item]))
  return multiParams.selectedFactors
    .map((value) => optionMap.get(value))
    .filter((item): item is NonNullable<typeof item> => Boolean(item))
})

export const multiCompositeReturnsChart = computed(() => {
  const cr = multiResult.value?.composite_returns
  if (!cr?.quantile_returns) return null
  const firstPeriod = Object.keys(cr.quantile_returns)[0]
  if (!firstPeriod) return null
  const qr = cr.quantile_returns[firstPeriod]
  const categories = Object.keys(qr).sort()
  const values = categories.map((k) => Number(qr[k] ?? 0) * 100)
  return {
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ name?: string; value: number }>) =>
        `Q${p[0]?.name}: ${p[0]?.value.toFixed(3)}%`
    },
    xAxis: { type: 'category', data: categories.map((k) => `Q${k}`), axisLabel: { fontSize: 11 } },
    yAxis: { type: 'value', name: '年化收益(%)', axisLabel: { fontSize: 11 } },
    series: [
      {
        name: '分层收益',
        type: 'bar',
        data: values.map((v, i) => ({
          value: v,
          itemStyle: {
            color: i === 0 ? '#ef4444' : i === values.length - 1 ? '#10b981' : '#6366f1'
          }
        })),
        label: {
          show: true,
          formatter: (p: { value: number }) => `${p.value.toFixed(2)}%`,
          fontSize: 10
        }
      }
    ],
    grid: { left: 50, right: 20, bottom: 30, top: 40 }
  }
})

export const icSummaryCards = computed(() =>
  buildICSummaryCards(alphalensResult.value?.ic_analysis?.ic_summary)
)

export const abTableData = computed(() =>
  buildABTable(alphalensResult.value?.returns_analysis?.alpha_beta)
)

export const multiFactorICRows = computed(() => {
  if (!multiResult.value) return []
  return buildMultiFactorICRows(multiResult.value.individual_ic_stats)
})

export const symbolAutocompleteOptions = computed(() =>
  activeAsset.value === 'stock'
    ? stockSymbolOptions.value
    : activeAsset.value === 'futures'
      ? futuresSymbolOptions.value
      : optionSymbolOptions.value
)

export const symbolSelectOptions = computed(() => symbolAutocompleteOptions.value)

export const symbolPickerLabel = computed(() =>
  activeAsset.value === 'stock'
    ? '快速选择股票'
    : activeAsset.value === 'futures'
      ? '快速选择期货'
      : '快速选择期权'
)

export const multiSymbolLabel = computed(() =>
  activeAsset.value === 'stock'
    ? '股票代码池'
    : activeAsset.value === 'futures'
      ? '期货合约池'
      : '期权合约池'
)

export const multiResolvedSymbols = computed(() =>
  Array.from(new Set(multiParams.symbols.map((s) => s.trim().toUpperCase()).filter(Boolean)))
)

export const alphaResolvedSymbols = computed(() =>
  Array.from(new Set(alphaParams.symbols.map((s) => s.trim().toUpperCase()).filter(Boolean)))
)

// ── Actions ────────────────────────────────────────────────────────────

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error ? error.message : fallback
}

export async function loadSymbolOptions() {
  symbolPickerLoading.value = true
  try {
    if (activeAsset.value === 'stock' && stockSymbolOptions.value.length === 0) {
      const { easyxtApi } = await import('@/api/quant/quant-analysis')
      const result = await easyxtApi.getStockList('all', activeDataSource.value)
      const list = Array.isArray(result)
        ? result
        : Array.isArray((result as Record<string, unknown>)?.data)
          ? ((result as Record<string, unknown>).data as Record<string, unknown>[])
          : []
      stockSymbolOptions.value = mergeSymbolOptions(
        list
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          .map((item: any) => String(item?.symbol || item?.code || item?.ts_code || item || ''))
          .slice(0, 500)
      )
    }

    if (activeAsset.value === 'futures' && futuresSymbolOptions.value.length === 0) {
      const { easyxtApi } = await import('@/api/quant/quant-analysis')
      const exchanges = ['CFFEX', 'SHFE', 'DCE', 'CZCE', 'INE', 'GFEX']
      const result = await Promise.allSettled(
        exchanges.map((exchange) => easyxtApi.getFuturesList(exchange, activeDataSource.value))
      )
      const symbols = result.flatMap((entry) => {
        if (entry.status !== 'fulfilled') return []
        const list = Array.isArray(entry.value)
          ? entry.value
          : Array.isArray((entry.value as Record<string, unknown>)?.data)
            ? ((entry.value as Record<string, unknown>).data as Record<string, unknown>[])
            : []
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        return list.map((item: any) =>
          String(item?.symbol || item?.code || item?.ts_code || item || '')
        )
      })
      futuresSymbolOptions.value = mergeSymbolOptions(symbols.slice(0, 500))
    }

    if (activeAsset.value === 'options' && optionSymbolOptions.value.length === 0) {
      const { easyxtApi } = await import('@/api/quant/quant-analysis')
      const underlyings = ['510050.SH', '510300.SH', '159919.SZ']
      const result = await Promise.allSettled(
        underlyings.flatMap((underlying) =>
          ['call', 'put'].map((optType) =>
            easyxtApi.getOptionsList(underlying, optType, activeDataSource.value)
          )
        )
      )
      const symbols = result.flatMap((entry) => {
        if (entry.status !== 'fulfilled') return []
        const list = Array.isArray(entry.value)
          ? entry.value
          : Array.isArray((entry.value as Record<string, unknown>)?.data)
            ? ((entry.value as Record<string, unknown>).data as Record<string, unknown>[])
            : []
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        return list.map((item: any) =>
          String(item?.symbol || item?.code || item?.ts_code || item || '')
        )
      })
      optionSymbolOptions.value = mergeSymbolOptions(symbols.slice(0, 500))
    }
  } catch (error: unknown) {
    ElMessage.warning(getErrorMessage(error, '代码列表加载失败，可继续手动输入'))
  } finally {
    symbolPickerLoading.value = false
  }
}

/** 多因子组合分析 */
export async function runMultiFactor() {
  const symbols = multiResolvedSymbols.value
  const selectedFactors = multiSelectedFactorOptions.value

  if (symbols.length < 2) {
    ElMessage.warning('请至少输入 2 个标的代码，才能形成截面多因子分析')
    return
  }
  if (selectedFactors.length < 2) {
    ElMessage.warning('请至少选择 2 个因子')
    return
  }

  multiLoading.value = true
  multiResult.value = null
  try {
    const factorSeriesResponses = await Promise.all(
      selectedFactors.map(async (factor, index) => {
        const response = await factorApi.getRealFactorSeries({
          symbols,
          period: multiParams.period,
          count: multiParams.count,
          factor_name: factor.value,
          source: activeDataSource.value
        })
        return {
          factor,
          response,
          weight:
            multiParams.method === 'custom' ? (multiParams.customWeights[index] ?? 1.0) : undefined
        }
      })
    )

    const sharedPrices = factorSeriesResponses[0]?.response?.prices as PriceItem[]
    if (!sharedPrices?.length) throw new Error('未获取到有效行情数据')

    const factorInputs = factorSeriesResponses.map(({ factor, response, weight }) => ({
      name: factor.label,
      factorName: factor.value,
      symbol:
        typeof (factor as Record<string, unknown>).symbol === 'string'
          ? ((factor as Record<string, unknown>).symbol as string)
          : factor.value,
      sourceType: factor.sourceType,
      factors: response.factors as FactorItem[],
      weight
    }))

    const result = await factorApi.analyzeMultiFactor({
      prices: sharedPrices,
      factors: factorInputs,
      method: multiParams.method,
      quantiles: multiParams.quantiles,
      periods: [1, 5, 10],
      demeaned: true,
      group_adjust: false,
      zero_aware: false
    })

    multiResult.value = result
    ElMessage.success(
      `多因子组合分析完成（${symbols.length} 个标的 / ${selectedFactors.length} 个因子）`
    )

    // #15 修复：多因子分析完成后标记进度
    import('../core/useGlobalParams').then(({ useGlobalParams }) => {
      useGlobalParams().markStepComplete('crossSection')
    })

    await nextTick()
    renderMultiReturnsChart(multiCompositeReturnsChart.value)
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, '多因子分析失败，请检查后端服务'))
  } finally {
    multiLoading.value = false
  }
}

/** Alphalens Tear Sheet 分析 */
export async function runTearSheet() {
  const symbols = alphaResolvedSymbols.value
  if (symbols.length < 2) {
    ElMessage.warning('请至少选择 2 个标的再运行截面 Tear Sheet 分析')
    return
  }

  alphaLoading.value = true
  clearAlphalens()

  try {
    const status = await factorApi.checkStatus()
    if (!status.available) throw new Error('Alphalens 引擎不可用')

    const realSeries = await factorApi.getRealFactorSeries({
      symbols,
      period: alphaParams.period,
      count: alphaParams.count,
      factor_name: alphaParams.factorName,
      source: activeDataSource.value
    })

    const prices = Array.isArray(realSeries.prices) ? realSeries.prices : []
    const factors = Array.isArray(realSeries.factors) ? realSeries.factors : []
    if (!prices.length || !factors.length) throw new Error('未获取到有效截面因子数据')

    const result = await factorApi.runTearSheet({
      prices: prices as PriceItem[],
      factors: factors as FactorItem[],
      quantiles: alphaParams.quantiles,
      periods: alphaParams.periods.map((p) => Number(p)),
      demeaned: alphaParams.demeaned,
      group_adjust: alphaParams.group_adjust,
      zero_aware: alphaParams.zero_aware
    })

    alphalensResult.value = result
    // 从 TearSheetResult.returns_analysis.cumulative_returns 提取 event_curves
    const cumulative_returns = result.returns_analysis?.cumulative_returns || {}
    const event_curves: Record<string, Record<string, Array<{ date: string; value: number }>>> = {}
    for (const [key, values] of Object.entries(cumulative_returns)) {
      if (!key.includes('_Q')) continue
      const [bucket, quantile] = key.split('_Q')
      if (!event_curves[bucket]) event_curves[bucket] = {}
      event_curves[bucket][quantile] = values as Array<{ date: string; value: number }>
    }
    alphaEventStudyResult.value = {
      event_curves,
      quantiles: alphaParams.quantiles,
      periods: alphaParams.periods.map((p) => Number(p))
    }
    ElMessage.success(`Tear Sheet 分析完成：${realSeries.symbols?.length || symbols.length} 资产`)

    // #15 修复：截面分析完成后标记进度
    import('../core/useGlobalParams').then(({ useGlobalParams }) => {
      useGlobalParams().markStepComplete('crossSection')
    })

    await nextTick()
    renderAlphaCharts()
  } catch (error: unknown) {
    ElMessage.error(getErrorMessage(error, 'Alphalens 分析失败，请检查后端服务'))
  } finally {
    alphaLoading.value = false
  }
}

/** 兼容旧名 */
export const runAlphalensDemo = runTearSheet

/** 检查 Alphalens 引擎状态 */
export async function checkAlphaStatus() {
  try {
    const status = await factorApi.checkStatus()
    ElMessage[status.available ? 'success' : 'warning'](
      status.available ? 'Alphalens 引擎就绪 ✅' : 'Alphalens 引擎不可用，请先安装/修复后端依赖'
    )
  } catch (error: unknown) {
    ElMessage.error(`引擎状态检查失败: ${getErrorMessage(error, '未知错误')}`)
  }
}

/** 因子相关性分析 */
export { runCorrelation, toggleCorrelationFactor } from './useFactorCorrelation'

// ── Helpers ────────────────────────────────────────────────────────────

/** 渲染 Alphalens 图表（从当前状态） */
function renderAlphaCharts() {
  const ts = alphalensResult.value
  if (!ts) return
  renderAllAlphaCharts({
    icTimeseries: ts.ic_analysis?.ic_timeseries,
    quantileReturns: ts.returns_analysis?.quantile_returns as
      | Record<string, Record<string, number>>
      | undefined,
    cumulativeReturns: ts.returns_analysis?.cumulative_returns as
      | Record<string, Array<{ date: string; value: number }>>
      | undefined,
    quantileTurnover: ts.turnover_analysis?.quantile_turnover as
      | Record<
          string,
          Array<{ quantile: number; values: Array<{ date: string; turnover: number }> }>
        >
      | undefined,
    factorAutocorrelation: ts.turnover_analysis?.factor_autocorrelation as
      | Record<string, { timeseries: Array<{ date: string; autocorr: number }>; mean: number }>
      | undefined,
    eventCurves: alphaEventStudyResult.value?.event_curves
  })
}

// ── Cleanup ────────────────────────────────────────────────────────────

/** 兼容旧名：统一 resize 所有模块图表 */
export const handleResize = resizeAllAlphaCharts

export function clearAlphalens() {
  clearAlphalensCharts()
  alphalensResult.value = null
  alphaEventStudyResult.value = null
}

export function clearMultiFactor() {
  clearMultiReturnsChart()
  multiResult.value = null
  clearAlphalens()
}

export { clearCorrelation } from './useFactorCorrelation'

export function disposeCharts() {
  disposeAllAlphaCharts()
}

// ── 多因子 → 回测链路 ──────────────────────────────────────────────────

export function handleSaveAndGoBacktest() {
  const selectedFactors =
    multiParams.selectedFactors.length > 0
      ? multiParams.selectedFactors
      : alphaParams.factorName
        ? [alphaParams.factorName]
        : []

  const resolvedSymbols =
    multiResolvedSymbols.value.length > 0 ? multiResolvedSymbols.value : alphaResolvedSymbols.value

  _handleSaveAndGoBacktest({
    multiResult: multiResult.value,
    alphalensResult: alphalensResult.value,
    selectedFactors,
    symbols: resolvedSymbols,
    period: alphaParams.period,
    method: multiParams.method,
    quantiles: alphaParams.quantiles,
    forwardDays: alphaParams.periods?.[0] ?? 5,
    icSummary: icSummaryCards.value ?? undefined
  })
}

// ── Composable 入口 ────────────────────────────────────────────────────

// 全局参数同步标记（避免多次注册 watch）
let _globalParamsWatchRegistered = false

export function useMultiFactor() {
  // #11 修复：MultiFactor/Alpha 参数与全局参数同步
  if (!_globalParamsWatchRegistered) {
    _globalParamsWatchRegistered = true
    import('../core/useGlobalParams').then(({ useGlobalParams }) => {
      const { state: globalState } = useGlobalParams()
      watch(
        () => ({
          symbol: globalState.symbol,
          period: globalState.period,
          count: globalState.count
        }),
        ({ symbol, period, count }) => {
          if (symbol && !multiParams.symbols.includes(symbol)) {
            multiParams.symbols = [symbol, ...multiParams.symbols.slice(0, -1)]
          }
          if (period) multiParams.period = period
          if (count) multiParams.count = count
          // alphaParams 同步
          if (symbol && !alphaParams.symbols.includes(symbol)) {
            alphaParams.symbols = [symbol, ...alphaParams.symbols.slice(0, -1)]
          }
          if (period) alphaParams.period = period
          if (count) alphaParams.count = count
        },
        { deep: false }
      )
    })
  }

  return {
    // state
    multiParams,
    alphaParams,
    alphaChartTab,
    multiLoading,
    alphaLoading,
    correlationLoading,
    symbolPickerLoading,
    stockSymbolOptions,
    futuresSymbolOptions,
    optionSymbolOptions,
    factorCatalog,
    multiResult,
    alphalensResult,
    alphaEventStudyResult,
    correlationResult,
    correlationSelectedFactorIds,
    correlationIcThreshold,
    // chart refs
    multiReturnsChartEl,
    alphaIcChartRef,
    alphaQuantileRetRef,
    alphaCumRetRef,
    alphaTurnoverRef,
    alphaEventStudyRef,
    alphaFACRef,
    correlationMatrixRef,
    // computed
    activeAsset,
    factorList,
    builtinFactorOptions,
    libraryFactorOptions,
    multiFactorSelectionOptions,
    multiSelectedFactorOptions,
    multiCompositeReturnsChart,
    icSummaryCards,
    abTableData,
    multiFactorICRows,
    symbolSelectOptions,
    symbolPickerLabel,
    multiSymbolLabel,
    multiResolvedSymbols,
    alphaResolvedSymbols,
    correlationAvailableFactors,
    correlationFilteredFactors,
    highCorrelationPairs,
    correlationSuggestedGroups,
    // actions
    loadSymbolOptions,
    loadFactorCatalog,
    runMultiFactor,
    runTearSheet,
    runAlphalensDemo,
    checkAlphaStatus,
    runCorrelation,
    toggleCorrelationFactor,
    renderAlphaCharts,
    handleResize: resizeAllAlphaCharts,
    clearAlphalens,
    clearMultiFactor,
    clearCorrelation,
    disposeCharts,
    handleSaveAndGoBacktest,
    // formatters
    formatNum
  }
}
