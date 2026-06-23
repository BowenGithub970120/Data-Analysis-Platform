/**
 * 布林带（Bollinger Bands）
 *
 *   中轨 = MA(period)
 *   上轨 = 中轨 + stdDev * σ(period)
 *   下轨 = 中轨 - stdDev * σ(period)
 *
 * 常用：period = 20, stdDev = 2
 */

import { sma, stdDev } from './_shared'

export interface BollingerResult {
  mid: number[] // 中轨 = MA
  upper: number[] // 上轨
  lower: number[] // 下轨
  period: number
  stdDev: number
}

export function calcBollinger(prices: number[], period = 20, stdDevMul = 2): BollingerResult {
  const n = prices.length
  const mid = sma(prices, period)
  const upper: number[] = new Array(n).fill(0)
  const lower: number[] = new Array(n).fill(0)

  // 用滑动窗口计算标准差
  for (let i = 0; i < n; i++) {
    if (i < period - 1) {
      continue
    }
    const window: number[] = []
    for (let j = i - period + 1; j <= i; j++) {
      window.push(prices[j])
    }
    const sd = stdDev(window)
    upper[i] = mid[i] + stdDevMul * sd
    lower[i] = mid[i] - stdDevMul * sd
  }

  return { mid, upper, lower, period, stdDev: stdDevMul }
}
