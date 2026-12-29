/**
 * useBacktestMetrics
 * 职责：数据指标计算（月度收益、回撤周期、风险扩展指标、批量摘要、决策评分等）
 */
import { computed } from 'vue'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
import type { Ref, ComputedRef } from 'vue'
import type { BacktestResult, SharedBacktestParams } from '@/types/quant-analysis'
import type { Trade } from '@/types/quant-trade'
import { formatPercent } from '@/utils/format'

/** 引擎返回的原始字段（蛇形命名），用于兼容性访问 */
type RawResult = BacktestResult & {
  equity_curve?: Array<{ date?: string; value?: number }>
  kline?: Array<{ date?: string; time?: string }>
  meta?: Record<string, unknown>
  summary?: Record<string, unknown>
}

const getMedian = (list: number[]) => {
  if (!list.length) return 0
  const sorted = [...list].sort((a, b) => a - b)
  const middle = Math.floor(sorted.length / 2)
  return sorted.length % 2 === 0 ? (sorted[middle - 1] + sorted[middle]) / 2 : sorted[middle]
}

const computeSkewness = (values: number[]) => {
  if (values.length < 3) return 0
  const mean = values.reduce((sum, v) => sum + v, 0) / values.length
  const std = Math.sqrt(values.reduce((sum, v) => sum + (v - mean) ** 2, 0) / values.length)
  if (!std) return 0
  return values.reduce((sum, v) => sum + ((v - mean) / std) ** 3, 0) / values.length
}

const computeKurtosis = (values: number[]) => {
  if (values.length < 4) return 0
  const mean = values.reduce((sum, v) => sum + v, 0) / values.length
  const std = Math.sqrt(values.reduce((sum, v) => sum + (v - mean) ** 2, 0) / values.length)
  if (!std) return 0
  return values.reduce((sum, v) => sum + ((v - mean) / std) ** 4, 0) / values.length
}

