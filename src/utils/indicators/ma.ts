/**
 * MA / EMA —— 均线计算（纯函数）
 *
 * MA（Simple Moving Average, 简单移动均线）
 *   MA(n) = sum(price_{i-n+1..i}) / n
 *
 * EMA（Exponential Moving Average, 指数移动均线）
 *   EMA(n) = price_i * 2/(n+1) + EMA_{i-1} * (n-1)/(n+1)
 */

import { sma, ema as _ema } from './_shared'

export interface MaResult {
  ma: number[]
  name: string
}

export function calcMA(prices: number[], period = 20): MaResult {
  return { ma: sma(prices, period), name: `MA${period}` }
}

export interface EmaResult {
  ema: number[]
  name: string
}

export function calcEMA(prices: number[], period = 12): EmaResult {
  return { ema: _ema(prices, period), name: `EMA${period}` }
}
