/**
 * useTerminalMetrics — 回测中心 V3「量化终端风」结果区的唯一指标真源
 * ---------------------------------------------------------------------------
 * 口径纪律（对应 backtest-design-spec.html 第 10 节）：
 *  1. 指标优先取后端 /api/performance/report 的 empyrical 口径（PerfMetrics 21 项）；
 *  2. 接口不可用（无净值序列 / 请求失败）时回落到引擎落库字段 + 页内同公式自算，
 *     并在矩阵里标注来源，绝不把两种口径混成同一个数字；
 *  3. 无样本一律 N/A，不填 0、不填示例值；
 *  4. win_rate 双义已拆开：交易胜率留在「交易」组，日胜率改名「上涨日占比」进「分布」组。
 *
 * 来源标记：empyrical=后端绩效接口 / engine=回测落库字段 / local=页内自算 / none=无样本
 */
import { computed, ref, watch, type Ref } from 'vue'
import { performanceApi, type PerfMetrics } from '@/api/quant/performance'
import type { BacktestResult } from '@/types/quant-analysis'
import type { Trade } from '@/api/quant/backtrader'
import { formatPercent, formatRatio } from '@/utils/format'

export type MetricSource = 'empyrical' | 'engine' | 'local' | 'none'

export interface TerminalMetric {
  label: string
  value: string
  source: MetricSource
  tone?: 'up' | 'down'
}

export interface TerminalMetricGroup {
  name: string
  metrics: TerminalMetric[]
}

export interface TerminalFamily {
  name: string
  rows: Array<{ label: string; value: string }>
}

const NA = 'N/A'
const TRADING_DAYS = 252

function finite(v: unknown): number | null {
  // null / undefined / 空串是「无样本」，绝不能 Number(null) === 0 当成有效 0 值
  if (v === null || v === undefined || v === '') return null
  const n = Number(v)
  return Number.isFinite(n) ? n : null
}

function pct(v: number | null | undefined, decimals = 2, signed = false): string {
  const n = finite(v)
  if (n === null) return NA
  const text = `${(n * 100).toFixed(decimals)}%`
  return signed && n > 0 ? `+${text}` : text
}

function absPct(v: number | null | undefined, decimals = 2): string {
  const n = finite(v)
  if (n === null) return NA
  return `${(Math.abs(n) * 100).toFixed(decimals)}%`
}

function ratio(v: number | null | undefined, decimals = 2): string {
  const n = finite(v)
  return n === null ? NA : n.toFixed(decimals)
}

function money(v: number | null | undefined): string {
  const n = finite(v)
  if (n === null) return NA
  return `¥${n.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`
}

function mean(values: number[]): number {
  if (!values.length) return 0
  return values.reduce((sum, v) => sum + v, 0) / values.length
}

function std(values: number[], sample = true): number {
  if (values.length < 2) return 0
  const m = mean(values)
  const divisor = sample ? values.length - 1 : values.length
  return Math.sqrt(values.reduce((sum, v) => sum + (v - m) ** 2, 0) / divisor)
}

function returnsOf(result: BacktestResult | null): number[] {
  if (!result) return []
  if (Array.isArray(result.returns) && result.returns.length > 1) {
    return result.returns.filter((v) => Number.isFinite(Number(v))).map(Number)
  }
  const curve = Array.isArray(result.equityCurve) ? result.equityCurve : []
  const out: number[] = []
  for (let i = 1; i < curve.length; i += 1) {
    const prev = Number(curve[i - 1])
    const cur = Number(curve[i])
    if (Number.isFinite(prev) && Number.isFinite(cur) && prev !== 0) out.push(cur / prev - 1)
  }
  return out
}

function compound(values: number[]): number | null {
  if (!values.length) return null
  return values.reduce((v, r) => v * (1 + r), 1) - 1
}

/** 交易统计：只统计已平仓（sell 且带 pnl）的回合，与 useBacktestMetrics.tradeInsightCards 同口径 */
interface TradeStats {
  count: number | null
  winRate: number | null
  plRatio: number | null
  avgWin: number | null
  avgLoss: number | null
  avgHold: number | null
  maxLoseStreak: number | null
  commission: number | null
}

