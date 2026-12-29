/**
 * useRiskMetrics — 风险指标计算与解读
 *
 * 从 RiskMetricsPanel 抽出：回测结果归一化（时间戳/收益序列按周期聚合）、
 * 风险指标（VaR/CVaR/回撤/波动率/Alpha/Beta…）、风险评级与 P10 基准对比解读文案。
 */

import { computed, ref } from 'vue'
import { useQuantSharedStore } from '@/store/modules/quant-shared'

export interface RiskMetricValue {
  var95: number
  var99: number
  cvar95: number
  maxDrawdown: number
  maxDrawdownDuration: number
  volatility: number
  alpha: number
  beta: number
  correlation: number
  tailRatio: number
  omegaRatio: number
  stability: number
  maxConsecutiveLoss: number
  infoRatio: number
}

interface KlineItem {
  date?: string
  time?: string
}

function klineToTimestamps(kline: unknown[]): string[] {
  return (kline as KlineItem[])
    .map((item: KlineItem) => String(item.date ?? item.time ?? ''))
    .filter(Boolean)
}

export function useRiskMetrics() {
  const sharedStore = useQuantSharedStore()

  // 从 Store 注入最新回测结果
  const lastResult = computed(() => sharedStore.lastBacktestResult)
  const hasData = computed(
    () =>
      !!lastResult.value &&
      (Array.isArray(lastResult.value.returns) && lastResult.value.returns.length > 0
        ? true
        : Array.isArray(lastResult.value.equityCurve) && lastResult.value.equityCurve.length > 0)
  )

  const normalizedTimestamps = computed<string[]>(() => {
    const result = lastResult.value
    if (!result) return [] as string[]
    if (Array.isArray(result.timestamps) && result.timestamps.length) return result.timestamps
    const summary = (result.summary ?? {}) as Record<string, unknown>
    if (Array.isArray(summary.kline)) {
      return klineToTimestamps(summary.kline)
    }
    const meta = (result.meta ?? {}) as Record<string, unknown>
    if (Array.isArray(meta.kline)) {
      return klineToTimestamps(meta.kline)
    }
    return [] as string[]
  })

  // 风险参数（embedded=true 时不显示配置面板，但仍可渲染）
  const varConfidence = ref(0.95)
  const riskPeriod = ref<'daily' | 'weekly'>('daily')
  const benchmark = ref('none')

  const normalizedReturns = computed<number[]>(() => {
    const values = Array.isArray(lastResult.value?.returns) ? lastResult.value?.returns || [] : []
    if (riskPeriod.value === 'daily') return values
    const weekly: number[] = []
    for (let i = 0; i < values.length; i += 5) {
      const slice = values.slice(i, i + 5)
      if (!slice.length) continue
      weekly.push(slice.reduce((nav, value) => nav * (1 + value), 1) - 1)
    }
    return weekly
  })

  // 风险指标计算
  const riskMetrics = computed<RiskMetricValue>(() => {
    const r = lastResult.value
    if (!r) {
      return {
        var95: 0,
        var99: 0,
        cvar95: 0,
        maxDrawdown: 0,
        maxDrawdownDuration: 0,
        volatility: 0,
        alpha: 0,
        beta: 1,
        correlation: 0,
        tailRatio: 0,
        omegaRatio: 0,
        stability: 1,
        maxConsecutiveLoss: 0,
        infoRatio: 0
      }
    }

    const returns = normalizedReturns.value
    if (returns.length === 0) {
      return {
        var95: 0,
        var99: 0,
        cvar95: 0,
        maxDrawdown: 0,
        maxDrawdownDuration: 0,
        volatility: 0,
        alpha: Number(r.alpha ?? 0),
        beta: Number(r.beta ?? 1),
        correlation: Number(r.correlation ?? 0),
        tailRatio: 0,
        omegaRatio: 0,
        stability: 1,
        maxConsecutiveLoss: 0,
        infoRatio: Number(r.infoRatio ?? 0)
      }
    }

    const sorted = [...returns].sort((a, b) => a - b)
    const varIdx95 = Math.floor(returns.length * 0.05)
    const varIdx99 = Math.floor(returns.length * 0.01)
    const var95 = sorted[Math.max(0, varIdx95)] || 0
    const var99 = sorted[Math.max(0, varIdx99)] || 0
    const tailSlice = sorted.slice(0, Math.max(1, varIdx95 + 1))
    const cvar95 =
      tailSlice.length > 0 ? tailSlice.reduce((a, b) => a + b, 0) / tailSlice.length : 0

    const mean = returns.reduce((a, b) => a + b, 0) / returns.length
    const variance = returns.reduce((a, b) => a + (b - mean) ** 2, 0) / returns.length
    const annualBase = riskPeriod.value === 'daily' ? 252 : 52
    // 后端可能把「未计算」回传成 0 而不是缺省：0 视为缺失并回落本地计算，
    // 避免出现「年化波动率 0.00% 却有 24.97% 最大回撤」这种自相矛盾的展示。
    const reportedVolatility = Number(r.volatility ?? 0)
    const volatility =
      Number.isFinite(reportedVolatility) && reportedVolatility > 0
        ? reportedVolatility
        : Math.sqrt(variance * annualBase)

    const equity = r.equityCurve || []
    let peak = equity[0] || 1
    let maxDD = 0
    let maxDDDur = 0
    let curDDDur = 0
    for (const v of equity) {
      if (v > peak) {
        peak = v
        curDDDur = 0
      }
      const dd = (v - peak) / peak
      if (dd < maxDD) {
        maxDD = dd
      }
      if (dd < 0) curDDDur++
      maxDDDur = Math.max(maxDDDur, curDDDur)
    }

    let maxConsLoss = 0,
      curConsLoss = 0
    for (const ret of returns) {
      if (ret < 0) {
        curConsLoss++
        maxConsLoss = Math.max(maxConsLoss, curConsLoss)
      } else curConsLoss = 0
    }

    const gains = returns.filter((value) => value > 0).reduce((sum, value) => sum + value, 0)
    const losses = Math.abs(
      returns.filter((value) => value < 0).reduce((sum, value) => sum + value, 0)
    )
    const omegaRatio = Number(r.omegaRatio ?? (losses > 0 ? gains / losses : gains > 0 ? gains : 0))
    const p95 = sorted[Math.floor(sorted.length * 0.95)] || 0
    const p05 = Math.abs(sorted[Math.floor(sorted.length * 0.05)] || 0)
    const tailRatio = Number(r.tailRatio ?? (p05 ? p95 / p05 : 0))

    return {
      var95,
      var99,
      cvar95,
      maxDrawdown: Number(r.maxDrawdown ?? maxDD),
      maxDrawdownDuration: maxDDDur,
      volatility,
      alpha: Number(r.alpha ?? 0),
      beta: Number(r.beta ?? 1),
      correlation: Number(r.correlation ?? 0),
      tailRatio,
      omegaRatio,
      stability: Number(r.stability ?? 1),
      maxConsecutiveLoss: maxConsLoss,
      infoRatio: Number(r.infoRatio ?? 0)
    }
  })

  const activeVar = computed<number>(() =>
    varConfidence.value >= 0.99 ? riskMetrics.value.var99 : riskMetrics.value.var95
  )
  const activeCVar = computed<number>(() => riskMetrics.value.cvar95)

  // 风险评级
  const riskGrade = computed(() => {
    const dd = Math.abs(riskMetrics.value.maxDrawdown)
    const vol = riskMetrics.value.volatility
    if (dd > 0.3 || vol > 0.4) return '极高'
    if (dd > 0.15 || vol > 0.25) return '高'
    if (dd > 0.08 || vol > 0.15) return '中'
    return '低'
  })

  const riskGradeClass = computed(() => {
    const grade = riskGrade.value
    if (grade === '极高') return 'grade-critical'
    if (grade === '高') return 'grade-high'
    if (grade === '中') return 'grade-medium'
    return 'grade-low'
  })

  const riskGradeDesc = computed(() => {
    const m = riskMetrics.value
    if (m.maxDrawdown < -0.3) return '回撤风险极大，建议降低仓位'
    if (m.volatility > 0.3) return '波动剧烈，建议优化策略参数'
    return '风险可控，建议持续监控'
  })

  // P10: Alpha/Beta 基准对比解读
  const alphaNarrative = computed(() => {
    const a = riskMetrics.value.alpha
    if (a > 0.05) return '优秀：策略超额收益显著（>5%/年），主动管理能力突出'
    if (a > 0.01) return '良好：策略有正超额收益，能够跑赢基准'
    if (a > 0) return '一般：策略勉强跑赢基准，超额收益有限'
    if (a > -0.01) return '偏弱：策略小幅落后基准，建议优化策略逻辑'
    return '较差：策略大幅落后基准，需要重新评估策略有效性'
  })

  const betaNarrative = computed(() => {
    const b = riskMetrics.value.beta
    if (b > 1.5) return '高波动：策略波动约为市场的1.5倍以上，适合高风险偏好'
    if (b > 1.2) return '偏激进：策略对市场敏感，涨跌幅度大于市场'
    if (b > 0.8) return '中性：策略与市场联动性适中'
    if (b > 0.5) return '防御型：策略波动低于市场，适合保守投资者'
    return '高度防御：策略几乎与市场无关，需要进一步分析'
  })

  const infoRatioNarrative = computed(() => {
    const ir = riskMetrics.value.infoRatio
    if (ir > 1) return '优秀：信息比率>1，单位跟踪误差换来超额收益突出'
    if (ir > 0.5) return '良好：信息比率>0.5，超额收益稳定性较好'
    if (ir > 0) return '一般：信息比率为正，超额收益尚能覆盖跟踪误差'
    return '较差：信息比率为负，超额收益无法弥补跟踪误差'
  })

  const trackingError = computed(() => {
    // 简化估算：跟踪误差 ≈ 波动率 × √(1 - 相关系数²)
    const vol = riskMetrics.value.volatility
    const corr = riskMetrics.value.correlation
    return vol * Math.sqrt(Math.max(0, 1 - corr * corr))
  })

  const recentReturns = computed(() => {
    const r = lastResult.value
    const timestamps = normalizedTimestamps.value
    if (!r || !timestamps.length) return []
    return timestamps.slice(-30).map((date, i) => {
      const actualIdx = timestamps.length - Math.min(30, timestamps.length) + i
      return {
        date,
        ret: r.returns?.[actualIdx] || 0,
        nav: r.equityCurve?.[actualIdx] || 0
      }
    })
  })

  return {
    lastResult,
    hasData,
    normalizedTimestamps,
    normalizedReturns,
    varConfidence,
    riskPeriod,
    benchmark,
    riskMetrics,
    activeVar,
    activeCVar,
    riskGrade,
    riskGradeClass,
    riskGradeDesc,
    alphaNarrative,
    betaNarrative,
    infoRatioNarrative,
    trackingError,
    recentReturns
  }
}
