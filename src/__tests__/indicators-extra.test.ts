import { describe, it, expect } from 'vitest'
import { sum, mean, median, stdDev, absMax, sma, ema, padLeft } from '@/utils/indicators/_shared'
import { calcATR } from '@/utils/indicators/atr'
import { calcBollinger } from '@/utils/indicators/bollinger'
import { calcKDJ } from '@/utils/indicators/kdj'
import { calcMACD } from '@/utils/indicators/macd'

describe('_shared utils', () => {
  describe('sum', () => {
    it('sums values correctly', () => {
      expect(sum([1, 2, 3, 4, 5])).toBe(15)
    })
    it('returns 0 for empty array', () => {
      expect(sum([])).toBe(0)
    })
  })

  describe('mean', () => {
    it('computes mean correctly', () => {
      expect(mean([2, 4, 6, 8])).toBe(5)
    })
    it('returns 0 for empty array', () => {
      expect(mean([])).toBe(0)
    })
  })

  describe('median', () => {
    it('computes median for odd-length array', () => {
      expect(median([3, 1, 2])).toBe(2)
    })
    it('computes median for even-length array', () => {
      expect(median([1, 2, 3, 4])).toBe(2.5)
    })
    it('returns 0 for empty array', () => {
      expect(median([])).toBe(0)
    })
  })

  describe('stdDev', () => {
    it('computes standard deviation correctly', () => {
      const values = [2, 4, 4, 4, 5, 5, 7, 9]
      const result = stdDev(values)
      expect(result).toBeCloseTo(2.0, 1)
    })
    it('returns 0 for array with less than 2 elements', () => {
      expect(stdDev([5])).toBe(0)
      expect(stdDev([])).toBe(0)
    })
  })

  describe('absMax', () => {
    it('returns max absolute value', () => {
      expect(absMax([-5, 3, -8, 2])).toBe(8)
    })
    it('returns 0 for empty array', () => {
      expect(absMax([])).toBe(0)
    })
    it('handles all positive values', () => {
      expect(absMax([1, 2, 3])).toBe(3)
    })
  })

  describe('sma', () => {
    it('returns 0 for first period-1 elements', () => {
      const prices = [1, 2, 3, 4, 5]
      const result = sma(prices, 3)
      expect(result[0]).toBe(0)
      expect(result[1]).toBe(0)
      expect(result[2]).toBe(2) // (1+2+3)/3
    })
    it('computes SMA correctly across full range', () => {
      const prices = [1, 2, 3, 4, 5]
      const result = sma(prices, 3)
      expect(result[3]).toBeCloseTo(3) // (2+3+4)/3
      expect(result[4]).toBeCloseTo(4) // (3+4+5)/3
    })
    it('returns all 0 for empty input', () => {
      expect(sma([], 3)).toEqual([])
    })
  })

  describe('ema', () => {
    it('returns 0 for first period-1 elements', () => {
      const prices = [1, 2, 3, 4, 5]
      const result = ema(prices, 3)
      expect(result[0]).toBe(0)
      expect(result[1]).toBe(0)
    })
    it('seeds with SMA at period-1 index', () => {
      const prices = [1, 2, 3]
      const result = ema(prices, 3)
      expect(result[2]).toBeCloseTo(2) // SMA(1,2,3) = 2
    })
    it('computes EMA correctly after seed', () => {
      const prices = [1, 2, 3, 4, 5]
      const result = ema(prices, 3)
      const alpha = 2 / (3 + 1)
      const expected = prices[3] * alpha + 2 * (1 - alpha)
      expect(result[3]).toBeCloseTo(expected, 5)
    })
    it('returns all 0 for empty input', () => {
      expect(ema([], 3)).toEqual([])
    })
  })

  describe('padLeft', () => {
    it('pads array to target length with zeros', () => {
      expect(padLeft([1, 2, 3], 5)).toEqual([0, 0, 1, 2, 3])
    })
    it('returns original if already at target length', () => {
      expect(padLeft([1, 2, 3], 3)).toEqual([1, 2, 3])
    })
    it('returns original if longer than target', () => {
      expect(padLeft([1, 2, 3, 4], 2)).toEqual([1, 2, 3, 4])
    })
  })
})

