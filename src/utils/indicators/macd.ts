/**
 * MACD —— 指数平滑异同移动平均线
 *
 *   DIF = EMA(short) - EMA(long)
 *   DEA = EMA(DIF, signal)
 *   MACD = (DIF - DEA) * 2  // 柱状图
 *
 * 常用参数：short=12, long=26, signal=9
 */

import { ema } from './_shared'

export interface MacdResult {
  dif: number[] // 快线
  dea: number[] // 慢线
  macd: number[] // 柱状 = 2*(DIF-DEA)
  short: number
  long: number
  signal: number
}

export function calcMACD(prices: number[], short = 12, long = 26, signal = 9): MacdResult {
  const n = prices.length
  if (!n) return { dif: [], dea: [], macd: [], short, long, signal }

  const emaShort = ema(prices, short)
  const emaLong = ema(prices, long)
  const dif: number[] = []
  for (let i = 0; i < n; i++) dif.push(emaShort[i] - emaLong[i])

  const dea = ema(dif, signal)
  const macd: number[] = []
  for (let i = 0; i < n; i++) macd.push((dif[i] - dea[i]) * 2)

  return { dif, dea, macd, short, long, signal }
}
