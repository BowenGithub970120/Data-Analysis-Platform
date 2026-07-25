// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
// ── useSingleFactor.ts ───────────────────────────────────────────────────────
// 单因子分析 composable（状态 + 操作）
// 合并原 SingleFactorResearch + FactorAnalysisCharts 的全部数据和操作
// v3.0: 图表渲染已拆至 useICCharts
// =============================================================================

import { ref, reactive } from 'vue'
import { ElMessage } from '@/utils/element'
import { useRouter } from 'vue-router'
import { factorApi, type TearSheetResult } from '@/api/quant/factor'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { useQuantDataSource } from '@/composables/useQuantDataSource'
import { strategyApi } from '@/api/quant/strategy'
import { quantEventBus } from '@/store/modules/quant-event-bus'
import {
  updateICStatsFromTearSheet,
  updateFactorStats,
  updateAllFactorsOverview,
  calculateLayerReturnsFromTearSheet,
  calculateLayerReturnsLocal,
  computeFactorQualityScore,
  getGradeFromScore
} from '../core/useFactorFormatters'
import type { FactorStatRow, BatchICResultRow } from '../../types/factor'
import {
  factorCatalog,
  factorList,
  factorCatalogLabel,
  loadFactorCatalog
} from '../core/useFactorState'
import { loadStockPicks, clearStockPicks, stockPicks, stockPicksLoading } from './useStockPicker'
import { setAnalysisCache } from '../core/useAnalysisCache'
import {
  handleExportReport as _handleExportReport,
  handleSaveFactor as _handleSaveFactor,
  handleSaveFactorAndGoBacktest as _handleSaveFactorAndGoBacktest
} from './useFactorExport'
import {
  klineChartRef,
  icChartRef,
  layerChartRef,
  renderAllCharts,
  resizeAllCharts,
  disposeAllCharts
} from './useICCharts'

// Re-export 共享单例，供 index.vue 等消费者直接 import
export { factorList, factorCatalogLabel, loadFactorCatalog }
export { stockPicks, stockPicksLoading }
// Re-export 图表 ref 和操作，供 SingleFactorPanel 直接使用
export {
  klineChartRef,
  icChartRef,
  layerChartRef,
  resizeAllCharts as handleResize,
  disposeAllCharts as disposeCharts
}

const { activeDataSource } = useQuantDataSource()

// ── State ──────────────────────────────────────────────────────────────

export const params = reactive({
  symbol: '000001.SZ',
  period: '1d',
  count: 250,
  forwardDays: 5,
  factorName: 'alpha001'
})

export const loading = ref(false)

// 数据
export const klineData = ref<Record<string, unknown>[]>([])
export const factorValues = ref<number[]>([])
export const icSeries = ref<number[]>([])
export const layerReturnsData = ref<number[]>([])
export const factorStats = ref<FactorStatRow[]>([])
export const allFactorsOverview = ref<BatchICResultRow[]>([])

// IC 统计
export const icStats = reactive({
  icMean: '--',
  icir: '--',
  icWinRate: '--',
  dataPoints: '--'
})

// ── v2.0 新增：因子评分 ──────────────────────────────────────────
export const qualityScore = ref<number | null>(null)
export const qualityGrade = ref<string>('--')
export const lastTearSheet = ref<TearSheetResult | null>(null)
export const nPeers = ref(0)
export const peerSymbols = ref<string[]>([])

// 图表 Tab
export const activeChartTab = ref('kline')

// ── Actions ────────────────────────────────────────────────────────────

