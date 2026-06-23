import { describe, it, expect } from 'vitest'
import { calcMA, calcEMA } from '@/utils/indicators/ma'
import { calcRSI } from '@/utils/indicators/rsi'

describe('utils/indicators', () => {
  describe('calcMA', () => {
    it('returns empty array for empty input', () => {
      const result = calcMA([], 5)
      expect(result.ma).toEqual([])
      expect(result.name).toBe('MA5')
    })

    it('returns zero placeholders until period is filled', () => {
      const prices = [1, 2, 3, 4]
      const result = calcMA(prices, 5)
      expect(result.ma).toEqual([0, 0, 0, 0])
      expect(result.name).toBe('MA5')
    })

    it('computes simple moving average correctly', () => {
      const prices = [1, 2, 3, 4, 5, 6, 7]
      const result = calcMA(prices, 5)
      expect(result.name).toBe('MA5')
      expect(result.ma[0]).toBe(0)
      expect(result.ma[4]).toBe(3)
      expect(result.ma[5]).toBe(4)
      expect(result.ma[6]).toBe(5)
    })

    it('uses default period of 20', () => {
      const prices = Array.from({ length: 25 }, (_, i) => i + 1)
      const result = calcMA(prices)
      expect(result.name).toBe('MA20')
      expect(result.ma[19]).toBe(10.5)
    })
  })

  describe('calcEMA', () => {
    it('returns empty array for empty input', () => {
      const result = calcEMA([], 12)
      expect(result.ema).toEqual([])
      expect(result.name).toBe('EMA12')
    })

    it('computes exponential moving average', () => {
      const prices = [10, 11, 12, 13, 14]
      const result = calcEMA(prices, 3)
      expect(result.name).toBe('EMA3')
      expect(result.ema[0]).toBe(0)
      expect(result.ema[1]).toBe(0)
      expect(result.ema[2]).toBeCloseTo(11, 5)
      expect(result.ema[3]).toBeCloseTo(12, 5)
      expect(result.ema[4]).toBeCloseTo(13, 5)
    })

    it('uses default period of 12', () => {
      const prices = Array.from({ length: 15 }, (_, i) => i + 1)
      const result = calcEMA(prices)
      expect(result.name).toBe('EMA12')
    })
  })

  describe('calcRSI', () => {
    it('returns zero-filled array for empty input', () => {
      const result = calcRSI([], 14)
      expect(result.rsi).toEqual([])
      expect(result.period).toBe(14)
    })

    it('returns zero-filled array when not enough data', () => {
      const prices = [1, 2, 3, 4, 5]
      const result = calcRSI(prices, 14)
      expect(result.rsi).toEqual([0, 0, 0, 0, 0])
    })

    it('returns RSI=100 when avgLoss is zero', () => {
      const prices = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]
      const result = calcRSI(prices, 14)
      expect(result.rsi[14]).toBe(100)
    })

    it('computes RSI for mixed price movements', () => {
      const prices = [
        10, 10.5, 11, 10.8, 10.6, 10.9, 11.2, 11.5, 11.3, 11.1, 11.4, 11.6, 11.8, 12, 12.2, 12.1
      ]
      const result = calcRSI(prices, 14)
      expect(result.rsi[14]).toBeGreaterThan(0)
      expect(result.rsi[14]).toBeLessThanOrEqual(100)
      expect(result.period).toBe(14)
    })

    it('returns zero for invalid period', () => {
      const result = calcRSI([1, 2, 3], 0)
      expect(result.rsi).toEqual([0, 0, 0])
    })
  })
})
