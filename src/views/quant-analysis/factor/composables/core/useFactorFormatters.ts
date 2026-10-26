// ── useFactorFormatters.ts ─────────────────────────────────────────────────────
// 纯格式化函数层：数据转换、辅助计算（无状态、无 API 依赖）
// 依赖：无
// =============================================================================

import type { BatchICResultRow, MultiFactorICRow } from '../../types/factor'

// ── 公共格式化 ───────────────────────────────────────────────────────────────
export function formatNum(n: unknown): string {
  if (typeof n !== 'number') return '--'
  return n.toLocaleString()
}

// ── ECharts 安全初始化 ──────────────────────────────────────────────────────
import { echarts } from '@/plugins/echarts'

type ChartInstance = ReturnType<typeof echarts.init>

/** 安全初始化 ECharts 实例：检查 DOM 尺寸，已有实例先 dispose */
export function safeInitChart(
  el: HTMLElement | undefined,
  existing: ChartInstance | null
): ChartInstance | null {
  if (!el) return existing
  if (existing) existing.dispose()
  const { clientWidth, clientHeight } = el
  if (clientWidth > 0 && clientHeight > 0) {
    return echarts.init(el)
  }
  return existing
}

export function getICClass(ic: number | string | null | undefined): string {
  const val = ic == null ? NaN : typeof ic === 'string' ? parseFloat(ic) : ic
  if (Number.isNaN(val)) return ''
  return Math.abs(val) > 0.03 ? 'text-green-500 font-bold' : 'text-yellow-500'
}

export function getICIRClass(icir: number | string | null | undefined): string {
  const val = icir == null ? NaN : typeof icir === 'string' ? parseFloat(icir) : icir
  if (Number.isNaN(val)) return ''
  return Math.abs(val) > 0.5 ? 'text-green-500 font-bold' : 'text-yellow-500'
}

// ── IC 统计更新 ──────────────────────────────────────────────────────────────
export function updateICStats(
  stats: Record<string, unknown> | undefined,
  target: { icMean: string; icir: string; icWinRate: string; dataPoints: string }
) {
  if (!stats) return
  target.icMean = typeof stats.ic_mean === 'number' ? stats.ic_mean.toFixed(4) : '--'
  target.icir = typeof stats.icir === 'number' ? stats.icir.toFixed(4) : '--'
  target.icWinRate =
    typeof stats.ic_positive_rate === 'number' ? stats.ic_positive_rate.toFixed(1) : '--'
  target.dataPoints = typeof stats.data_points === 'number' ? String(stats.data_points) : '--'
}

/**
 * 从 TearSheetResult 提取 IC 统计（v2.0 新增）
 * 使用 tear_sheet.ic_analysis.ic_summary 的结构化数据
 */
export function updateICStatsFromTearSheet(
  ts: {
    ic_analysis?: {
      ic_summary?: Record<
        string,
        { mean: number; std: number; ir: number; positive_rate: number; n_obs: number }
      >
    }
  },
  target: { icMean: string; icir: string; icWinRate: string; dataPoints: string }
) {
  const summary = ts.ic_analysis?.ic_summary
  if (!summary) return

  // 取第一个 period 的 IC 统计
  const firstKey = Object.keys(summary)[0]
  if (!firstKey) return

  const s = summary[firstKey]
  target.icMean = typeof s.mean === 'number' ? s.mean.toFixed(4) : '--'
  target.icir = typeof s.ir === 'number' ? s.ir.toFixed(4) : '--'
  target.icWinRate = typeof s.positive_rate === 'number' ? s.positive_rate.toFixed(1) : '--'
  target.dataPoints = typeof s.n_obs === 'number' ? String(s.n_obs) : '--'
}

/**
 * 从 TearSheetResult 提取分层收益（v2.0 新增）
 * 使用 tear_sheet.returns_analysis.quantile_returns
 */
export function calculateLayerReturnsFromTearSheet(ts: {
  returns_analysis?: {
    quantile_returns?: Record<string, Record<string, number | null>>
  }
}): number[] {
  const qr = ts.returns_analysis?.quantile_returns
  if (!qr) return [0, 0, 0, 0, 0]

  // 取第一个 period 的分层收益
  const firstPeriod = Object.keys(qr)[0]
  if (!firstPeriod) return [0, 0, 0, 0, 0]

  const periodData = qr[firstPeriod]
  // 提取各分层的收益（key 可能是 "1", "2", "3" 等）
  const quantileKeys = Object.keys(periodData).sort((a, b) => Number(a) - Number(b))

  if (quantileKeys.length >= 5) {
    // 取 5 个分层
    return [0, 1, 2, 3, 4].map((i) => {
      const key = quantileKeys[i] || String(i + 1)
      const val = periodData[key]
      return typeof val === 'number' ? val * 100 : 0
    })
  }

  // 少于 5 层时，按比例映射
  return quantileKeys.map((key) => {
    const val = periodData[key]
    return typeof val === 'number' ? val * 100 : 0
  })
}

