// ── useFactorExport.ts ─────────────────────────────────────────────────
// 因子导出与回测跳转 composable
// 合并 useSingleFactor 和 useMultiFactor 中的导出逻辑
// =============================================================================

import { ElMessage } from '@/utils/element'
import { useRouter } from 'vue-router'
import { factorApi } from '@/api/quant/factor'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { useQuantFactorStore } from '@/store/modules/quant-factor'
import { useQuantDataSource } from '@/composables/useQuantDataSource'
import { downloadFile } from '../core/useFactorFormatters'
import { activeAsset } from '../core/useFactorState'
import type { FactorStatRow, StockPickRow } from '../../types/factor'

const { activeDataSource } = useQuantDataSource()

// ── 单因子导出 ────────────────────────────────────────────────────────

interface SingleFactorExportContext {
  params: { factorName: string; symbol: string; period: string; forwardDays: number }
  icStats: { icMean: string; icir: string; icWinRate: string; dataPoints: string }
  factorStats: FactorStatRow[]
  icSeries: number[]
  layerReturnsData: number[]
  qualityScore: number | null
  qualityGrade: string
  stockPicks: StockPickRow[]
}

/** 导出报告（PDF/CSV/JSON） */
export function handleExportReport(
  command: 'pdf' | 'csv' | 'json',
  ctx: SingleFactorExportContext
) {
  if (ctx.factorStats.length === 0) {
    ElMessage.warning('暂无数据可导出')
    return
  }

  if (command === 'json') {
    const data = {
      factorName: ctx.params.factorName,
      symbol: ctx.params.symbol,
      stats: ctx.factorStats,
      icSeries: ctx.icSeries,
      layerReturns: ctx.layerReturnsData,
      exportTime: new Date().toISOString()
    }
    downloadFile(
      JSON.stringify(data, null, 2),
      `factor_report_${Date.now()}.json`,
      'application/json'
    )
    ElMessage.success('报告已导出')
    return
  }

  if (command === 'csv') {
    const headers = ['统计量', '值']
    const rows = ctx.factorStats.map((s) => [s.name, s.value])
    const csv = [headers, ...rows].map((r) => r.map((c) => `"${c}"`).join(',')).join('\n')
    downloadFile(csv, `factor_stats_${Date.now()}.csv`, 'text/csv')
    ElMessage.success('报告已导出')
    return
  }

  // PDF export
  factorApi
    .exportPDF({
      factor_name: ctx.params.factorName,
      symbol: ctx.params.symbol,
      period: ctx.params.period,
      ic_stats: {
        ic_mean: parseFloat(ctx.icStats.icMean),
        icir: parseFloat(ctx.icStats.icir),
        ic_win_rate: parseFloat(ctx.icStats.icWinRate),
        data_points: parseFloat(ctx.icStats.dataPoints)
      },
      factor_stats: ctx.factorStats,
      ic_series: ctx.icSeries
    })
    .then((result) => {
      const binary = window.atob(result.pdf_base64)
      const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0))
      const blob = new Blob([bytes], { type: 'application/pdf' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = result.filename
      link.click()
      URL.revokeObjectURL(url)
      ElMessage.success('PDF 报告已导出')
    })
    .catch((error: unknown) => {
      ElMessage.error(error instanceof Error ? error.message : 'PDF 导出失败')
    })
}

/** 保存单因子到因子库 */
function persistCurrentFactorToLibrary(ctx: SingleFactorExportContext): boolean {
  if (!ctx.icStats.icMean || ctx.icStats.icMean === '--') return false

  const strategyStore = useQuantStrategyStore()
  const factorStore = useQuantFactorStore()
  const dsStore = useQuantDataSourceStore()
  const linkedStrategy = strategyStore.selectedResearchStrategy
  const icMeanValue = parseFloat(ctx.icStats.icMean)
  const icIRValue = parseFloat(ctx.icStats.icir)
  const winRateValue = parseFloat(ctx.icStats.icWinRate) / 100
  const researchConclusion =
    Math.abs(icMeanValue) > 0.03 && Math.abs(icIRValue) > 0.5
      ? '该因子在当前样本下具备较强区分度，可优先纳入策略假设验证。'
      : '该因子在当前样本下稳定性一般，建议继续做批量 IC 或更换样本复核。'

  const existingFactor = factorStore.factorLibrary.find(
    (f) =>
      f.assetType === dsStore.activeAsset &&
      f.name === ctx.params.factorName &&
      f.symbol === ctx.params.symbol &&
      f.period === ctx.params.period &&
      f.forwardDays === ctx.params.forwardDays
  )

  const payload = {
    name: ctx.params.factorName,
    description: ctx.params.factorName,
    assetType: dsStore.activeAsset,
    symbol: ctx.params.symbol,
    period: ctx.params.period,
    forwardDays: ctx.params.forwardDays,
    paramsSnapshot: { ...ctx.params },
    linkedStrategyId: linkedStrategy?.id,
    linkedStrategyName: linkedStrategy?.name,
    researchConclusion,
    icMean: icMeanValue,
    icIR: icIRValue,
    icStd: 0,
    winRate: winRateValue,
    icSeries: ctx.icSeries,
    timestamps: [],
    qualityScore: ctx.qualityScore ?? undefined,
    qualityGrade: ctx.qualityGrade !== '--' ? ctx.qualityGrade : undefined,
    topStocks: ctx.stockPicks.filter((s) => s.group === 'top').map((s) => s.symbol),
    stockPicks:
      ctx.stockPicks.length > 0
        ? ctx.stockPicks.map((s) => ({
            symbol: s.symbol,
            score: s.score,
            rank: s.rank,
            group: s.group
          }))
        : undefined
  }

  if (existingFactor?.id) {
    factorStore.updateFactor(existingFactor.id, payload)
  } else {
    factorStore.addFactor(payload)
  }

  return true
}

