/**
 * useKlineIndicators
 *
 * 基于 K 线数据（high/low/median/average/date）
 * 计算所有可选的技术指标，并提供解读。
 *
 * 设计原则：
 * - 输入：KlineItem[]（来自 useBeefImportKline.klineData）
 * - 状态：各指标的开关 + 参数配置
 * - 输出：已计算的结果（纯数据）+ 解读列表（用于弹窗）
 * - 纯计算，无副作用，computed 驱动；不持有 DOM
 */

import { computed, reactive } from 'vue'
import type { KlineItem } from './useBeefImportKline'
import {
  calcMA,
  calcEMA,
  calcRSI,
  calcBollinger,
  calcATR,
  calcMACD,
  calcKDJ,
  type MaResult,
  type EmaResult,
  type RsiResult,
  type BollingerResult,
  type AtrResult,
  type MacdResult,
  type KdjResult
} from '@/utils/indicators'

/** 信号方向 */
export type IndicatorSignal = 'bullish' | 'bearish' | 'neutral'

/** 单条解读 */
export interface IndicatorInsight {
  key: string // 唯一 key，如 'MA20'
  name: string // 显示名
  enabled: boolean // 是否启用
  signal: IndicatorSignal // 当前信号
  currentValue: string // 当前值（格式化）
  detail: string // 详细解读
  params: string // 参数展示，如 "20"
  seriesType: 'main' | 'sub' // 主图/副图
}

/** 可配置的指标开关 + 参数 */
export interface IndicatorSwitch {
  enabled: boolean
}
export interface MaConfig extends IndicatorSwitch {
  shortPeriod: number
  longPeriod: number
}
export interface EmaConfig extends IndicatorSwitch {
  period: number
}
export interface RsiConfig extends IndicatorSwitch {
  period: number
}
export interface BollConfig extends IndicatorSwitch {
  period: number
  stdDev: number
}
export interface AtrConfig extends IndicatorSwitch {
  period: number
}
export interface MacdConfig extends IndicatorSwitch {
  fast: number
  slow: number
  signal: number
}
export interface KdjConfig extends IndicatorSwitch {
  n: number
  m1: number
  m2: number
}

export interface IndicatorConfig {
  ma: MaConfig
  ema: EmaConfig
  rsi: RsiConfig
  boll: BollConfig
  atr: AtrConfig
  macd: MacdConfig
  kdj: KdjConfig
}

const defaultConfig: IndicatorConfig = {
  ma: { enabled: true, shortPeriod: 5, longPeriod: 20 },
  ema: { enabled: false, period: 12 },
  rsi: { enabled: true, period: 14 },
  boll: { enabled: false, period: 20, stdDev: 2 },
  atr: { enabled: false, period: 14 },
  macd: { enabled: false, fast: 12, slow: 26, signal: 9 },
  kdj: { enabled: false, n: 9, m1: 3, m2: 3 }
}

/** indicator 显示顺序 */
export const INDICATOR_ORDER: (keyof IndicatorConfig)[] = [
  'ma',
  'ema',
  'boll',
  'rsi',
  'macd',
  'kdj',
  'atr'
]

/** 每个指标是否主图叠加（否则副图） */
export const INDICATOR_SERIES: Record<keyof IndicatorConfig, 'main' | 'sub'> = {
  ma: 'main',
  ema: 'main',
  boll: 'main',
  rsi: 'sub',
  atr: 'sub',
  macd: 'sub',
  kdj: 'sub'
}

export interface ComputedIndicators {
  ma: { short: MaResult; long: MaResult } | null
  ema: EmaResult | null
  rsi: RsiResult | null
  boll: BollingerResult | null
  atr: AtrResult | null
  macd: MacdResult | null
  kdj: KdjResult | null
}

/** Alias for ComputedIndicators — used by chart option builder */
export type IndicatorResults = ComputedIndicators

