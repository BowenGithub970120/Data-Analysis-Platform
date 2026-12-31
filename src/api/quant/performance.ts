/**
 * 绩效分析 API（前端客户端）
 * 对接后端 /api/performance/* 路由（Pyfolio 集成）
 */

import { createApi, createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { BacktestResult as EngineBacktestResult } from './backtrader'

interface NormalizedTradeRecord {
  date: string
  side: string
  price: number
  volume: number
  amount?: number
  commission?: number
  pnl?: number
  pnl_rate?: number
}

interface NormalizedBacktestResult {
  equity_curve: Array<{ date: string; value: number }>
  trades?: NormalizedTradeRecord[]
  benchmark_equity?: Array<{ date: string; value: number }>
}

const { post: req, get } = createApi(API_PREFIX.PERFORMANCE)
/** V0.3 / D5：/compare 的 missing/total 与 data 同级，必须用 raw 客户端取完整信封 */
const rawPost = createRawApi(API_PREFIX.PERFORMANCE).post

// ── 数据模型 ──────────────────────────────────────────────────────────────

export interface PerfMetrics {
  total_return: number | null
  annual_return: number | null
  sharpe_ratio: number | null
  calmar_ratio: number | null
  sortino_ratio: number | null
  omega_ratio: number | null
  max_drawdown: number | null
  max_drawdown_duration: number | null
  volatility: number | null
  alpha: number | null
  beta: number | null
  information_ratio: number | null
  /** 日收益 > 0 的占比（上涨日占比）；与引擎「交易胜率」不是同一指标 */
  positive_day_ratio?: number | null
  /** @deprecated 兼容旧后端：绩效层 win_rate 实为上涨日占比，请用 positive_day_ratio */
  win_rate: number | null
  avg_win: number | null
  avg_loss: number | null
  skewness: number | null
  kurtosis: number | null
  var_95: number | null
  cvar_95: number | null
  tail_ratio: number | null
  downside_volatility: number | null
}

/** ECharts option 对象（透传给前端 echarts.setOption） */
export type EChartsCoreOption = Record<string, unknown>

export interface TearSheets {
  returns?: {
    cum_chart: EChartsCoreOption
    monthly_heatmap: EChartsCoreOption
  }
  drawdown?: {
    drawdown_chart: EChartsCoreOption
    top_drawdowns: Array<{
      peak_date: string
      trough_date: string
      recovery_date: string
      max_drawdown: number
      duration_days: number
    }>
  }
  rolling?: {
    rolling_sharpe?: EChartsCoreOption
    rolling_beta?: EChartsCoreOption
    rolling_vol?: EChartsCoreOption
    rolling_drawdown?: EChartsCoreOption
  }
  positions?: {
    position_pie?: EChartsCoreOption
  }
  transactions?: {
    pnl_histogram?: EChartsCoreOption
    trade_timeline?: EChartsCoreOption
  }
  ability?: {
    alpha_attribution_chart?: EChartsCoreOption
    message?: string
  }
  risk?: {
    risk_metrics: PerfMetrics
    risk_radar: EChartsCoreOption
    return_distribution: EChartsCoreOption
  }
}

export interface PerformanceReport {
  metrics: PerfMetrics
  tearsheets: TearSheets
}

export interface CapacityAnalysisResult {
  summary: {
    avg_daily_dollars: number
    p95_participation: number
    estimated_capacity_dollars: number
    capacity_score: number
    capacity_band: string
  }
  participation_chart?: EChartsCoreOption
  stress_capacity_chart?: EChartsCoreOption
  meta?: {
    returns_points: number
    transaction_count: number
  }
  message?: string
}

export interface RoundTripAnalysisResult {
  summary?: {
    round_trip_count: number
    win_rate: number
    avg_holding_days: number
    avg_pnl: number
  }
  trips?: Array<Record<string, unknown>>
  holding_days_chart?: EChartsCoreOption
  pnl_scatter?: EChartsCoreOption
  message?: string
}

export interface AttributionAnalysisResult {
  summary?: {
    total_return: number
    benchmark_total_return: number
    alpha: number
    beta: number
    information_ratio: number
    turnover_drag: number
    commission_cost: number
    decomposition?: string
  }
  waterfall?: Array<{ name: string; value: number }>
  waterfall_chart?: EChartsCoreOption
  message?: string
}

// ── 绩效摘要 / 回测对比 / 因子表现 ───────────────────────────────────────

export interface PerformanceSummary {
  total_return: number
  /** V0.3：/summary 信封补齐的命中统计（可选，兼容旧后端） */
  total?: number
  missing?: string[]
  annual_return: number
  sharpe_ratio: number
  max_drawdown: number
  win_rate: number
  profit_loss_ratio: number
  total_trades: number
}

/** V0.3 / D5：/compare 完整信封，createApi 会把 data 抽走、丢掉同级 missing */
export interface BacktestCompareEnvelope {
  data: BacktestComparisonItem[]
  total?: number
  missing?: string[]
}

export interface BacktestComparisonItem {
  id: string
  name: string
  strategy_name: string
  symbol: string
  start_date: string
  end_date: string
  metrics: PerformanceSummary
  equity_curve: Array<{ date: string; value: number }> | number[]
}

export interface FactorPerformanceItem {
  factor_name: string
  ic_mean: number
  ic_std: number
  icir: number
  rank_ic_mean: number
  cumulative_return: number
  period: string
}

// ── 请求构造工具 ─────────────────────────────────────────────────────────

// 交易记录（用于归一化）
interface TradeRecord {
  date?: string
  datetime?: string
  side?: string
  direction?: string
  price?: number
  volume?: number
  size?: number
  amount?: number
  commission?: number
  pnl?: number
  pnl_rate?: number
}

// 回测结果（可能是 snake 或 camel 格式）
type BacktestResultInput = EngineBacktestResult | Record<string, unknown>

/**
 * 净值曲线与日期序列对齐。
 * 引擎的 equityCurve 常含「初始资金点」，比 timestamps 多 1；此前直接按索引取
 * timestamps[index] 会得到 undefined，JSON 序列化时 date 键被省略，后端 Pydantic
 * 报 422 "Field required" —— empyrical 口径因此永远拿不到，前端只能走回落口径。
 * 这里为多出的初始点补「首个交易日前一天」，日期不足时按 1 天递推补齐。
 */
function alignEquityCurve(
  values: number[],
  timestamps: string[]
): Array<{ date: string; value: number }> {
  const dates = [...timestamps]
  if (values.length > dates.length && dates.length > 0) {
    const first = Date.parse(dates[0])
    dates.unshift(
      Number.isFinite(first) ? new Date(first - 86400000).toISOString().slice(0, 10) : dates[0]
    )
  }
  let last = dates[dates.length - 1] || ''
  return values.map((value, index) => {
    let date = dates[index]
    if (!date) {
      const t = Date.parse(last)
      last = Number.isFinite(t) ? new Date(t + 86400000).toISOString().slice(0, 10) : last
      date = last
    }
    return { date: String(date), value: Number(value) }
  })
}

function normalizeBacktestResult(result: BacktestResultInput): NormalizedBacktestResult {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const r = result as any
  const equityCurve = Array.isArray(r?.equity_curve)
    ? r?.equity_curve
    : Array.isArray(r?.equityCurve)
      ? alignEquityCurve(
          r?.equityCurve as number[],
          (Array.isArray(r?.timestamps) ? r?.timestamps : []) as string[]
        )
      : []

  const trades: NormalizedTradeRecord[] = Array.isArray(r?.trades)
    ? r?.trades.map((trade: TradeRecord) => ({
        date: String(trade.date || trade.datetime || ''),
        side: String(trade.side || trade.direction || ''),
        price: Number(trade.price || 0),
        volume: Number(trade.volume || trade.size || 0),
        amount: trade.amount == null ? undefined : Number(trade.amount),
        commission: trade.commission == null ? undefined : Number(trade.commission),
        pnl: trade.pnl == null ? undefined : Number(trade.pnl),
        pnl_rate: trade.pnl_rate == null ? undefined : Number(trade.pnl_rate)
      }))
    : []

  const benchmarkEquity = Array.isArray(r?.meta?.benchmark_equity_curve)
    ? r?.meta.benchmark_equity_curve
    : Array.isArray(r?.summary?.benchmark_equity_curve)
      ? r?.summary.benchmark_equity_curve
      : []

  return {
    equity_curve: equityCurve,
    trades,
    benchmark_equity: benchmarkEquity
  }
}

/** 将 BacktestResult 的资金曲线转为 API 格式 */
function buildEquityCurve(result: NormalizedBacktestResult) {
  return (result.equity_curve || []).map((p) => ({
    date: p.date,
    value: p.value
  }))
}

function buildTrades(result: NormalizedBacktestResult) {
  return (result.trades || []).map((t) => ({
    date: t.date,
    side: t.side,
    price: t.price,
    volume: t.volume,
    amount: t.amount,
    commission: t.commission,
    pnl: t.pnl,
    pnl_rate: t.pnl_rate
  }))
}

// ── API 客户端 ─────────────────────────────────────────────────────────────

export const performanceApi = {
  /**
   * 生成完整绩效报告（7 类 Tear Sheet）
   * 接受 BacktestResult 对象直接传入，内部完成格式转换
   */
  report(
    result: BacktestResultInput,
    options?: {
      initialCapital?: number
      rollingWindow?: number
      riskFree?: number
      backtestId?: string
    }
  ) {
    const normalized = normalizeBacktestResult(result)
    const equity_curve = buildEquityCurve(normalized)
    const trades = buildTrades(normalized)
    return req<PerformanceReport>('/report', {
      equity_curve,
      initial_capital: options?.initialCapital ?? 100000,
      trades: trades.length > 0 ? trades : undefined,
      benchmark_equity: normalized.benchmark_equity,
      risk_free: options?.riskFree ?? 0,
      rolling_window: options?.rollingWindow ?? 63,
      backtest_id: options?.backtestId
    })
  },

  /**
   * 仅计算全量指标（轻量接口）
   * 注意：req 已通过 parseResponse 提取 data 字段，后端 /report 返回 {data: PerformanceReport}，
   * 所以这里实际得到的是 PerformanceReport，再从中取 .metrics。
   */
  metrics(result: BacktestResultInput, options?: { initialCapital?: number }) {
    const normalized = normalizeBacktestResult(result)
    return req<PerformanceReport>('/report', {
      equity_curve: buildEquityCurve(normalized),
      initial_capital: options?.initialCapital ?? 100000,
      benchmark_equity: normalized.benchmark_equity
    }).then((report) => report.metrics)
  },

  /**
   * 仅计算滚动指标
   */
  rolling(result: BacktestResultInput, options?: { initialCapital?: number; window?: number }) {
    const normalized = normalizeBacktestResult(result)
    return req<TearSheets['rolling']>('/rolling', {
      equity_curve: buildEquityCurve(normalized),
      initial_capital: options?.initialCapital ?? 100000,
      benchmark_equity: normalized.benchmark_equity,
      window: options?.window ?? 63
    })
  },

  /**
   * 因子暴露分析
   */
  factorExposure(
    result: BacktestResultInput,
    options?: { initialCapital?: number; rollingWindow?: number }
  ) {
    const normalized = normalizeBacktestResult(result)
    return req<{
      factor_betas: Record<string, number>
      factor_r2: number
      bar_chart: EChartsCoreOption
      rolling_exposure: EChartsCoreOption
    }>('/factor-exposure', {
      equity_curve: buildEquityCurve(normalized),
      initial_capital: options?.initialCapital ?? 100000,
      rolling_window: options?.rollingWindow ?? 63
    })
  },

  capacity(result: BacktestResultInput, options?: { initialCapital?: number }) {
    const normalized = normalizeBacktestResult(result)
    return req<CapacityAnalysisResult>('/capacity', {
      equity_curve: buildEquityCurve(normalized),
      initial_capital: options?.initialCapital ?? 100000,
      trades: buildTrades(normalized)
    })
  },

  roundTrip(result: BacktestResultInput, options?: { initialCapital?: number }) {
    const normalized = normalizeBacktestResult(result)
    return req<RoundTripAnalysisResult>('/round-trip', {
      equity_curve: buildEquityCurve(normalized),
      initial_capital: options?.initialCapital ?? 100000,
      trades: buildTrades(normalized)
    })
  },

  attribution(
    result: BacktestResultInput,
    options?: {
      initialCapital?: number
      benchmarkEquity?: Array<{ date: string; value: number }>
    }
  ) {
    const normalized = normalizeBacktestResult(result)
    return req<AttributionAnalysisResult>('/attribution', {
      equity_curve: buildEquityCurve(normalized),
      initial_capital: options?.initialCapital ?? 100000,
      trades: buildTrades(normalized),
      benchmark_equity: options?.benchmarkEquity || normalized.benchmark_equity
    })
  },

  /**
   * 获取绩效摘要（按回测 ID）
   */
  getPerformanceSummary(backtestId: string) {
    return get<PerformanceSummary>('/summary', { backtest_id: backtestId })
  },

  /**
   * 多回测对比
   */
  compareBacktests(backtestIds: string[]) {
    return req<BacktestComparisonItem[]>('/compare', { backtest_ids: backtestIds })
  },

  /**
   * V0.3 / D5：返回 /compare 完整信封，保留后端回吐的具体 missing ID。
   * 旧 compareBacktests 仍可用（只取 data），但会丢 missing，不应用于 UI。
   */
  compareBacktestsRaw(backtestIds: string[]) {
    return rawPost<BacktestCompareEnvelope>('/compare', { backtest_ids: backtestIds })
  }

  /**
   * 因子表现列表
   *
   * ⚠️ 已下线：后端从未提供 /performance/factors，且真实 IC 分析需要标的参数，
   *    与本接口「给因子名+周期」的语义不匹配。因子 IC/ICIR 能力请以
   *    量化分析 → 因子研究（/quant-analysis/factor）为准。
   */
}

export default performanceApi
