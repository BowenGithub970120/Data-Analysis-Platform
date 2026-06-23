/**
 * indicator 计算通用工具 —— 纯函数，零依赖
 */

export function sum(values: number[]): number {
  return values.reduce((a, b) => a + b, 0)
}

export function mean(values: number[]): number {
  if (!values.length) return 0
  return sum(values) / values.length
}

export function median(values: number[]): number {
  if (!values.length) return 0
  const sorted = [...values].sort((a, b) => a - b)
  const mid = Math.floor(sorted.length / 2)
  return sorted.length % 2 === 0 ? (sorted[mid - 1] + sorted[mid]) / 2 : sorted[mid]
}

export function stdDev(values: number[]): number {
  if (values.length < 2) return 0
  const m = mean(values)
  const squared = values.map((v) => (v - m) ** 2)
  return Math.sqrt(sum(squared) / values.length)
}

export function absMax(values: number[]): number {
  if (!values.length) return 0
  return Math.max(...values.map((v) => Math.abs(v)))
}

/**
 * 简单移动均线（SMA / MA）—— 基础实现，其它文件调用
 * @param prices 价格序列（按时间升序，旧 → 新
 * @param period 窗口大小
 * @returns 等长数组，前面 period - 1 位为 null
 */
export function sma(prices: number[], period: number): number[] {
  if (!prices.length || period <= 0) return prices.map(() => 0)
  const result: number[] = []
  let windowSum = 0
  for (let i = 0; i < prices.length; i++) {
    windowSum += prices[i]
    if (i >= period) windowSum -= prices[i - period]
    result.push(i < period - 1 ? 0 : windowSum / period)
  }
  return result
}

/**
 * 指数移动均线（EMA）
 * EMA = (price_i * 2/(period+1) + EMA_{i-1} * (period-1)/(period+1)
 * 第一个有效值（period-1 位）用该位 SMA 作为种子
 */
export function ema(prices: number[], period: number): number[] {
  if (!prices.length || period <= 0) return prices.map(() => 0)
  const alpha = 2 / (period + 1)
  const result: number[] = []
  let prev = 0
  for (let i = 0; i < prices.length; i++) {
    if (i < period - 1) {
      result.push(0)
      continue
    }
    if (i === period - 1) {
      // 使用前 period 个值的 SMA 作为种子
      let seedSum = 0
      for (let j = 0; j <= i; j++) seedSum += prices[j]
      prev = seedSum / period
    } else {
      prev = prices[i] * alpha + prev * (1 - alpha)
    }
    result.push(prev)
  }
  return result
}

/**
 * 填充数组长度，确保输出与输入等长
 * 将计算函数作用于窗口，前 period - 1 位为 0
 */
export function padLeft(values: number[], total: number): number[] {
  if (values.length >= total) return values
  const pad = new Array<number>(total - values.length).fill(0)
  return pad.concat(values)
}
