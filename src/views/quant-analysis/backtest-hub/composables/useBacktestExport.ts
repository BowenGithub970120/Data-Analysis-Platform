/**
 * useBacktestExport
 * 职责：导出评价数据 / 完整报告 / 对比报告 / 远程报告（HTML / Excel / PDF）
 *
 * 参数封装为 Options 对象，避免 15 个独立参数的顺序依赖问题
 */
import { computed } from 'vue'
import { ElMessage } from '@/utils/element'
import { useQuantSharedStore } from '@/store/modules/quant-shared'
import { authFetch } from '@/utils/http/auth-fetch'
import type { ComputedRef, Ref } from 'vue'
import type { BacktestResult } from '@/types/quant-analysis'
import { formatPercent } from './useBacktestMetrics'
import { performanceApi } from '@/api/quant/performance'

/** 卡片展示项（统一 label/value/hint/tone 结构） */
interface InsightCard {
  label: string
  value: string
  hint: string
  tone: string
}

/** 最后一次运行的摘要 */
interface LastRunSummary {
  mode: string
  strategyName: string
  count: number
  avgReturn: number
  winRate: number
  bestSymbol: string
  worstSymbol: string
}

/** 回撤周期 */
interface DrawdownPeriod {
  start: string
  valley: string
  recovery: string
  drawdown: number
  duration: number
  rank?: number
}

export interface UseBacktestExportOptions {
  latestBacktestResult: ComputedRef<BacktestResult | null>
  resultSourceText: ComputedRef<string>
  lastRunSummary: Ref<LastRunSummary | null>
  batchHeadline: ComputedRef<Record<string, unknown>>
  monthlyReturnRows: ComputedRef<Array<Record<string, number | string>>>
  yearlySummaryRows: ComputedRef<
    Array<{
      year: unknown
      return: number
      volatility: number
      bestMonth: string
      worstMonth: string
    }>
  >
  drawdownPeriods: ComputedRef<DrawdownPeriod[]>
  tradeInsightCards: ComputedRef<InsightCard[]>
  riskExtensionCards: ComputedRef<InsightCard[]>
  optimizationSortedRows: ComputedRef<Array<Record<string, unknown>>>
  optimizationRobustnessScore: ComputedRef<string>
  optimizationObjective: Ref<string>
  capacityAnalysis: Ref<Record<string, unknown> | null>
  roundTripAnalysis: Ref<Record<string, unknown> | null>
  attributionAnalysis: Ref<Record<string, unknown> | null>
}

export function useBacktestExport(options: UseBacktestExportOptions) {
  const {
    latestBacktestResult,
    resultSourceText,
    lastRunSummary,
    batchHeadline,
    monthlyReturnRows,
    yearlySummaryRows,
    drawdownPeriods,
    tradeInsightCards,
    riskExtensionCards,
    optimizationSortedRows,
    optimizationRobustnessScore,
    optimizationObjective,
    capacityAnalysis,
    roundTripAnalysis,
    attributionAnalysis
  } = options
  const sharedStore = useQuantSharedStore()
  const evalData = computed(() => sharedStore.evalData)

  const exportEvalData = () => {
    if (!evalData.value) return
    const headers = ['日期', '收益率']
    const rows =
      evalData.value?.timestamps.map((t: string, i: number) => [
        t,
        ((evalData.value?.returns[i] || 0) * 100).toFixed(4) + '%'
      ]) || []
    const csv = [headers, ...rows]
      .map((row) => row.map((cell: string) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `eval_data_${Date.now()}.csv`
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success('评价数据已导出')
  }

  const exportFullAnalysisReport = () => {
    if (!latestBacktestResult.value) return
    const report = {
      generatedAt: new Date().toISOString(),
      source: resultSourceText.value,
      overview: lastRunSummary.value,
      latestResult: latestBacktestResult.value,
      batchSummary: batchHeadline.value,
      monthlyReturns: monthlyReturnRows.value,
      yearlySummary: yearlySummaryRows.value,
      drawdownPeriods: drawdownPeriods.value,
      tradeInsights: tradeInsightCards.value,
      riskExtensions: riskExtensionCards.value,
      optimization: {
        total: optimizationSortedRows.value.length,
        robustness: optimizationRobustnessScore.value,
        objective: optimizationObjective.value,
        results: optimizationSortedRows.value
      },
      advancedPerformance: {
        capacity: capacityAnalysis.value,
        roundTrip: roundTripAnalysis.value,
        attribution: attributionAnalysis.value
      }
    }
    void exportRemoteReport(report, 'json')
  }

  const exportRemoteReport = async (
    report: Record<string, unknown>,
    format: 'json' | 'html' | 'excel' | 'pdf'
  ) => {
    if (format === 'json') {
      const blob = new Blob([JSON.stringify(report, null, 2)], {
        type: 'application/json;charset=utf-8'
      })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `backtest_analysis_${Date.now()}.json`
      link.click()
      URL.revokeObjectURL(url)
      ElMessage.success('全量分析报告已导出')
      return
    }
    try {
      const res = await authFetch('/api/reports/export', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ backtest_result: report.latestResult || report, format })
      })
      if (!res.ok) {
        const err = await res.json().catch(() => null)
        throw new Error(err?.detail || err?.message || `HTTP ${res.status}`)
      }
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `backtest_report_${Date.now()}.${format === 'excel' ? 'xlsx' : format}`
      link.click()
      URL.revokeObjectURL(url)
      ElMessage.success(`回测${format.toUpperCase()}报告已导出`)
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '报告导出失败')
    }
  }

  const exportCompareResults = (compareResults: BacktestResult[]) => {
    if (!compareResults.length) return
    const headers = ['标的', '策略', '总收益', '年化收益', '最大回撤', '夏普比率', '胜率']
    const rows = compareResults.map((r) => [
      r.stockCode || '',
      r.strategyName || '',
      formatPercent(r.totalReturn),
      formatPercent(r.annualReturn),
      formatPercent(r.maxDrawdown),
      r.sharpeRatio.toFixed(2),
      (r.winRate * 100).toFixed(0) + '%'
    ])
    const csv = [headers, ...rows]
      .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
      .join('\n')
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `compare_report_${Date.now()}.csv`
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success('对比报告已导出')
  }

  const exportPerformanceReport = async () => {
    if (!latestBacktestResult.value) return
    try {
      const initialCapital = (sharedStore.sharedBacktestParams as Record<string, unknown>)
        ?.initialCapital as number | undefined
      const report = await performanceApi.report(
        latestBacktestResult.value as unknown as Record<string, unknown>,
        { initialCapital }
      )
      const blob = new Blob([JSON.stringify(report, null, 2)], {
        type: 'application/json;charset=utf-8'
      })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `performance_report_${Date.now()}.json`
      link.click()
      URL.revokeObjectURL(url)
      ElMessage.success('绩效分析报告已导出')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '绩效分析导出失败')
    }
  }

  return {
    exportEvalData,
    exportFullAnalysisReport,
    exportRemoteReport,
    exportCompareResults,
    exportPerformanceReport
  }
}
