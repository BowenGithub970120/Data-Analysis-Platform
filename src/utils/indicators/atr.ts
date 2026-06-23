/**
 * ATR —— 平均真实波幅（Average True Range）
 *
 *   TR = max(high - low, |high - prevClose|, |low - prevClose|
 *   ATR(period) = EMA(TR, period)   // Wilder 平滑
 *
 * 常用：period = 14
 *   ATR 用于衡量价格波动幅度/风险水平
 */

export interface AtrResult {
  atr: number[]
  tr: number[]
  period: number
}

export function calcATR(highs: number[], lows: number[], closes: number[], period = 14): AtrResult {
  const n = highs.length
  if (!n || n < 2) {
    return {
      atr: new Array(n).fill(0),
      tr: new Array(n).fill(0),
      period
    }
  }

  const tr: number[] = []
  tr.push(highs[0] - lows[0])
  for (let i = 1; i < n; i++) {
    const v1 = highs[i] - lows[i]
    const v2 = Math.abs(highs[i] - closes[i - 1])
    const v3 = Math.abs(lows[i] - closes[i - 1])
    tr.push(Math.max(v1, v2, v3))
  }

  // Wilder 平滑（等价于 EMA(period)）
  const atr: number[] = new Array(n).fill(0)
  // 第一期用简单平均
  let atrVal = 0
  for (let i = 0; i < period; i++) atrVal += tr[i]
  atrVal /= period
  atr[period - 1] = atrVal

  for (let i = period; i < n; i++) {
    atrVal = (atrVal * (period - 1) + tr[i]) / period
    atr[i] = atrVal
  }

  return { atr, tr, period }
}