/** 保存因子到因子库 */
export function handleSaveFactor(ctx: SingleFactorExportContext) {
  if (!persistCurrentFactorToLibrary(ctx)) {
    ElMessage.warning('请先加载因子数据')
    return
  }
  ElMessage.success(
    useQuantStrategyStore().selectedResearchStrategy
      ? '因子已保存，并已回写到当前策略的研究关联中'
      : '因子已保存到因子库'
  )
}

/** 保存单因子并跳转回测 */
export function handleSaveFactorAndGoBacktest(ctx: SingleFactorExportContext) {
  if (!persistCurrentFactorToLibrary(ctx)) {
    ElMessage.warning('请先加载因子数据')
    return
  }

  const presetId = `sf-${Date.now()}`
  const preset = {
    type: 'single' as const,
    factorName: ctx.params.factorName,
    symbol: ctx.params.symbol,
    period: ctx.params.period,
    forwardDays: ctx.params.forwardDays,
    qualityScore: ctx.qualityScore,
    qualityGrade: ctx.qualityGrade,
    topStocks: ctx.stockPicks.filter((s) => s.group === 'top').map((s) => s.symbol),
    savedAt: new Date().toISOString()
  }
  localStorage.setItem(`factor-preset-${presetId}`, JSON.stringify(preset))

  try {
    const router = useRouter()
    router.push({ path: '/quant-analysis/backtest', query: { preset: presetId } })
    ElMessage.success('因子已保存，正在跳转到回测页面...')
  } catch (error: unknown) {
    console.error('[useFactorExport->router] error:', error)
    const queryStr = new URLSearchParams({ preset: presetId }).toString()
    window.location.hash = `/quant-analysis/backtest?${queryStr}`
    ElMessage.success('因子已保存，正在跳转到回测页面...')
  }
}

// ── 多因子导出 ────────────────────────────────────────────────────────

interface MultiFactorExportContext {
  multiResult: unknown
  alphalensResult: unknown
  selectedFactors: string[]
  symbols: string[]
  period: string
  method: string
  quantiles: number
  forwardDays: number
  icSummary?: Array<{ label: string; value: unknown }>
}

/** 保存多因子分析参数并跳转到回测页面 */
export function handleSaveAndGoBacktest(ctx: MultiFactorExportContext) {
  if (!ctx.multiResult && !ctx.alphalensResult) {
    ElMessage.warning('请先运行多因子分析或截面分析')
    return
  }

  const factorStore = useQuantFactorStore()
  const selectedFactors = ctx.selectedFactors

  if (selectedFactors.length === 0) {
    ElMessage.warning('未选择任何因子')
    return
  }

  for (const factorName of selectedFactors) {
    const existing = factorStore.factorLibrary.find(
      (f) => f.name === factorName && f.assetType === activeAsset.value
    )
    if (!existing) {
      const icVal = ctx.icSummary?.[0]?.value
      const parsedIc = icVal != null ? parseFloat(String(icVal)) : 0
      factorStore.addFactor({
        name: factorName,
        assetType: activeAsset.value,
        icMean: isNaN(parsedIc) ? 0 : parsedIc,
        icIR: 0,
        icStd: 0,
        winRate: 0,
        icSeries: [],
        timestamps: []
      })
    }
  }

  const presetId = `mf-${Date.now()}`
  const preset = {
    type: 'multi' as const,
    factors: selectedFactors,
    symbols: ctx.symbols,
    period: ctx.period,
    method: ctx.method,
    quantiles: ctx.quantiles,
    forwardDays: ctx.forwardDays,
    icSummary: ctx.icSummary?.reduce(
      (acc, c) => ({ ...acc, [c.label]: c.value }),
      {} as Record<string, unknown>
    ),
    savedAt: new Date().toISOString()
  }
  localStorage.setItem(`factor-preset-${presetId}`, JSON.stringify(preset))

  try {
    const router = useRouter()
    router.push({ path: '/quant-analysis/backtest', query: { preset: presetId } })
    ElMessage.success('多因子分析结果已保存，正在跳转到回测页面...')
  } catch (error: unknown) {
    console.error('[useFactorExport->router] error:', error)
    ElMessage.error('跳转回测页面失败')
  }
}

// ── Composable 入口 ────────────────────────────────────────────────────

export function useFactorExport() {
  return {
    handleExportReport,
    handleSaveFactor,
    handleSaveFactorAndGoBacktest,
    handleSaveAndGoBacktest
  }
}
