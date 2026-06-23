/**
 * RSI —— 相对强弱指数（Relative Strength Index）
 *
 * RSI = 100 - 100 / (1 + RS)
 *   其中 RS = (平均涨幅) / (平均跌幅)，使用 Wilder 平滑（等价于 EMA(period)）
 *
 * 常用周期：14
 *   RSI > 70 → 超买
 *   RSI < 30 → 超卖
 */

export interface RsiResult {
  rsi: number[]
  period: number
}

export function calcRSI(prices: number[], period = 14): RsiResult {
  const n = prices.length
  const rsiArr: number[] = new Array(n).fill(0)
  if (!n || period <= 0 || n < period + 1) return { rsi: rsiArr, period }

  // 计算每日涨跌幅（gain / loss），loss 取绝对值
  const gains: number[] = []
  const losses: number[] = []
  for (let i = 1; i < n; i++) {
    const diff = prices[i] - prices[i - 1]
    gains.push(diff > 0 ? diff : 0)
    losses.push(diff < 0 ? -diff : 0)
  }

  // 第一期：简单平均值（前 period 个 day 的平均）
  let avgGain = 0
  let avgLoss = 0
  for (let i = 0; i < period; i++) {
    avgGain += gains[i]
    avgLoss += losses[i]
  }
  avgGain /= period
  avgLoss /= period

  // 第 period + 1 位开始有 RSI（索引 period）
  if (avgLoss === 0) {
    rsiArr[period] = 100
  } else {
    const rs = avgGain / avgLoss
    rsiArr[period] = 100 - 100 / (1 + rs)
  }

  // 使用 Wilder 平滑（等价于 EMA(period)）
  for (let i = period; i < gains.length; i++) {
    avgGain = (avgGain * (period - 1) + gains[i]) / period
    avgLoss = (avgLoss * (period - 1) + losses[i]) / period
    if (avgLoss === 0) {
      rsiArr[i + 1] = 100
    } else {
      const rs = avgGain / avgLoss
      rsiArr[i + 1] = 100 - 100 / (1 + rs)
    }
  }

  return { rsi: rsiArr, period }
}