export function useKlineIndicators(klineData: () => KlineItem[]) {
  const config = reactive<IndicatorConfig>({ ...defaultConfig } as IndicatorConfig)

  // 价格序列（按时间升序）—— median 作为收盘价近似
  const closes = computed(() => klineData().map((d) => d.median))
  const highs = computed(() => klineData().map((d) => d.high))
  const lows = computed(() => klineData().map((d) => d.low))

  const indicators = computed<ComputedIndicators>(() => {
    const c = closes.value
    const h = highs.value
    const l = lows.value
    if (!c.length) {
      return { ma: null, ema: null, rsi: null, boll: null, atr: null, macd: null, kdj: null }
    }
    return {
      ma: config.ma.enabled
        ? { short: calcMA(c, config.ma.shortPeriod), long: calcMA(c, config.ma.longPeriod) }
        : null,
      ema: config.ema.enabled ? calcEMA(c, config.ema.period) : null,
      rsi: config.rsi.enabled ? calcRSI(c, config.rsi.period) : null,
      boll: config.boll.enabled ? calcBollinger(c, config.boll.period, config.boll.stdDev) : null,
      atr: config.atr.enabled ? calcATR(h, l, c, config.atr.period) : null,
      macd: config.macd.enabled
        ? calcMACD(c, config.macd.fast, config.macd.slow, config.macd.signal)
        : null,
      kdj: config.kdj.enabled ? calcKDJ(h, l, c, config.kdj.n, config.kdj.m1, config.kdj.m2) : null
    }
  })

  /** 最后一个有效值（跳过为 0 的前导 period-1 位） */
  function lastValid(arr: number[] | undefined | null): number {
    if (!arr || !arr.length) return 0
    for (let i = arr.length - 1; i >= 0; i--) {
      if (arr[i] !== 0 && !isNaN(arr[i])) return arr[i]
    }
    return 0
  }

  const insights = computed<IndicatorInsight[]>(() => {
    const c = closes.value
    if (!c.length) return []
    const n = c.length
    const lastPrice = c[n - 1]
    const result: IndicatorInsight[] = []

    // —— 双均线（MA） ——
    const ma = indicators.value.ma
    if (ma) {
      const maShort = ma.short
      const maLong = ma.long

      // 生成每条均线的独立解读
      const maItems: { key: string; arr: number[]; name: string; period: number }[] = [
        { key: 'MA_SHORT', arr: maShort.ma, name: maShort.name, period: config.ma.shortPeriod },
        { key: 'MA_LONG', arr: maLong.ma, name: maLong.name, period: config.ma.longPeriod }
      ]

      for (const mi of maItems) {
        const v = lastValid(mi.arr)
        let signal: IndicatorSignal = 'neutral'
        let detail = `当前 ${mi.name} = ${v.toFixed(2)}。`
        const cross: number[] = []
        for (let i = Math.max(1, n - 5); i < n; i++) {
          if (mi.arr[i] === 0) continue
          if (c[i - 1] < mi.arr[i - 1] && c[i] > mi.arr[i]) cross.push(1)
          if (c[i - 1] > mi.arr[i - 1] && c[i] < mi.arr[i]) cross.push(-1)
        }
        if (cross.includes(1)) {
          signal = 'bullish'
          detail += `价格向上突破 ${mi.name}（金叉特征），短期趋势转强。`
        } else if (cross.includes(-1)) {
          signal = 'bearish'
          detail += `价格跌破 ${mi.name}（死叉特征），短期趋势转弱。`
        } else if (lastPrice > v) {
          signal = 'bullish'
          detail += `价格在 ${mi.name} 上方，均线支撑有效。`
        } else if (lastPrice < v) {
          signal = 'bearish'
          detail += `价格在 ${mi.name} 下方，均线构成压力。`
        } else {
          detail += `价格贴近 ${mi.name}，多空胶着。`
        }

        result.push({
          key: mi.key,
          name: mi.name,
          enabled: config.ma.enabled,
          signal,
          currentValue: v.toFixed(2),
          detail,
          params: `周期 ${mi.period}`,
          seriesType: INDICATOR_SERIES.ma
        })
      }

      // 金叉/死叉：MA5 穿越 MA20
      let crossSignal: IndicatorSignal = 'neutral'
      let crossDetail = ''
      const crossEvents: number[] = []
      for (let i = Math.max(1, n - 10); i < n; i++) {
        if (maShort.ma[i] === 0 || maLong.ma[i] === 0) continue
        if (maShort.ma[i - 1] <= maLong.ma[i - 1] && maShort.ma[i] > maLong.ma[i])
          crossEvents.push(1)
        if (maShort.ma[i - 1] >= maLong.ma[i - 1] && maShort.ma[i] < maLong.ma[i])
          crossEvents.push(-1)
      }
      if (crossEvents.includes(1)) {
        crossSignal = 'bullish'
        crossDetail = `${maShort.name} 向上穿越 ${maLong.name}（金叉），强烈的趋势转强信号。`
      } else if (crossEvents.includes(-1)) {
        crossSignal = 'bearish'
        crossDetail = `${maShort.name} 向下穿越 ${maLong.name}（死叉），强烈的趋势转弱信号。`
      } else if (lastValid(maShort.ma) > lastValid(maLong.ma)) {
        crossSignal = 'bullish'
        crossDetail = `${maShort.name} 在 ${maLong.name} 上方，多头排列。`
      } else {
        crossSignal = 'bearish'
        crossDetail = `${maShort.name} 在 ${maLong.name} 下方，空头排列。`
      }

      result.push({
        key: 'MA_CROSS',
        name: `${maShort.name}×${maLong.name}`,
        enabled: config.ma.enabled,
        signal: crossSignal,
        currentValue: `${maShort.name} ${lastValid(maShort.ma).toFixed(2)} / ${maLong.name} ${lastValid(maLong.ma).toFixed(2)}`,
        detail: crossDetail,
        params: `双均线交叉 ${config.ma.shortPeriod}/${config.ma.longPeriod}`,
        seriesType: INDICATOR_SERIES.ma
      })
    }

    // —— EMA ——
    const ema = indicators.value.ema
    if (ema && ema.ema.length) {
      const v = lastValid(ema.ema)
      let signal: IndicatorSignal = 'neutral'
      let detail = `当前 ${ema.name} = ${v.toFixed(2)}。`
      if (lastPrice > v) {
        signal = 'bullish'
        detail += `价格在 ${ema.name} 上方，指数均线支撑。`
      } else if (lastPrice < v) {
        signal = 'bearish'
        detail += `价格在 ${ema.name} 下方，指数均线压力。`
      } else {
        detail += `价格贴近 ${ema.name}。`
      }

      result.push({
        key: 'EMA',
        name: `EMA${config.ema.period}`,
        enabled: config.ema.enabled,
        signal,
        currentValue: v.toFixed(2),
        detail,
        params: `周期 ${config.ema.period}`,
        seriesType: INDICATOR_SERIES.ema
      })
    }

    // —— 布林带 ——
    const boll = indicators.value.boll
    if (boll) {
      const upper = lastValid(boll.upper)
      const lower = lastValid(boll.lower)
      const mid = lastValid(boll.mid)
      let signal: IndicatorSignal = 'neutral'
      let detail = `当前中轨 ${mid.toFixed(2)}，上轨 ${upper.toFixed(2)}，下轨 ${lower.toFixed(2)}。`
      if (lastPrice < lower) {
        signal = 'bullish'
        detail += '价格跌破下轨，短期处于超卖区域，可能出现反弹。'
      } else if (lastPrice > upper) {
        signal = 'bearish'
        detail += '价格突破上轨，短期处于超买区域，注意回调风险。'
      } else if (lastPrice > mid) {
        signal = 'bullish'
        detail += '价格在中轨上方，偏强运行。'
      } else {
        signal = 'bearish'
        detail += '价格在中轨下方，偏弱运行。'
      }

      result.push({
        key: 'BOLL',
        name: '布林带',
        enabled: config.boll.enabled,
        signal,
        currentValue: `中 ${mid.toFixed(2)}`,
        detail,
        params: `周期 ${config.boll.period}，标准差 ${config.boll.stdDev}`,
        seriesType: INDICATOR_SERIES.boll
      })
    }

    // —— RSI ——
    const rsi = indicators.value.rsi
    if (rsi) {
      const v = lastValid(rsi.rsi)
      let signal: IndicatorSignal = 'neutral'
      let detail: string
      if (v < 30) {
        signal = 'bullish'
        detail = `RSI = ${v.toFixed(2)}，低于 30，进入超卖区间，反弹概率较高。`
      } else if (v > 70) {
        signal = 'bearish'
        detail = `RSI = ${v.toFixed(2)}，高于 70，进入超买区间，注意回调。`
      } else if (v > 50) {
        signal = 'bullish'
        detail = `RSI = ${v.toFixed(2)}，在 50~70 之间，偏强。`
      } else if (v < 50) {
        signal = 'bearish'
        detail = `RSI = ${v.toFixed(2)}，在 30~50 之间，偏弱。`
      } else {
        detail = `RSI = ${v.toFixed(2)}，中性。`
      }

      result.push({
        key: 'RSI',
        name: `RSI${config.rsi.period}`,
        enabled: config.rsi.enabled,
        signal,
        currentValue: v.toFixed(2),
        detail,
        params: `周期 ${config.rsi.period}`,
        seriesType: INDICATOR_SERIES.rsi
      })
    }

    // —— MACD ——
    const macd = indicators.value.macd
    if (macd) {
      const dif = lastValid(macd.dif)
      const dea = lastValid(macd.dea)
      const m = lastValid(macd.macd)
      let signal: IndicatorSignal = 'neutral'
      let detail = `DIF = ${dif.toFixed(2)}，DEA = ${dea.toFixed(2)}，MACD柱 = ${m.toFixed(2)}。`

      // 最近 3 天内是否出现金叉/死叉
      let cross = 0
      for (let i = Math.max(1, n - 3); i < n; i++) {
        if (macd.dif[i - 1] <= macd.dea[i - 1] && macd.dif[i] > macd.dea[i]) cross = 1
        if (macd.dif[i - 1] >= macd.dea[i - 1] && macd.dif[i] < macd.dea[i]) cross = -1
      }
      if (cross === 1) {
        signal = 'bullish'
        detail += 'DIF 向上穿越 DEA（金叉），趋势转强信号。'
      } else if (cross === -1) {
        signal = 'bearish'
        detail += 'DIF 向下穿越 DEA（死叉），趋势转弱信号。'
      } else if (dif > 0 && dea > 0) {
        signal = 'bullish'
        detail += 'DIF 与 DEA 均在零轴上方，整体偏多。'
      } else if (dif < 0 && dea < 0) {
        signal = 'bearish'
        detail += 'DIF 与 DEA 均在零轴下方，整体偏空。'
      } else {
        detail += 'DIF 与 DEA 在零轴附近交叉，趋势不明朗。'
      }

      result.push({
        key: 'MACD',
        name: 'MACD',
        enabled: config.macd.enabled,
        signal,
        currentValue: `${dif.toFixed(2)} / ${dea.toFixed(2)}`,
        detail,
        params: `${config.macd.fast},${config.macd.slow},${config.macd.signal}`,
        seriesType: INDICATOR_SERIES.macd
      })
    }

    // —— KDJ ——
    const kdj = indicators.value.kdj
    if (kdj) {
      const k = lastValid(kdj.k)
      const d = lastValid(kdj.d)
      const j = lastValid(kdj.j)
      let signal: IndicatorSignal = 'neutral'
      let detail = `K = ${k.toFixed(2)}，D = ${d.toFixed(2)}，J = ${j.toFixed(2)}。`
      if (k < 20 && d < 20) {
        signal = 'bullish'
        detail += 'K/D 均低于 20，进入超卖区域。'
      } else if (k > 80 && d > 80) {
        signal = 'bearish'
        detail += 'K/D 均高于 80，进入超买区域。'
      } else if (k > d) {
        signal = 'bullish'
        detail += 'K 线在 D 线上方，动能偏强。'
      } else {
        signal = 'bearish'
        detail += 'K 线在 D 线下方，动能偏弱。'
      }

      result.push({
        key: 'KDJ',
        name: 'KDJ',
        enabled: config.kdj.enabled,
        signal,
        currentValue: `K ${k.toFixed(2)}/D ${d.toFixed(2)}`,
        detail,
        params: `${config.kdj.n},${config.kdj.m1},${config.kdj.m2}`,
        seriesType: INDICATOR_SERIES.kdj
      })
    }

    // —— ATR ——
    const atr = indicators.value.atr
    if (atr) {
      const v = lastValid(atr.atr)
      // 参考最近 30 天 ATR 的均值
      const window: number[] = []
      for (let i = Math.max(0, n - 30); i < n; i++) if (atr.atr[i] !== 0) window.push(atr.atr[i])
      const avg = window.length ? window.reduce((a, b) => a + b, 0) / window.length : 0
      const ratio = avg > 0 ? v / avg : 1
      let signal: IndicatorSignal = 'neutral'
      let detail = `当前 ATR = ${v.toFixed(2)}，近 30 日均值 ≈ ${avg.toFixed(2)}。`
      if (ratio > 1.3) {
        signal = 'bullish'
        detail += '波动率明显上升（接近 1.3x 均值），市场情绪活跃，注意交易节奏。'
      } else if (ratio < 0.7) {
        signal = 'bearish'
        detail += '波动率明显下降（低于 0.7x 均值），市场横盘收敛，等待突破。'
      } else {
        detail += '波动率处于正常水平。'
      }

      result.push({
        key: 'ATR',
        name: `ATR${config.atr.period}`,
        enabled: config.atr.enabled,
        signal,
        currentValue: v.toFixed(2),
        detail,
        params: `周期 ${config.atr.period}`,
        seriesType: INDICATOR_SERIES.atr
      })
    }

    return result
  })

  /** 启用的主图指标数（用于主图叠加） */
  const mainChartCount = computed(
    () =>
      INDICATOR_ORDER.filter(
        (k) => INDICATOR_SERIES[k] === 'main' && (config[k] as IndicatorSwitch).enabled
      ).length
  )

  /** 启用的副图指标数（用于副图高度分配） */
  const subChartCount = computed(
    () =>
      INDICATOR_ORDER.filter(
        (k) => INDICATOR_SERIES[k] === 'sub' && (config[k] as IndicatorSwitch).enabled
      ).length
  )

  /** 综合建议：将各启用指标的信号综合 */
  const summary = computed(() => {
    const active = insights.value.filter((i) => i.enabled)
    if (!active.length) return { bullish: 0, bearish: 0, neutral: 0, verdict: '暂无信号' as string }
    const bullish = active.filter((i) => i.signal === 'bullish').length
    const bearish = active.filter((i) => i.signal === 'bearish').length
    const neutral = active.filter((i) => i.signal === 'neutral').length
    let verdict: string
    if (bullish - bearish >= 2) verdict = '多数指标偏多，整体偏强'
    else if (bearish - bullish >= 2) verdict = '多数指标偏空，整体偏弱'
    else if (bullish > bearish) verdict = '信号略偏多，建议观望+轻仓'
    else if (bearish > bullish) verdict = '信号略偏空，建议观望'
    else verdict = '多空信号均衡，维持中性'
    return { bullish, bearish, neutral, verdict }
  })

  return {
    config,
    indicators,
    insights,
    summary,
    mainChartCount,
    subChartCount
  }
}