// ── 因子评分系统（A2 新增）─────────────────────────────────────────────────

export interface FactorScoringInput {
  icMean: number
  icir: number
  icWinRate: number
  turnover: number // 平均换手率 0-1
}

/**
 * 计算因子质量评分（0-100）
 * 评分公式：score = |ICIR|_norm × 40 + |IC均值|_norm × 30 + 胜率_norm × 20 + (1 - 换手惩罚) × 10
 * - |ICIR|_norm: min(|ICIR| / 2, 1) → 归一化到 [0,1]
 * - |IC均值|_norm: min(|IC| / 0.1, 1) → 归一化到 [0,1]
 * - 胜率_norm: max(胜率 - 0.5, 0) / 0.5 → 归一化到 [0,1]（只奖正向）
 * - 换手惩罚: min(turnover, 1) → 越高惩罚越大
 */
export function computeFactorQualityScore(input: FactorScoringInput): number {
  const { icMean, icir, icWinRate, turnover } = input

  const icirScore = Math.min(Math.abs(icir) / 2, 1) * 40
  const icScore = Math.min(Math.abs(icMean) / 0.1, 1) * 30
  const winRateScore = (Math.max(icWinRate - 0.5, 0) / 0.5) * 20
  const turnoverScore = Math.max(1 - Math.min(turnover, 1), 0) * 10

  return Math.round(icirScore + icScore + winRateScore + turnoverScore)
}

/**
 * 从评分获取评级
 * A: ≥75 | B: ≥55 | C: ≥35 | D: <35
 */
export function getGradeFromScore(score: number): string {
  if (score >= 75) return 'A'
  if (score >= 55) return 'B'
  if (score >= 35) return 'C'
  return 'D'
}

/** 评级对应的颜色类 */
export function getGradeColorClass(grade: string): string {
  switch (grade) {
    case 'A':
      return 'text-green-500'
    case 'B':
      return 'text-blue-500'
    case 'C':
      return 'text-yellow-500'
    default:
      return 'text-red-500'
  }
}

// ── 因子统计更新 ────────────────────────────────────────────────────────────
export function updateFactorStats(
  stats: Record<string, unknown> | undefined
): Array<{ name: string; value: string }> {
  if (!stats) return []
  return [
    { name: '计数', value: typeof stats.count === 'number' ? stats.count.toFixed(0) : '--' },
    { name: '均值', value: typeof stats.mean === 'number' ? stats.mean.toFixed(4) : '--' },
    { name: '标准差', value: typeof stats.std === 'number' ? stats.std.toFixed(4) : '--' },
    { name: '最小值', value: typeof stats.min === 'number' ? stats.min.toFixed(4) : '--' },
    { name: '25%分位', value: typeof stats.q25 === 'number' ? stats.q25.toFixed(4) : '--' },
    { name: '中位数', value: typeof stats.q50 === 'number' ? stats.q50.toFixed(4) : '--' },
    { name: '75%分位', value: typeof stats.q75 === 'number' ? stats.q75.toFixed(4) : '--' },
    { name: '最大值', value: typeof stats.max === 'number' ? stats.max.toFixed(4) : '--' }
  ]
}

// ── 所有因子概览更新 ────────────────────────────────────────────────────────
export function updateAllFactorsOverview(
  factors: Array<Record<string, unknown>>
): BatchICResultRow[] {
  return factors
    .map((f) => ({
      name: String(f.name || ''),
      factorName: typeof f.factor_name === 'string' ? f.factor_name : undefined,
      icMean: typeof f.ic_mean === 'number' ? Number(f.ic_mean.toFixed(4)) : 0,
      icir: typeof f.icir === 'number' ? Number(f.icir.toFixed(4)) : 0,
      icWinRate: typeof f.ic_positive_rate === 'number' ? Number(f.ic_positive_rate.toFixed(1)) : 0
    }))
    .filter((item) => item.name)
}

// ── 本地分层收益计算 ────────────────────────────────────────────────────────
export function calculateLayerReturnsLocal(data: Record<string, unknown>): number[] {
  const detail = Array.isArray(data.factor_detail) ? data.factor_detail : []
  const fwdReturns: number[] = detail
    .filter((f): f is Record<string, unknown> => Boolean(f) && typeof f === 'object')
    .filter((f) => f.factor != null && f.forward_return != null)
    .map((f) => Number(f.forward_return))
    .filter((value) => Number.isFinite(value))

  if (fwdReturns.length < 50) return [0, 0, 0, 0, 0]
  const sorted = [...fwdReturns].sort((a, b) => a - b)
  const n = sorted.length
  return [0, 0.2, 0.4, 0.6, 0.8].map((pct, i) => {
    const start = Math.floor(n * pct)
    const end = i < 4 ? Math.floor(n * [0.2, 0.4, 0.6, 0.8, 1][i]) : n
    const slice = sorted.slice(start, end)
    return slice.length ? (slice.reduce((a, b) => a + b, 0) / slice.length) * 100 : 0
  })
}

