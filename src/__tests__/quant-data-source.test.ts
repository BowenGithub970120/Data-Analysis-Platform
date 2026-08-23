/**
 * quant-data-source.ts 测试 — 纯函数，0 mock 需求
 *
 * v2 重构后：
 * - 'auto' 走全链自动降级（不传 prefer_source）
 * - 'csv' 是前端概念，不传后端
 * - 'xtquant'/'akshare'/'tushare' 直接透传
 */
import { describe, it, expect } from 'vitest'
import { normalizeQuantDataSource, withApiDataSource } from '@/utils/quant-data-source'

describe('utils/quant-data-source', () => {
  describe('normalizeQuantDataSource', () => {
    it('should return valid API sources unchanged', () => {
      expect(normalizeQuantDataSource('xtquant')).toBe('xtquant')
      expect(normalizeQuantDataSource('akshare')).toBe('akshare')
      expect(normalizeQuantDataSource('tushare')).toBe('tushare')
      expect(normalizeQuantDataSource('auto')).toBe('auto')
    })

    it('should return undefined for csv (front-end only)', () => {
      expect(normalizeQuantDataSource('csv')).toBeUndefined()
    })

    it('should normalize "market" to "akshare" (legacy)', () => {
      expect(normalizeQuantDataSource('market')).toBe('akshare')
    })

    it('should normalize undefined to "auto"', () => {
      expect(normalizeQuantDataSource(undefined)).toBe('auto')
    })

    it('should normalize null to "auto"', () => {
      expect(normalizeQuantDataSource(null)).toBe('auto')
    })

    it('should normalize empty string to "auto"', () => {
      expect(normalizeQuantDataSource('')).toBe('auto')
    })

    it('should normalize unknown string to "akshare" (fallback)', () => {
      expect(normalizeQuantDataSource('something')).toBe('akshare')
    })
  })

  describe('withApiDataSource', () => {
    it('should NOT add data_source when auto (default, walk full chain)', () => {
      const result = withApiDataSource({ symbol: '000001.SZ' })
      expect(result).toEqual({ symbol: '000001.SZ' })
    })

    it('should add data_source when specific source given', () => {
      const result = withApiDataSource({ symbol: '000001.SZ' }, { currentSource: 'xtquant' })
      expect(result).toEqual({ symbol: '000001.SZ', data_source: 'xtquant' })
    })

    it('should NOT add data_source for auto mode', () => {
      const result = withApiDataSource({ symbol: '000001.SZ' }, { currentSource: 'auto' })
      expect(result).toEqual({ symbol: '000001.SZ' })
    })

    it('should NOT add data_source for csv mode', () => {
      const result = withApiDataSource({ symbol: '000001.SZ' }, { currentSource: 'csv' })
      expect(result).toEqual({ symbol: '000001.SZ' })
    })

    it('should use custom field name', () => {
      const result = withApiDataSource(
        { symbol: 'A' },
        { field: 'source', currentSource: 'akshare' }
      )
      expect(result).toEqual({ symbol: 'A', source: 'akshare' })
    })

    it('should keep existing field value when force is false', () => {
      const result = withApiDataSource({ symbol: 'A', data_source: 'xtquant' })
      expect(result.data_source).toBe('xtquant')
    })

    it('should override existing field when force is true', () => {
      const result = withApiDataSource(
        { symbol: 'A', data_source: 'xtquant' },
        { force: true, currentSource: 'akshare' }
      )
      expect(result.data_source).toBe('akshare')
    })

    it('should add "auto" when force is true but no currentSource', () => {
      const result = withApiDataSource({ symbol: 'A' }, { force: true })
      expect((result as Record<string, unknown>).data_source).toBe('auto')
    })

    it('should preserve other fields', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const result = withApiDataSource({ symbol: '000001.SZ', period: '1d', count: 100 } as any, {
        currentSource: 'akshare'
      })
      expect(result.symbol).toBe('000001.SZ')
      expect(result.period).toBe('1d')
      expect(result.count).toBe(100)
      expect(result.data_source).toBe('akshare')
    })

    it('should handle empty payload with no source (auto = no field)', () => {
      const result = withApiDataSource({})
      expect(result).toEqual({})
    })
  })
})