export async function loadData() {
  const dsStore = useQuantDataSourceStore()
  const hasCsv = dsStore.activeDataSource === 'csv' && dsStore.csvPath
  if (!params.symbol && !hasCsv) {
    ElMessage.warning('请输入股票代码')
    return
  }

  loading.value = true
  try {
    const result = await factorApi.analyzeSingle({
      symbol: params.symbol || 'CSV_UPLOAD',
      factor_name: params.factorName,
      period: params.period,
      count: params.count,
      forward_days: params.forwardDays,
      quantiles: 5,
      periods: [1, 5, 10],
      source: activeDataSource.value,
      n_peers: 20,
      ...(hasCsv ? { source: 'csv' } : {})
    })

    if (!result) {
      ElMessage.error('后端返回数据为空，请检查服务状态')
      return
    }

    // ── 1. K线数据 ──────────────────────────────────────────────
    klineData.value = Array.isArray(result.kline) ? result.kline : []

    // ── 2. 因子值 ──────────────────────────────────────────────
    factorValues.value = (result.factor_values || [])
      .map((v) => (v !== null ? Number(v) : NaN))
      .filter(Number.isFinite)

    // ── 3. 截面信息 ────────────────────────────────────────────
    nPeers.value = result.n_peers || 0
    peerSymbols.value = result.peer_symbols || []

    // 降级模式提示
    if (result.cross_section_mode === 'degraded') {
      ElMessage.warning({
        message: `截面标的不足（${nPeers.value} 只），已降级为单标的统计模式，IC/分层收益可能不完整`,
        duration: 6000
      })
    }

    // ── 4. Tear Sheet 解析（IC/收益/换手）──────────────────────
    const ts = result.tear_sheet
    lastTearSheet.value = ts || null

    if (ts) {
      updateICStatsFromTearSheet(ts, icStats)

      const icTs = ts.ic_analysis?.ic_timeseries
      const firstPeriodKey = icTs ? Object.keys(icTs)[0] : undefined
      icSeries.value =
        firstPeriodKey && icTs?.[firstPeriodKey] ? icTs[firstPeriodKey].map((d) => d.value) : []

      layerReturnsData.value = calculateLayerReturnsFromTearSheet(ts)
    } else {
      const icStatsData = result.factor_stats as Record<string, unknown> | undefined
      icSeries.value = Array.isArray((icStatsData as Record<string, unknown>)?.rolling_ic)
        ? ((icStatsData as Record<string, unknown>).rolling_ic as number[])
        : []
      layerReturnsData.value = calculateLayerReturnsLocal({
        factor_detail: (result.factor_values || []).map((v, i) => ({
          factor: v,
          forward_return: null
        }))
      })
    }

    // ── 5. 因子统计 ─────────────────────────────────────────────
    factorStats.value = updateFactorStats(
      result.factor_stats as Record<string, unknown> | undefined
    )
    allFactorsOverview.value = updateAllFactorsOverview(
      Array.isArray(result.all_factors) ? (result.all_factors as Record<string, unknown>[]) : []
    )

    // ── 6. 因子评分（使用后端统一评分，v2.1 统一公式）──────────────────────
    const backendScore = (result as Record<string, unknown>).quality_score
    const backendGrade = (result as Record<string, unknown>).quality_grade
    if (typeof backendScore === 'number') {
      qualityScore.value = backendScore
      qualityGrade.value =
        typeof backendGrade === 'string' ? backendGrade : getGradeFromScore(backendScore)
    } else {
      // 降级：后端未返回评分时前端计算
      const score = computeFactorQualityScore({
        icMean: parseFloat(icStats.icMean) || 0,
        icir: parseFloat(icStats.icir) || 0,
        icWinRate: parseFloat(icStats.icWinRate) / 100 || 0,
        turnover: ts?.turnover_analysis?.factor_autocorrelation
          ? (Object.values(ts.turnover_analysis.factor_autocorrelation)[0]?.mean ?? 0.5)
          : 0.5
      })
      qualityScore.value = score
      qualityGrade.value = getGradeFromScore(score)
    }

    // ── 7. 选股输出（A4 新增）──────────────────────────────────
    await loadStockPicks(result, {
      factorName: params.factorName,
      period: params.period,
      count: params.count
    })

    // ── 8. 渲染图表 ─────────────────────────────────────────────
    renderAllCharts({
      klineData: klineData.value,
      factorValues: factorValues.value,
      icSeries: icSeries.value,
      layerReturnsData: layerReturnsData.value,
      factorName: params.factorName
    })
    // #15 修复：单因子分析完成后标记进度
    import('../core/useGlobalParams').then(({ useGlobalParams }) => {
      useGlobalParams().markStepComplete('single')
    })
    // #3 修复：写入跨面板分析缓存，供 AdvancedPanel 等消费
    setAnalysisCache({
      params: {
        symbol: params.symbol,
        factorName: params.factorName,
        period: params.period,
        count: params.count
      },
      icSeries: icSeries.value,
      icMean: parseFloat(icStats.icMean) || 0,
      icir: parseFloat(icStats.icir) || 0,
      qualityScore: qualityScore.value,
      qualityGrade: qualityGrade.value
    })
  } catch (error: unknown) {
    ElMessage.error(error instanceof Error ? error.message : '加载失败，请检查后端服务')
  } finally {
    loading.value = false
  }
}

export function handleViewFactorIC(row: { factorName?: string; name: string }) {
  params.factorName = row.factorName || row.name
  loadData()
}