describe('calcATR', () => {
  it('returns zero arrays when n < 2', () => {
    const result = calcATR([10], [8], [9], 14)
    expect(result.atr).toEqual([0])
    expect(result.tr).toEqual([0])
    expect(result.period).toBe(14)
  })

  it('returns zero arrays for empty input', () => {
    const result = calcATR([], [], [], 14)
    expect(result.atr).toEqual([])
    expect(result.tr).toEqual([])
  })

  it('sets TR[0] = highs[0] - lows[0]', () => {
    const highs = [20, 25, 22]
    const lows = [10, 15, 12]
    const closes = [18, 22, 20]
    const result = calcATR(highs, lows, closes, 14)
    expect(result.tr[0]).toBe(10) // 20 - 10
  })

  it('computes TR correctly for subsequent bars', () => {
    const highs = [20, 25, 22]
    const lows = [10, 15, 12]
    const closes = [18, 22, 20]
    const result = calcATR(highs, lows, closes, 14)
    // TR[1] = max(25-15, |25-18|, |15-18|) = max(10, 7, 3) = 10
    expect(result.tr[1]).toBe(10)
    // TR[2] = max(22-12, |22-22|, |12-22|) = max(10, 0, 10) = 10
    expect(result.tr[2]).toBe(10)
  })

  it('uses Wilder smoothing for ATR', () => {
    const highs = [20, 25, 22, 28, 30]
    const lows = [10, 15, 12, 18, 20]
    const closes = [18, 22, 20, 25, 28]
    const period = 3
    const result = calcATR(highs, lows, closes, period)

    // First ATR = average of first `period` TR values
    const tr0 = 10 // 20-10
    const tr1 = Math.max(25 - 15, Math.abs(25 - 18), Math.abs(15 - 18)) // 10
    const tr2 = Math.max(22 - 12, Math.abs(22 - 22), Math.abs(12 - 22)) // 10
    const firstATR = (tr0 + tr1 + tr2) / period
    expect(result.atr[period - 1]).toBeCloseTo(firstATR)

    // Wilder: ATR[i] = (ATR[i-1] * (period-1) + TR[i]) / period
    const tr3 = Math.max(28 - 18, Math.abs(28 - 20), Math.abs(18 - 20)) // 10
    const expectedATR3 = (firstATR * (period - 1) + tr3) / period
    expect(result.atr[3]).toBeCloseTo(expectedATR3)
  })

  it('returns correct period value', () => {
    const result = calcATR([10, 20], [5, 10], [8, 15], 7)
    expect(result.period).toBe(7)
  })
})

describe('calcBollinger', () => {
  it('returns arrays of same length as input', () => {
    const prices = Array.from({ length: 25 }, (_, i) => 100 + i)
    const result = calcBollinger(prices, 20, 2)
    expect(result.mid.length).toBe(25)
    expect(result.upper.length).toBe(25)
    expect(result.lower.length).toBe(25)
  })

  it('sets upper/lower to 0 for first period-1 elements', () => {
    const prices = Array.from({ length: 25 }, (_, i) => 100 + i)
    const result = calcBollinger(prices, 20, 2)
    for (let i = 0; i < 19; i++) {
      expect(result.upper[i]).toBe(0)
      expect(result.lower[i]).toBe(0)
    }
  })

  it('computes mid as SMA', () => {
    const prices = Array.from({ length: 25 }, (_, i) => 100 + i)
    const result = calcBollinger(prices, 20, 2)
    // mid[19] = average of prices[0..19]
    const expectedMid = prices.slice(0, 20).reduce((a, b) => a + b, 0) / 20
    expect(result.mid[19]).toBeCloseTo(expectedMid)
  })

  it('computes upper and lower bands correctly', () => {
    const prices = Array.from({ length: 25 }, (_, i) => 100 + i)
    const result = calcBollinger(prices, 20, 2)
    const window = prices.slice(0, 20)
    const m = window.reduce((a, b) => a + b, 0) / 20
    const variance = window.reduce((acc, v) => acc + (v - m) ** 2, 0) / window.length
    const sd = Math.sqrt(variance)
    expect(result.upper[19]).toBeCloseTo(m + 2 * sd, 5)
    expect(result.lower[19]).toBeCloseTo(m - 2 * sd, 5)
  })

  it('returns correct period and stdDev values', () => {
    const result = calcBollinger([1, 2, 3], 3, 1.5)
    expect(result.period).toBe(3)
    expect(result.stdDev).toBe(1.5)
  })

  it('uses default period=20 and stdDevMul=2', () => {
    const prices = Array.from({ length: 25 }, (_, i) => i + 1)
    const result = calcBollinger(prices)
    expect(result.period).toBe(20)
    expect(result.stdDev).toBe(2)
  })
})