function tradeStats(trades: Trade[]): TradeStats {
  const closed = trades.filter((t) => t.side === 'sell' && Number.isFinite(Number(t.pnl)))
  const wins = closed.filter((t) => Number(t.pnl) > 0)
  const losses = closed.filter((t) => Number(t.pnl) < 0)
  const avgWin = wins.length ? mean(wins.map((t) => Number(t.pnl))) : null
  const avgLoss = losses.length ? Math.abs(mean(losses.map((t) => Number(t.pnl)))) : null
  const holdValues = closed
    .map((t) => Number(t.holding_days))
    .filter((v) => Number.isFinite(v) && v > 0)
  let streak = 0
  let maxLoseStreak = 0
  for (const t of closed) {
    if (Number(t.pnl) < 0) {
      streak += 1
      maxLoseStreak = Math.max(maxLoseStreak, streak)
    } else {
      streak = 0
    }
  }
  return {
    count: closed.length || null,
    winRate: closed.length ? wins.length / closed.length : null,
    plRatio: avgWin !== null && avgLoss ? avgWin / avgLoss : null,
    avgWin,
    avgLoss,
    avgHold: holdValues.length ? mean(holdValues) : null,
    maxLoseStreak: maxLoseStreak || null,
    commission: trades.length
      ? trades.reduce((sum, t) => sum + (Number(t.commission) || 0), 0)
      : null
  }
}