// ── 标的选项合并 ─────────────────────────────────────────────────────────────
export function mergeSymbolOptions(values: string[]): Array<{ label: string; value: string }> {
  return Array.from(new Set(values.map((item) => item.trim().toUpperCase()).filter(Boolean))).map(
    (value) => ({
      label: value,
      value
    })
  )
}

// ── IC 摘要卡片 ──────────────────────────────────────────────────────────────
export interface ICSummaryCard {
  label: string
  value: string
  hint: string
  bgClass: string
  hintClass: string
}

export function buildICSummaryCards(
  icSummary:
    | Record<string, { mean: number; ir: number; positive_rate: number; n_obs: number }>
    | undefined
): ICSummaryCard[] {
  if (!icSummary) return []
  const pickKey = Object.keys(icSummary)[0] || '1D'
  const s = icSummary[pickKey]
  if (!s) return []
  return [
    {
      label: `IC 均值 (${pickKey})`,
      value: s.mean.toFixed(4),
      hint: s.ir >= 0.5 ? '信噪比高' : '偏弱',
      bgClass: 'bg-blue-50 dark:bg-blue-900/20',
      hintClass: s.ir >= 0.5 ? 'text-green-500' : 'text-yellow-500'
    },
    {
      label: 'ICIR',
      value: s.ir.toFixed(4),
      hint: '',
      bgClass: 'bg-purple-50 dark:bg-purple-900/20',
      hintClass: ''
    },
    {
      label: 'IC 胜率',
      value: `${s.positive_rate.toFixed(1)}%`,
      hint: '',
      bgClass: 'bg-cyan-50 dark:bg-cyan-900/20',
      hintClass: ''
    },
    {
      label: '观测数',
      value: formatNum(s.n_obs),
      hint: '',
      bgClass: 'bg-gray-50 dark:bg-gray-800/50',
      hintClass: ''
    }
  ]
}

// ── Alpha/Beta 表格数据 ──────────────────────────────────────────────────────
export interface ABTableRow {
  period: string
  alpha: string
  beta: string
  tstat: string
  r2: string
}

export function buildABTable(
  ab:
    | Record<string, { alpha?: number; beta?: number; alpha_t_stat?: number; r_squared?: number }>
    | undefined
): ABTableRow[] {
  if (!ab) return []
  return Object.entries(ab).map(([period, v]) => ({
    period,
    alpha: (v.alpha ?? 0).toFixed(2),
    beta: (v.beta ?? 0).toFixed(3),
    tstat: (v.alpha_t_stat ?? 0).toFixed(2),
    r2: (v.r_squared ?? 0).toFixed(3)
  }))
}

// ── 多因子 IC 行 ────────────────────────────────────────────────────────────
export function buildMultiFactorICRows(
  individual_ic_stats: Record<
    string,
    Record<string, { mean?: number; ir?: number; positive_rate?: number; n_obs?: number }>
  >
): MultiFactorICRow[] {
  const rows: MultiFactorICRow[] = []
  for (const [factorName, icStats] of Object.entries(individual_ic_stats)) {
    for (const [period, stats] of Object.entries(icStats)) {
      rows.push({
        factor: factorName,
        period,
        mean: stats.mean ?? 0,
        ir: stats.ir ?? 0,
        positive_rate: stats.positive_rate ?? 0,
        n_obs: stats.n_obs ?? 0
      })
    }
  }
  return rows
}

// ── 文件下载 ────────────────────────────────────────────────────────────────
export function downloadFile(content: string, filename: string, type: string) {
  const blob = new Blob([content], { type })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
}

// ── Composable 包装器（供 index.vue 调用）────────────────────────────────────
export function useFactorFormatters() {
  return {
    formatNum,
    safeInitChart,
    getICClass,
    getICIRClass,
    updateICStats,
    updateICStatsFromTearSheet,
    updateFactorStats,
    updateAllFactorsOverview,
    calculateLayerReturnsLocal,
    calculateLayerReturnsFromTearSheet,
    mergeSymbolOptions,
    downloadFile,
    buildICSummaryCards,
    buildABTable,
    buildMultiFactorICRows,
    // v2.0 新增
    computeFactorQualityScore,
    getGradeFromScore,
    getGradeColorClass
  }
}