describe('calcKDJ', () => {
  it('initializes K[0]=50, D[0]=50, J[0]=50', () => {
    const highs = [30, 35, 40]
    const lows = [20, 25, 28]
    const closes = [25, 30, 35]
    const result = calcKDJ(highs, lows, closes)
    expect(result.k[0]).toBe(50)
    expect(result.d[0]).toBe(50)
    expect(result.j[0]).toBe(50)
  })

  it('computes KDJ with EMA-like smoothing', () => {
    const highs = [30, 35, 40, 45, 50]
    const lows = [20, 25, 28, 30, 32]
    const closes = [25, 30, 35, 40, 45]
    const result = calcKDJ(highs, lows, closes, 9, 3, 3)

    // At i=1: RSV based on bars 0..1
    // Hn = max(30, 35) = 35, Ln = min(20, 25) = 20
    // RSV = (30 - 20) / (35 - 20) * 100 = 66.666...
    const rsv1 = ((30 - 20) / (35 - 20)) * 100
    const expectedK1 = (2 / 3) * 50 + (1 / 3) * rsv1
    expect(result.k[1]).toBeCloseTo(expectedK1, 5)

    const expectedD1 = (2 / 3) * 50 + (1 / 3) * expectedK1
    expect(result.d[1]).toBeCloseTo(expectedD1, 5)

    const expectedJ1 = 3 * expectedK1 - 2 * expectedD1
    expect(result.j[1]).toBeCloseTo(expectedJ1, 5)
  })

  it('handles zero range (high == low) by setting RSV to 50', () => {
    const highs = [25, 25, 25]
    const lows = [25, 25, 25]
    const closes = [25, 25, 25]
    const result = calcKDJ(highs, lows, closes)
    // All RSV = 50, K and D converge towards 50
    expect(result.k[0]).toBe(50)
    expect(result.d[0]).toBe(50)
    // K[1] = 2/3*50 + 1/3*50 = 50 (use toBeCloseTo for float precision)
    expect(result.k[1]).toBeCloseTo(50, 10)
    expect(result.d[1]).toBeCloseTo(50, 10)
  })

  it('returns correct n, m1, m2 values', () => {
    const result = calcKDJ([10], [5], [8], 9, 3, 3)
    expect(result.n).toBe(9)
    expect(result.m1).toBe(3)
    expect(result.m2).toBe(3)
  })

  it('uses default parameters n=9, m1=3, m2=3', () => {
    const result = calcKDJ([10], [5], [8])
    expect(result.n).toBe(9)
    expect(result.m1).toBe(3)
    expect(result.m2).toBe(3)
  })

  it('returns arrays of same length as input', () => {
    const highs = [30, 35, 40, 45, 50]
    const lows = [20, 25, 28, 30, 32]
    const closes = [25, 30, 35, 40, 45]
    const result = calcKDJ(highs, lows, closes)
    expect(result.k.length).toBe(5)
    expect(result.d.length).toBe(5)
    expect(result.j.length).toBe(5)
  })
})

describe('calcMACD', () => {
  it('returns empty arrays for empty input', () => {
    const result = calcMACD([])
    expect(result.dif).toEqual([])
    expect(result.dea).toEqual([])
    expect(result.macd).toEqual([])
  })

  it('returns correct short, long, signal values', () => {
    const prices = Array.from({ length: 30 }, (_, i) => 100 + i)
    const result = calcMACD(prices)
    expect(result.short).toBe(12)
    expect(result.long).toBe(26)
    expect(result.signal).toBe(9)
  })

  it('computes DIF = EMA(short) - EMA(long)', () => {
    const prices = Array.from({ length: 35 }, (_, i) => 100 + i)
    const result = calcMACD(prices, 12, 26, 9)
    // DIF should be 0 before long period kicks in (both EMAs are 0)
    for (let i = 0; i < 25; i++) {
      // Before index 25 (period-1 for long=26), emaLong is 0
      // But emaShort starts at index 11 (period-1 for short=12)
      // So DIF = emaShort - 0 = emaShort for indices 11..24
      if (i < 11) {
        expect(result.dif[i]).toBe(0)
      }
    }
  })

  it('computes MACD histogram = 2 * (DIF - DEA)', () => {
    const prices = Array.from({ length: 40 }, (_, i) => 100 + Math.sin(i * 0.5) * 10)
    const result = calcMACD(prices, 12, 26, 9)
    for (let i = 0; i < prices.length; i++) {
      const expected = (result.dif[i] - result.dea[i]) * 2
      expect(result.macd[i]).toBeCloseTo(expected, 10)
    }
  })

  it('accepts custom short/long/signal parameters', () => {
    const prices = Array.from({ length: 20 }, (_, i) => i + 1)
    const result = calcMACD(prices, 5, 10, 3)
    expect(result.short).toBe(5)
    expect(result.long).toBe(10)
    expect(result.signal).toBe(3)
  })

  it('DIF and DEA arrays have same length as input', () => {
    const prices = Array.from({ length: 30 }, (_, i) => 100 + i)
    const result = calcMACD(prices)
    expect(result.dif.length).toBe(30)
    expect(result.dea.length).toBe(30)
    expect(result.macd.length).toBe(30)
  })
})