export function useTerminalMetrics(
  result: Ref<BacktestResult | null>,
  initialCapital: Ref<number>,
  trades: Ref<Trade[]>
) {
  const perf = ref<PerfMetrics | null>(null)
  const perfLoading = ref(false)
  const perfAvailable = ref(false)

  // 结果变化时重新向绩效接口取 empyrical 口径；失败保留上一轮为空并走回落口径
  let requestSeq = 0
  watch(
    result,
    async (r) => {
      const seq = ++requestSeq
      if (!r || !Array.isArray(r.equityCurve) || r.equityCurve.length < 2) {
        perf.value = null
        perfAvailable.value = false
        return
      }
      perfLoading.value = true
      try {
        const metrics = await performanceApi.metrics(r as unknown as Record<string, unknown>, {
          initialCapital: initialCapital.value
        })
        if (seq !== requestSeq) return
        perf.value = metrics ?? null
        perfAvailable.value = Boolean(metrics)
      } catch {
        if (seq !== requestSeq) return
        perf.value = null
        perfAvailable.value = false
      } finally {
        if (seq === requestSeq) perfLoading.value = false
      }
    },
    { immediate: true }
  )

  const local = computed(() => {
    const r = result.value
    const rets = returnsOf(r)
    const bench = Array.isArray(r?.benchmarkReturns)
      ? r.benchmarkReturns.filter((v) => Number.isFinite(Number(v))).map(Number)
      : []
    const n = rets.length
    let negStreak = 0
    let maxNegStreak = 0
    for (const v of rets) {
      if (v < 0) {
        negStreak += 1
        maxNegStreak = Math.max(maxNegStreak, negStreak)
      } else {
        negStreak = 0
      }
    }
    const downside = rets.filter((v) => v < 0)
    const downVol = downside.length
      ? Math.sqrt(downside.reduce((sum, v) => sum + v * v, 0) / downside.length) *
        Math.sqrt(TRADING_DAYS)
      : null
    const gains = rets.filter((v) => v > 0).reduce((sum, v) => sum + v, 0)
    const lossAbs = Math.abs(rets.filter((v) => v < 0).reduce((sum, v) => sum + v, 0))
    const sorted = [...rets].sort((a, b) => a - b)
    const p95 = sorted.length >= 10 ? sorted[Math.floor(sorted.length * 0.95)] : null
    const p05 = sorted.length >= 10 ? Math.abs(sorted[Math.floor(sorted.length * 0.05)]) : null
    const excessPairs = bench.length === n && n > 0 ? rets.map((v, i) => v - (bench[i] ?? 0)) : []
    const skewness =
      n > 2 && std(rets, false)
        ? mean(rets.map((v) => ((v - mean(rets)) / std(rets, false)) ** 3))
        : null
    const kurtosis =
      n > 3 && std(rets, false)
        ? mean(rets.map((v) => ((v - mean(rets)) / std(rets, false)) ** 4)) - 3
        : null
    const var95 = sorted.length >= 20 ? Math.abs(sorted[Math.floor(sorted.length * 0.05)]) : null
    const tailValues = sorted.length >= 20 ? sorted.slice(0, Math.floor(sorted.length * 0.05)) : []
    const cvar95 = tailValues.length ? Math.abs(mean(tailValues)) : null
    return {
      days: n || null,
      upDays: n ? rets.filter((v) => v > 0).length / n : null,
      maxNegStreak: maxNegStreak || null,
      downVol,
      omega: lossAbs ? gains / lossAbs : null,
      tailRatio: p95 !== null && p05 ? p95 / p05 : null,
      skewness,
      kurtosis,
      var95,
      cvar95,
      trackErr: excessPairs.length ? std(excessPairs) * Math.sqrt(TRADING_DAYS) : null,
      benchReturn: compound(bench),
      excess:
        bench.length && r
          ? finite(r.totalReturn) !== null && compound(bench) !== null
            ? Number(r.totalReturn) - Number(compound(bench))
            : null
          : null
    }
  })

  const trade = computed(() => tradeStats(trades.value ?? []))

  /** 来源优先级：empyrical → engine → local → none */
  function pick(
    label: string,
    empyrical: number | null | undefined,
    engine: number | null | undefined,
    localValue: number | null | undefined,
    format: (v: number) => string
  ): TerminalMetric {
    if (finite(empyrical) !== null)
      return { label, value: format(Number(empyrical)), source: 'empyrical' }
    if (finite(engine) !== null) return { label, value: format(Number(engine)), source: 'engine' }
    if (finite(localValue) !== null)
      return { label, value: format(Number(localValue)), source: 'local' }
    return { label, value: NA, source: 'none' }
  }

  const groups = computed<TerminalMetricGroup[]>(() => {
    const r = result.value
    if (!r) return []
    const p = perf.value
    const l = local.value
    const t = trade.value
    const annual = finite(r.annualReturn)
    const mdd = finite(r.maxDrawdown)
    const calmar = annual !== null && mdd ? annual / Math.abs(mdd) : null
    const sortinoLocal = annual !== null && l.downVol ? annual / l.downVol : null
    const benchReturn = l.benchReturn
    const excess = finite(r.relativeReturn) ?? l.excess
    const engineDuration = finite(r.summary?.max_drawdown_duration)

    return [
      {
        name: '收益',
        metrics: [
          pick('总收益率', p?.total_return, r.totalReturn, compound(returnsOf(r)), (v) => pct(v)),
          pick('年化收益', p?.annual_return, r.annualReturn, null, (v) => pct(v)),
          pick('基准收益', null, null, benchReturn, (v) => pct(v)),
          pick('超额收益', null, excess, l.excess, (v) => pct(v)),
          pick('Alpha（年化）', p?.alpha, r.alpha, null, (v) => pct(v)),
          pick('Beta', p?.beta, r.beta, null, (v) => ratio(v))
        ]
      },
      {
        name: '风险',
        metrics: [
          pick('最大回撤', p?.max_drawdown, r.maxDrawdown, null, (v) => absPct(v)),
          pick(
            '回撤持续',
            p?.max_drawdown_duration,
            engineDuration,
            null,
            (v) => `${Math.round(v)} 交易日`
          ),
          pick('年化波动', p?.volatility, r.volatility, null, (v) => absPct(v)),
          pick('下行波动', p?.downside_volatility, null, l.downVol, (v) => absPct(v)),
          pick('VaR 95%', p?.var_95, null, l.var95, (v) => absPct(v)),
          pick('CVaR 95%', p?.cvar_95, null, l.cvar95, (v) => absPct(v))
        ]
      },
      {
        name: '风险调整',
        metrics: [
          pick('夏普比率', p?.sharpe_ratio, r.sharpeRatio, null, (v) => ratio(v)),
          pick('索提诺', p?.sortino_ratio, r.sortinoRatio, sortinoLocal, (v) => ratio(v)),
          pick('卡玛比率', p?.calmar_ratio, finite(r.calmarRatio) ?? calmar, calmar, (v) =>
            ratio(v)
          ),
          pick('Omega', p?.omega_ratio, r.omegaRatio, l.omega, (v) => ratio(v)),
          pick('信息比率', p?.information_ratio, r.infoRatio, null, (v) => ratio(v)),
          pick('Tail Ratio', p?.tail_ratio, r.tailRatio, l.tailRatio, (v) => ratio(v))
        ]
      },
      {
        name: '分布',
        metrics: [
          pick('偏度', p?.skewness, null, l.skewness, (v) => ratio(v)),
          pick('峰度（超额）', p?.kurtosis, null, l.kurtosis, (v) => ratio(v)),
          pick('上涨日占比', p?.positive_day_ratio, null, l.upDays, (v) => pct(v, 1)),
          pick('最长连跌', null, null, l.maxNegStreak, (v) => `${Math.round(v)} 交易日`),
          pick('跟踪误差', null, null, l.trackErr, (v) => pct(v)),
          pick('统计区间', null, null, l.days, (v) => `${Math.round(v)} 交易日`)
        ]
      },
      {
        name: '交易',
        metrics: [
          pick('交易回合', null, null, t.count, (v) => `${Math.round(v)} 笔`),
          // 交易胜率固定用引擎口径（盈利笔数/总笔数），不取 empyrical 的日胜率
          pick('交易胜率', null, r.winRate, t.winRate, (v) => pct(v, 1)),
          pick('盈亏比', null, r.profitLossRatio, t.plRatio, (v) => ratio(v)),
          pick('平均盈利', p?.avg_win, null, t.avgWin, (v) => money(v)),
          pick('平均亏损', p?.avg_loss, null, t.avgLoss, (v) => money(v)),
          pick('平均持仓', null, null, t.avgHold, (v) => `${ratio(v, 1)} 日`),
          pick('最大连亏', null, null, t.maxLoseStreak, (v) => `${Math.round(v)} 笔`),
          pick('佣金合计', null, null, t.commission, (v) => money(v))
        ]
      }
    ]
  })

  /** 4 张族卡：只放「主 KPI 之外」的从指标，避免同屏同一个数出现两遍 */
  const familyLabels: Record<string, string[]> = {
    收益: ['年化收益', '基准收益', '超额收益', 'Alpha（年化）', 'Beta'],
    风险: ['回撤持续', '年化波动', '下行波动', 'VaR 95%', 'CVaR 95%'],
    效率: ['索提诺', '卡玛比率', 'Omega', '信息比率', 'Tail Ratio'],
    交易: ['盈亏比', '交易回合', '平均盈利', '平均亏损', '平均持仓', '最大连亏']
  }

  const families = computed<TerminalFamily[]>(() => {
    const byLabel = new Map<string, string>()
    for (const g of groups.value) {
      for (const m of g.metrics) byLabel.set(m.label, m.value)
    }
    return Object.entries(familyLabels).map(([name, labels]) => ({
      name,
      rows: labels.map((label) => ({ label, value: byLabel.get(label) ?? NA }))
    }))
  })

  const totalMetrics = computed(() => groups.value.reduce((sum, g) => sum + g.metrics.length, 0))
  const sourceLabel = computed(() => (perfAvailable.value ? 'empyrical' : '回落口径'))

  return {
    groups,
    families,
    totalMetrics,
    sourceLabel,
    perfLoading,
    perfAvailable,
    formatPercent,
    formatRatio
  }
}