export function useBacktestMetrics(
  latestBacktestResult: ComputedRef<BacktestResult | null>,
  batchResultList: Ref<BacktestResult[]>,
  tradeList: Ref<Trade[]>,
  sharedBacktestParams: ComputedRef<SharedBacktestParams>
) {
  const strategyStore = useQuantStrategyStore()
  const backtestStore = useQuantBacktestStore()
  const selectedStrategy = computed(() => strategyStore.selectedResearchStrategy)

  // ── 安全序列 ──────────────────────────────────────────────────
  const safeReturns = computed(() =>
    Array.isArray(latestBacktestResult.value?.returns)
      ? latestBacktestResult.value?.returns || []
      : []
  )
  const safeEquityCurve = computed(() =>
    Array.isArray(latestBacktestResult.value?.equityCurve)
      ? latestBacktestResult.value?.equityCurve || []
      : []
  )
  const safeTimestamps = computed(() => {
    const result = latestBacktestResult.value
    if (!result) return [] as string[]
    if (Array.isArray(result.timestamps) && result.timestamps.length) {
      return result.timestamps.map((item) => String(item || ''))
    }
    const raw = result as RawResult
    const rawCurve = Array.isArray(raw.equity_curve) ? raw.equity_curve : []
    if (rawCurve.length) {
      return rawCurve.map((entry) => String(entry?.date || ''))
    }
    const meta = raw.meta || {}
    const summary = raw.summary || {}
    const rawKline = Array.isArray(meta.kline)
      ? meta.kline
      : Array.isArray(summary.kline)
        ? summary.kline
        : Array.isArray(raw.kline)
          ? raw.kline
          : []
    return rawKline
      .map((item: { date?: string; time?: string }) => String(item?.date || item?.time || ''))
      .filter(Boolean)
  })

  const safeBenchmarkReturns = computed(() => {
    const result = latestBacktestResult.value
    if (!result) return [] as number[]
    if (Array.isArray(result.benchmarkReturns) && result.benchmarkReturns.length) {
      return result.benchmarkReturns.map((item) => Number(item || 0))
    }
    const raw = result as RawResult
    const summary = raw.summary || {}
    if (Array.isArray(summary.benchmark_returns)) {
      return (summary.benchmark_returns as number[]).map((item) => Number(item || 0))
    }
    return [] as number[]
  })

  const benchmarkEquityCurve = computed(() => {
    const returns = safeBenchmarkReturns.value
    const timestamps = safeTimestamps.value
    const base = sharedBacktestParams.value.initialCapital || 1
    if (!returns.length) return [] as number[]
    let nav = base
    const curve = returns.map((ret) => {
      nav *= 1 + Number(ret || 0)
      return Number(nav.toFixed(4))
    })
    return timestamps.length && curve.length !== timestamps.length
      ? curve.slice(0, timestamps.length)
      : curve
  })

  // ── 月度收益 ──────────────────────────────────────────────────
  const monthColumns = [
    { key: 'm01', label: '1月' },
    { key: 'm02', label: '2月' },
    { key: 'm03', label: '3月' },
    { key: 'm04', label: '4月' },
    { key: 'm05', label: '5月' },
    { key: 'm06', label: '6月' },
    { key: 'm07', label: '7月' },
    { key: 'm08', label: '8月' },
    { key: 'm09', label: '9月' },
    { key: 'm10', label: '10月' },
    { key: 'm11', label: '11月' },
    { key: 'm12', label: '12月' }
  ]

  const monthlyReturnRows = computed(() => {
    const returns = safeReturns.value
    const timestamps = safeTimestamps.value
    if (!returns.length || !timestamps.length) return [] as Array<Record<string, number | string>>
    const grouped = new Map<string, number[]>()
    returns.forEach((ret, index) => {
      const rawDate = timestamps[index]
      if (!rawDate) return
      const date = new Date(rawDate)
      if (Number.isNaN(date.getTime())) return
      const year = String(date.getFullYear())
      const monthKey = `m${String(date.getMonth() + 1).padStart(2, '0')}`
      const key = `${year}_${monthKey}`
      grouped.set(key, [...(grouped.get(key) || []), ret])
    })
    const years = [...new Set([...grouped.keys()].map((k) => k.split('_')[0]))].sort(
      (a, b) => Number(b) - Number(a)
    )
    return years.map((year) => {
      const row: Record<string, number | string> = { year }
      const annualReturns: number[] = []
      monthColumns.forEach((month) => {
        const values = grouped.get(`${year}_${month.key}`) || []
        const compounded = values.reduce((nav, v) => nav * (1 + v), 1) - 1
        row[month.key] = values.length ? compounded : NaN
        if (values.length) annualReturns.push(compounded)
      })
      row.annual = annualReturns.length
        ? annualReturns.reduce((nav, v) => nav * (1 + v), 1) - 1
        : NaN
      return row
    })
  })

  const monthlyHeatmapRows = computed(() =>
    monthlyReturnRows.value.map((row) => ({
      month: String(row.year || ''),
      values: monthColumns.map((month) => {
        const num = Number(row[month.key])
        return Number.isNaN(num) ? 0 : Number((num * 100).toFixed(2))
      })
    }))
  )

  const yearlySummaryRows = computed(() =>
    monthlyReturnRows.value.map((row) => {
      const monthValues = monthColumns
        .map((month) => Number(row[month.key]))
        .filter((v) => !Number.isNaN(v))
      const bestValue = monthValues.length ? Math.max(...monthValues) : 0
      const worstValue = monthValues.length ? Math.min(...monthValues) : 0
      const bestMonth = monthColumns.find((m) => Number(row[m.key]) === bestValue)?.label || '-'
      const worstMonth = monthColumns.find((m) => Number(row[m.key]) === worstValue)?.label || '-'
      const yearReturns = safeReturns.value.filter((_, idx) =>
        safeTimestamps.value[idx]?.startsWith(String(row.year))
      )
      const mean = yearReturns.length
        ? yearReturns.reduce((sum, v) => sum + v, 0) / yearReturns.length
        : 0
      const variance = yearReturns.length
        ? yearReturns.reduce((sum, v) => sum + (v - mean) ** 2, 0) / yearReturns.length
        : 0
      return {
        year: row.year,
        return: Number(row.annual) || 0,
        volatility: Math.sqrt(variance * 252),
        bestMonth,
        worstMonth
      }
    })
  )

  // ── 回撤 ──────────────────────────────────────────────────────
  const drawdownPeriods = computed(() => {
    const equity = safeEquityCurve.value
    const timestamps = safeTimestamps.value
    if (!equity.length || !timestamps.length) return []
    const periods: Array<{
      start: string
      valley: string
      recovery: string
      drawdown: number
      duration: number
    }> = []
    let peak = equity[0],
      peakIndex = 0,
      valleyValue = equity[0],
      valleyIndex = 0
    let inDrawdown = false
    for (let i = 1; i < equity.length; i++) {
      const value = equity[i]
      if (value >= peak) {
        if (inDrawdown) {
          periods.push({
            start: timestamps[peakIndex] || '-',
            valley: timestamps[valleyIndex] || '-',
            recovery: timestamps[i] || '-',
            drawdown: peak ? (valleyValue - peak) / peak : 0,
            duration: i - peakIndex
          })
        }
        peak = value
        peakIndex = i
        valleyValue = value
        valleyIndex = i
        inDrawdown = false
        continue
      }
      inDrawdown = true
      if (value < valleyValue) {
        valleyValue = value
        valleyIndex = i
      }
    }
    if (inDrawdown) {
      periods.push({
        start: timestamps[peakIndex] || '-',
        valley: timestamps[valleyIndex] || '-',
        recovery: '未恢复',
        drawdown: peak ? (valleyValue - peak) / peak : 0,
        duration: equity.length - 1 - peakIndex
      })
    }
    return periods
      .sort((a, b) => a.drawdown - b.drawdown)
      .slice(0, 8)
      .map((item, idx) => ({ ...item, rank: idx + 1 }))
  })

  // ── 风险扩展指标 ──────────────────────────────────────────────
  const downsideDeviation = computed(() => {
    const negatives = safeReturns.value.filter((v) => v < 0)
    if (!negatives.length) return 0
    return (
      Math.sqrt(negatives.reduce((sum, v) => sum + v ** 2, 0) / negatives.length) * Math.sqrt(252)
    )
  })

  const omegaRatio = computed(() => {
    const gains = safeReturns.value.filter((v) => v > 0).reduce((sum, v) => sum + v, 0)
    const losses = Math.abs(safeReturns.value.filter((v) => v < 0).reduce((sum, v) => sum + v, 0))
    if (!losses) return gains > 0 ? gains : 0
    return gains / losses
  })

  const tailRatio = computed(() => {
    const values = [...safeReturns.value].sort((a, b) => a - b)
    if (values.length < 10) return 0
    const p95 = values[Math.floor(values.length * 0.95)] || 0
    const p05 = Math.abs(values[Math.floor(values.length * 0.05)] || 0)
    return p05 ? p95 / p05 : 0
  })

  const riskExtensionCards = computed(() => {
    if (!latestBacktestResult.value) return []
    const returns = safeReturns.value
    const negativeStreak = returns.reduce(
      (state, v) => {
        const current = v < 0 ? state.current + 1 : 0
        return { current, max: Math.max(state.max, current) }
      },
      { current: 0, max: 0 }
    ).max
    return [
      {
        label: '偏度',
        value: computeSkewness(returns).toFixed(2),
        hint: '衡量收益分布是否偏向极端收益',
        tone: ''
      },
      {
        label: '峰度',
        value: computeKurtosis(returns).toFixed(2),
        hint: '衡量尾部肥厚程度',
        tone: ''
      },
      {
        label: '下行波动率',
        value: formatPercent(downsideDeviation.value),
        hint: '仅对亏损波动进行年化',
        tone: 'down'
      },
      {
        label: 'Omega 比率',
        value: omegaRatio.value.toFixed(2),
        hint: '正收益总和 / 负收益总和',
        tone: omegaRatio.value >= 1 ? 'up' : 'down'
      },
      {
        label: 'Tail Ratio',
        value: tailRatio.value.toFixed(2),
        hint: '右尾收益相对左尾风险',
        tone: tailRatio.value >= 1 ? 'up' : 'down'
      },
      {
        label: '最大连续亏损',
        value: `${negativeStreak} 天`,
        hint: '连续出现负收益的最长区间',
        tone: negativeStreak >= 5 ? 'down' : ''
      }
    ]
  })

  // ── 批量摘要 ──────────────────────────────────────────────────
  const batchHeadline = computed(() => {
    const list = batchResultList.value
    if (!list.length) {
      return {
        count: 0,
        avgReturn: 0,
        medianReturn: 0,
        avgDrawdown: 0,
        avgSharpe: 0,
        positiveRate: 0,
        bestSymbol: '-',
        worstSymbol: '-'
      }
    }
    const sortedByReturn = [...list].sort((a, b) => b.totalReturn - a.totalReturn)
    return {
      count: list.length,
      avgReturn: list.reduce((sum, item) => sum + item.totalReturn, 0) / list.length,
      medianReturn: getMedian(list.map((item) => item.totalReturn)),
      avgDrawdown: list.reduce((sum, item) => sum + item.maxDrawdown, 0) / list.length,
      avgSharpe: list.reduce((sum, item) => sum + item.sharpeRatio, 0) / list.length,
      positiveRate: (list.filter((item) => item.totalReturn > 0).length / list.length) * 100,
      bestSymbol: sortedByReturn[0]?.stockCode || '-',
      worstSymbol: sortedByReturn[sortedByReturn.length - 1]?.stockCode || '-'
    }
  })

  // ── 交易洞察 ──────────────────────────────────────────────────
  const tradeInsightCards = computed(() => {
    if (!tradeList.value.length) return []
    const totalPnl = tradeList.value.reduce((sum, item) => sum + Number(item.pnl || 0), 0)
    const totalCommission = tradeList.value.reduce(
      (sum, item) => sum + Number(item.commission || 0),
      0
    )
    const avgHolding = tradeList.value
      .filter((item) => Number.isFinite(item.holding_days))
      .reduce((sum, item, _, list) => sum + Number(item.holding_days || 0) / list.length, 0)
    const buyCount = tradeList.value.filter((item) => item.side === 'buy').length
    const sellCount = tradeList.value.filter((item) => item.side === 'sell').length
    const wins = tradeList.value.filter((item) => Number(item.pnl || 0) > 0)
    const losses = tradeList.value.filter((item) => Number(item.pnl || 0) < 0)
    const avgWin = wins.length
      ? wins.reduce((sum, item) => sum + Number(item.pnl || 0), 0) / wins.length
      : 0
    const avgLoss = losses.length
      ? Math.abs(losses.reduce((sum, item) => sum + Number(item.pnl || 0), 0) / losses.length)
      : 0
    let maxLossStreak = 0
    let currentLossStreak = 0
    for (const item of tradeList.value) {
      if (Number(item.pnl || 0) < 0) {
        currentLossStreak += 1
        maxLossStreak = Math.max(maxLossStreak, currentLossStreak)
      } else {
        currentLossStreak = 0
      }
    }
    return [
      {
        label: '总盈亏',
        value: totalPnl.toFixed(2),
        hint: '所有已记录交易的累计盈亏',
        tone: totalPnl >= 0 ? 'up' : 'down'
      },
      {
        label: '总佣金',
        value: totalCommission.toFixed(2),
        hint: '交易成本累计',
        tone: totalCommission > 0 ? 'down' : ''
      },
      {
        label: '成本/收益比',
        value: totalPnl !== 0 ? `${(Math.abs(totalCommission / totalPnl) * 100).toFixed(1)}%` : '-',
        hint: '越低越好，体现执行效率',
        tone: totalPnl > 0 && Math.abs(totalCommission / totalPnl) < 0.2 ? 'up' : ''
      },
      {
        label: '平均持仓',
        value: `${avgHolding.toFixed(1)} 天`,
        hint: '衡量策略节奏与换手特征',
        tone: ''
      },
      { label: '买卖比', value: `${buyCount}:${sellCount}`, hint: '方向性交易结构', tone: '' },
      {
        label: '单笔均值',
        value: `${(totalPnl / tradeList.value.length).toFixed(2)}`,
        hint: '平均每笔交易贡献',
        tone: totalPnl / tradeList.value.length >= 0 ? 'up' : 'down'
      },
      {
        label: '盈亏比',
        value: avgLoss > 0 ? (avgWin / avgLoss).toFixed(2) : '-',
        hint: '平均盈利 / 平均亏损',
        tone: avgWin >= avgLoss ? 'up' : 'down'
      },
      {
        label: '最大连亏',
        value: `${maxLossStreak} 笔`,
        hint: '连续亏损的最长笔数',
        tone: maxLossStreak >= 3 ? 'down' : ''
      }
    ]
  })

  // ── 策略决策评分 ───────────────────────────────────────────────
  const backtestDecision = computed(() => {
    const result = latestBacktestResult.value
    if (!result) {
      return {
        score: '待评估',
        label: '尚无结论',
        summary: '运行回测后将自动生成策略准入结论',
        primaryReason: '当前没有可用回测结果',
        reasonCount: '0 条原因'
      }
    }
    const score =
      typeof result.strategyId === 'string' &&
      selectedStrategy.value?.latestBacktestScore !== undefined
        ? `${selectedStrategy.value.latestBacktestScore} 分`
        : `${backtestStore.evaluateBacktestResult(result).score} 分`
    const reasons = Array.isArray(result.evaluationReasons) ? result.evaluationReasons : []
    return {
      score,
      label:
        result.evaluationStatus === 'pass'
          ? '已通过回测门槛'
          : result.evaluationStatus === 'fail'
            ? '未通过回测门槛'
            : '待人工判断',
      summary: result.evaluationSummary || '暂无自动总结',
      primaryReason:
        reasons[0] ||
        (result.evaluationStatus === 'pass'
          ? '收益、回撤、夏普与样本门槛均满足要求'
          : '暂无失败原因'),
      reasonCount: `${reasons.length} 条原因`
    }
  })

  // ── 表格辅助 ──────────────────────────────────────────────────
  const getMonthlyCellClass = (value: unknown) => {
    const num = Number(value)
    if (Number.isNaN(num)) return ''
    return num >= 0 ? 'up' : 'down'
  }

  const formatPercentCell = (value: unknown) => {
    const num = Number(value)
    return Number.isNaN(num) ? '-' : formatPercent(num)
  }

  return {
    safeReturns,
    safeEquityCurve,
    safeTimestamps,
    safeBenchmarkReturns,
    benchmarkEquityCurve,
    monthColumns,
    monthlyReturnRows,
    monthlyHeatmapRows,
    yearlySummaryRows,
    drawdownPeriods,
    downsideDeviation,
    omegaRatio,
    tailRatio,
    riskExtensionCards,
    batchHeadline,
    tradeInsightCards,
    backtestDecision,
    getMonthlyCellClass,
    formatPercentCell,
    formatPercent
  }
}
