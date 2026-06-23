/**
 * KDJ —— 随机指标（Stochastic Oscillator）
 *
 *   RSV = (close - Ln) / (Hn - Ln) * 100
 *     其中 Hn/Ln 为最近 n 周期内最高/最低价
 *   K = SMA(RSV, m1)
 *   D = SMA(K, m2)
 *   J = 3K - 2D
 *
 * 常用：n=9, m1=3, m2=3
 */

export interface KdjResult {
  k: number[]
  d: number[]
  j: number[]
  n: number
  m1: number
  m2: number
}

/**
 * 计算 RSV，采用简化版：
 *   K[i] = 2/3 * K[i-1] + 1/3 * RSV[i]   // EMA-like
 *   D[i] = 2/3 * D[i-1] + 1/3 * K[i]
 *   初始 K[0] = 50, D[0] = 50
 */
export function calcKDJ(
  highs: number[],
  lows: number[],
  closes: number[],
  n = 9,
  m1 = 3,
  m2 = 3
): KdjResult {
  const len = highs.length
  const k: number[] = new Array(len).fill(50)
  const d: number[] = new Array(len).fill(50)
  const j: number[] = new Array(len).fill(50)

  for (let i = 0; i < len; i++) {
    // 计算最近 n 周期的最高最低价
    const start = Math.max(0, i - n + 1)
    let hh = -Infinity
    let ll = Infinity
    for (let j = start; j <= i; j++) {
      if (highs[j] > hh) hh = highs[j]
      if (lows[j] < ll) ll = lows[j]
    }
    const range = hh - ll
    const rsv = range === 0 ? 50 : ((closes[i] - ll) / range) * 100

    // EMA 平滑
    if (i === 0) {
      k[i] = 50
      d[i] = 50
    } else {
      k[i] = (2 / 3) * k[i - 1] + (1 / 3) * rsv
      d[i] = (2 / 3) * d[i - 1] + (1 / 3) * k[i]
    }
    j[i] = 3 * k[i] - 2 * d[i]
  }

  return { k, d, j, n, m1, m2 }
}