/** 构建单因子导出上下文 */
function buildExportContext() {
  return {
    params: { ...params },
    icStats: { ...icStats },
    factorStats: factorStats.value,
    icSeries: icSeries.value,
    layerReturnsData: layerReturnsData.value,
    qualityScore: qualityScore.value,
    qualityGrade: qualityGrade.value,
    stockPicks: stockPicks.value
  }
}

export function handleExportReport(command: 'pdf' | 'csv' | 'json') {
  _handleExportReport(command, buildExportContext())
}

export function handleSaveFactor() {
  _handleSaveFactor(buildExportContext())
}

export function handleSaveFactorAndGoBacktest() {
  _handleSaveFactorAndGoBacktest(buildExportContext())
}

/** 将当前单因子分析结果导出为策略草稿，跳转到策略页面（T10） */
export async function handleExportToStrategy() {
  try {
    const factorName = params.factorName
    const score = qualityScore.value !== null ? qualityScore.value.toFixed(1) : 'N/A'
    const icir = parseFloat(icStats.icir) || 0
    const icMean = parseFloat(icStats.icMean) || 0

    // 生成策略桩代码
    const stubCode = `# -*- coding: utf-8 -*-
# 策略: 因子「${factorName}」导出
# 来源: 单因子分析
# 因子评分: ${score} | ICIR: ${icir.toFixed(3)} | IC均值: ${icMean.toFixed(4)}

class ${factorName.replace(/[^a-zA-Z0-9]/g, '_')}_Strategy:
    """
    基于因子 ${factorName} 的单因子策略
    因子质量评分: ${score}
    ICIR: ${icir.toFixed(3)}
    IC均值: ${icMean.toFixed(4)}
    """

    # 因子名称
    factor_name = "${factorName}"
`

    const newStrategy = await strategyApi.create({
      name: `因子导出: ${factorName}`,
      description: `从单因子分析导出。评分: ${score}，ICIR: ${icir.toFixed(3)}`,
      code: stubCode,
      tags: ['from-factor', 'single-factor'],
      params: {
        factor_name: factorName,
        period: params.period,
        count: params.count,
        forward_days: params.forwardDays,
        quality_score: qualityScore.value,
        icir: icir,
        ic_mean: icMean
      }
    })

    quantEventBus.emit('factorToStrategy', {
      factorName: factorName,
      factorExpression: stubCode,
      factorParams: {
        period: params.period,
        count: params.count,
        forwardDays: params.forwardDays
      }
    })

    ElMessage.success(`策略草稿「${newStrategy.name}」已创建`)
    const router = useRouter()
    await router.push({
      path: '/quant-analysis/strategy',
      query: { fromFactor: newStrategy.id }
    })
  } catch (error) {
    ElMessage.error(
      '导出策略失败: ' + (error instanceof Error ? error.message : '未知错误')
    )
  }
}

// ── Cleanup ────────────────────────────────────────────────────────────

export function clearData() {
  klineData.value = []
  factorValues.value = []
  icSeries.value = []
  factorStats.value = []
  allFactorsOverview.value = []
  layerReturnsData.value = []
  icStats.icMean = '--'
  icStats.icir = '--'
  icStats.icWinRate = '--'
  icStats.dataPoints = '--'
  qualityScore.value = null
  qualityGrade.value = '--'
  lastTearSheet.value = null
  clearStockPicks()
  nPeers.value = 0
  peerSymbols.value = []
}

// ── Composable 入口 ────────────────────────────────────────────────────

export function useSingleFactor() {
  return {
    // state
    params,
    loading,
    klineData,
    factorValues,
    icSeries,
    layerReturnsData,
    factorStats,
    allFactorsOverview,
    icStats,
    factorCatalog,
    activeChartTab,
    // v2.0 新增
    qualityScore,
    qualityGrade,
    lastTearSheet,
    stockPicks,
    stockPicksLoading,
    nPeers,
    peerSymbols,
    // chart refs
    klineChartRef,
    icChartRef,
    layerChartRef,
    // computed
    factorList,
    factorCatalogLabel,
    // actions
    loadData,
    handleViewFactorIC,
    handleExportReport,
    handleSaveFactor,
    handleSaveFactorAndGoBacktest,
    handleExportToStrategy,
    loadFactorCatalog,
    renderCharts: () =>
      renderAllCharts({
        klineData: klineData.value,
        factorValues: factorValues.value,
        icSeries: icSeries.value,
        layerReturnsData: layerReturnsData.value,
        factorName: params.factorName
      }),
    handleResize: resizeAllCharts,
    clearData,
    disposeCharts: disposeAllCharts
  }
}
