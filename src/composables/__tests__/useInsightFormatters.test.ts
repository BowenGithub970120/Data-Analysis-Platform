/**
 * useInsightFormatters - 纯格式化函数单元测试
 *
 * 测试策略：不需要任何 mock，所有函数纯输入→输出
 */
import { describe, it, expect } from 'vitest'
import { useInsightFormatters } from '@/views/market-analysis/insight/composables/useInsightFormatters'

describe('useInsightFormatters', () => {
  const {
    formatDecimal,
    formatTon,
    formatDecimalWithUnit,
    formatPercent,
    formatInteger,
    formatMonthAxis,
    parseMonthText,
    buildMonthRange,
    buildMonthRangeFromList
  } = useInsightFormatters()

  // ── formatDecimal ──────────────────────────────────────
  describe('formatDecimal', () => {
    it('returns "—" for null/undefined/NaN', () => {
      expect(formatDecimal(null)).toBe('—')
      expect(formatDecimal(undefined)).toBe('—')
      expect(formatDecimal(NaN)).toBe('—')
    })

    it('formats numbers with 2 decimal places (zh-CN)', () => {
      const result = formatDecimal(1234.5)
      expect(result).toContain('1,234.50')
    })

    it('handles zero', () => {
      const result = formatDecimal(0)
      expect(result).toContain('0.00')
    })

    it('handles negative numbers', () => {
      const result = formatDecimal(-567.8)
      // zh-CN uses minus sign
      expect(result).toMatch(/[-−]/)
    })
  })

  // ── formatTon ──────────────────────────────────────────
  describe('formatTon', () => {
    it('returns "—" for null/undefined/NaN', () => {
      expect(formatTon(null)).toBe('—')
      expect(formatTon(undefined)).toBe('—')
      expect(formatTon(NaN)).toBe('—')
    })

    it('appends "吨" suffix', () => {
      expect(formatTon(100)).toContain('吨')
      expect(formatTon(100)).toContain('100.00')
    })
  })

  // ── formatDecimalWithUnit ──────────────────────────────
  describe('formatDecimalWithUnit', () => {
    it('uses default unit "吨"', () => {
      expect(formatDecimalWithUnit(50)).toContain('吨')
    })

    it('accepts custom unit', () => {
      expect(formatDecimalWithUnit(50, '千克')).toContain('千克')
    })

    it('returns "—" for null', () => {
      expect(formatDecimalWithUnit(null)).toBe('—')
    })
  })

  // ── formatPercent ──────────────────────────────────────
  describe('formatPercent', () => {
    it('returns "—" for null/undefined/NaN', () => {
      expect(formatPercent(null)).toBe('—')
      expect(formatPercent(NaN)).toBe('—')
    })

    it('appends "%" and uses 2 decimal places', () => {
      const result = formatPercent(12.345)
      expect(result).toContain('12.35%')
    })

    it('handles 0%', () => {
      expect(formatPercent(0)).toBe('0.00%')
    })
  })

  // ── formatInteger ──────────────────────────────────────
  describe('formatInteger', () => {
    it('rounds to integer with locale grouping', () => {
      const result = formatInteger(1234.7)
      expect(result).toContain('1,235')
    })

    it('returns "—" for null/NaN', () => {
      expect(formatInteger(null)).toBe('—')
      expect(formatInteger(NaN)).toBe('—')
    })
  })

  // ── formatMonthAxis ────────────────────────────────────
  describe('formatMonthAxis', () => {
    it('passes through string values', () => {
      expect(formatMonthAxis('2024-06')).toBe('2024-06')
    })

    it('returns empty string for null/undefined', () => {
      expect(formatMonthAxis(null)).toBe('')
      expect(formatMonthAxis(undefined)).toBe('')
    })
  })

  // ── parseMonthText ─────────────────────────────────────
  describe('parseMonthText', () => {
    it('parses valid "YYYY-MM" string', () => {
      expect(parseMonthText('2024-06')).toEqual({ year: 2024, month: 6 })
    })

    it('returns null for null/empty', () => {
      expect(parseMonthText(null)).toBeNull()
      expect(parseMonthText('')).toBeNull()
    })

    it('returns null for invalid formats', () => {
      expect(parseMonthText('2024/06')).toBeNull()
      expect(parseMonthText('abc')).toBeNull()
      // NOTE: parseMonthText only validates /^\d{4}-\d{2}$/ format,
      // does NOT validate month range (13 is accepted)
      expect(parseMonthText('2024-aa')).toBeNull()
    })

    it('handles single-digit months', () => {
      expect(parseMonthText('2024-03')).toEqual({ year: 2024, month: 3 })
    })
  })

  // ── buildMonthRange ────────────────────────────────────
  describe('buildMonthRange', () => {
    it('returns empty array for null inputs', () => {
      expect(buildMonthRange(null, '2024-06')).toEqual([])
      expect(buildMonthRange('2024-01', null)).toEqual([])
    })

    it('builds range within same year', () => {
      const result = buildMonthRange('2024-01', '2024-03')
      expect(result).toEqual(['2024-01', '2024-02', '2024-03'])
    })

    it('builds range across years', () => {
      const result = buildMonthRange('2023-11', '2024-02')
      expect(result).toEqual(['2023-11', '2023-12', '2024-01', '2024-02'])
    })

    it('handles single month range', () => {
      expect(buildMonthRange('2024-06', '2024-06')).toEqual(['2024-06'])
    })
  })

  // ── buildMonthRangeFromList ────────────────────────────
  describe('buildMonthRangeFromList', () => {
    it('returns empty array for empty list', () => {
      expect(buildMonthRangeFromList([])).toEqual([])
    })

    it('deduplicates and sorts months', () => {
      const result = buildMonthRangeFromList(['2024-03', '2024-01', '2024-03', '2024-02'])
      expect(result[0]).toBe('2024-01')
      expect(result[result.length - 1]).toBe('2024-03')
    })

    it('filters out invalid formats', () => {
      const result = buildMonthRangeFromList(['2024-01', 'bad', '2024-03', '2024/04'])
      expect(result[0]).toBe('2024-01')
      expect(result[result.length - 1]).toBe('2024-03')
    })

    it('handles empty after filtering', () => {
      expect(buildMonthRangeFromList(['bad', 'invalid'])).toEqual([])
    })
  })
})
