import { describe, it, expect, vi, afterEach } from 'vitest'
import {
  formatNum,
  formatNumber,
  formatPercent,
  formatCurrency,
  formatDate,
  formatRelativeTime,
  isDataStale
} from '@/utils/cattle-global/formatters'

// ── formatNum ─────────────────────────────────────────────────────────────────

describe('formatNum', () => {
  it('should format large numbers with locale', () => {
    expect(formatNum(1234567)).toBe('1,234,567')
    expect(formatNum(1000000)).toBe('1,000,000')
  })

  it('should format small numbers without commas', () => {
    expect(formatNum(123)).toBe('123')
    expect(formatNum(0)).toBe('0')
    expect(formatNum(1)).toBe('1')
  })

  it('should format negative numbers', () => {
    const result = formatNum(-1234567)
    expect(result).toContain('-')
    expect(result).toContain('1,234,567')
  })

  it('should return "--" for NaN', () => {
    expect(formatNum(NaN)).toBe('--')
  })

  it('should return "--" for null/undefined (coerced to NaN)', () => {
    // formatNum(n: number) — passing null/undefined in TS would be a type error,
    // but at runtime JS coerces null→0 and undefined→NaN
    expect(formatNum(undefined as unknown as number)).toBe('--')
  })

  it('should handle decimal numbers', () => {
    expect(formatNum(1234.56)).toBe('1,234.56')
    expect(formatNum(0.123)).toBe('0.12')
  })

  it('should handle very large numbers', () => {
    expect(formatNum(9999999999)).toBe('9,999,999,999')
  })
})

// ── formatNumber ──────────────────────────────────────────────────────────────

describe('formatNumber', () => {
  it('should format large numbers with thousands separator', () => {
    expect(formatNumber(1234567)).toBe('1,234,567')
    expect(formatNumber(999999)).toBe('999,999')
  })

  it('should format zero', () => {
    expect(formatNumber(0)).toBe('0')
  })

  it('should return "--" for null', () => {
    expect(formatNumber(null)).toBe('--')
  })

  it('should return "--" for undefined', () => {
    expect(formatNumber(undefined)).toBe('--')
  })

  it('should return "--" for NaN', () => {
    expect(formatNumber(NaN)).toBe('--')
  })

  it('should handle decimals', () => {
    expect(formatNumber(1234.567)).toBe('1,234.57')
  })

  it('should handle negative numbers', () => {
    const result = formatNumber(-5000)
    expect(result).toContain('-5,000')
  })
})

// ── formatPercent ─────────────────────────────────────────────────────────────

describe('formatPercent', () => {
  it('should format positive percentage with + sign', () => {
    // formatPercent applies toFixed(1) directly, no ×100
    // 0.152 → toFixed(1) → "0.2%"
    expect(formatPercent(0.152)).toBe('+0.2%')
    expect(formatPercent(0.05)).toBe('+0.1%')
  })

  it('should format negative percentage with - sign', () => {
    // -0.05 → toFixed(1) → "-0.1%"
    expect(formatPercent(-0.05)).toBe('-0.1%')
    // -0.152 → toFixed(1) → "-0.2%"
    expect(formatPercent(-0.152)).toBe('-0.2%')
  })

  it('should format zero percent', () => {
    expect(formatPercent(0)).toBe('+0.0%')
  })

  it('should return "--" for null', () => {
    expect(formatPercent(null)).toBe('--')
  })

  it('should return "--" for undefined', () => {
    expect(formatPercent(undefined)).toBe('--')
  })

  it('should return "--" for NaN', () => {
    expect(formatPercent(NaN)).toBe('--')
  })

  it('should handle very small percentages', () => {
    // 0.001 → toFixed(1) → "0.0%"
    expect(formatPercent(0.001)).toBe('+0.0%')
  })

  it('should handle larger values', () => {
    // 2.5 → toFixed(1) → "2.5%"
    expect(formatPercent(2.5)).toBe('+2.5%')
  })

  it('should round to 1 decimal place', () => {
    // 0.155 → toFixed(1) rounds to "0.2%"
    expect(formatPercent(0.155)).toBe('+0.2%')
    // 0.154 → toFixed(1) rounds to "0.2%"
    expect(formatPercent(0.154)).toBe('+0.2%')
    // 0.149 → toFixed(1) rounds to "0.1%"
    expect(formatPercent(0.149)).toBe('+0.1%')
  })
})

// ── formatCurrency ────────────────────────────────────────────────────────────

describe('formatCurrency', () => {
  it('should format with ¥ symbol by default', () => {
    const result = formatCurrency(1234567)
    expect(result).toContain('¥')
    expect(result).toContain('123.5万')
  })

  it('should format without ¥ symbol when showSymbol=false', () => {
    const result = formatCurrency(1234567, false)
    expect(result).not.toContain('¥')
    expect(result).toContain('123.5万')
  })

  it('should format amounts >= 10000 in 万 units', () => {
    expect(formatCurrency(10000)).toBe('¥1万')
    expect(formatCurrency(50000)).toBe('¥5万')
    expect(formatCurrency(12345)).toBe('¥1.2万')
  })

  it('should format amounts < 10000 with locale', () => {
    expect(formatCurrency(5000)).toBe('5,000')
    expect(formatCurrency(1234.56)).toBe('1,234.56')
  })

  it('should handle negative amounts', () => {
    expect(formatCurrency(-50000)).toBe('-¥5万')
    expect(formatCurrency(-5000)).toBe('-5,000')
  })

  it('should return "--" for NaN', () => {
    expect(formatCurrency(NaN)).toBe('--')
  })

  it('should return "--" for null/undefined', () => {
    expect(formatCurrency(null as unknown as number)).toBe('--')
    expect(formatCurrency(undefined as unknown as number)).toBe('--')
  })

  it('should handle zero', () => {
    expect(formatCurrency(0)).toBe('0')
  })

  it('should strip trailing zeros in 万 format', () => {
    expect(formatCurrency(20000)).toBe('¥2万')
    expect(formatCurrency(21000)).toBe('¥2.1万')
  })
})

// ── formatDate ────────────────────────────────────────────────────────────────

describe('formatDate', () => {
  it('should format ISO date string', () => {
    expect(formatDate('2024-01-15')).toBe('2024-01-15')
    expect(formatDate('2024-12-31')).toBe('2024-12-31')
  })

  it('should format Date object', () => {
    expect(formatDate(new Date('2024-06-15'))).toBe('2024-06-15')
  })

  it('should pad single-digit months and days', () => {
    expect(formatDate('2024-03-05')).toBe('2024-03-05')
    expect(formatDate('2024-01-01')).toBe('2024-01-01')
  })

  it('should return original string for invalid date', () => {
    expect(formatDate('not-a-date')).toBe('not-a-date')
  })

  it('should return original string for empty string', () => {
    const result = formatDate('')
    expect(result).toBe('')
  })

  it('should handle date-only ISO string without time', () => {
    expect(formatDate('2024-01-15')).toBe('2024-01-15')
  })

  it('should handle timestamp with time component', () => {
    expect(formatDate('2024-01-15T10:30:00Z')).toBe('2024-01-15')
  })
})

// ── formatRelativeTime ────────────────────────────────────────────────────────

describe('formatRelativeTime', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should return "从未更新" for null', () => {
    expect(formatRelativeTime(null)).toBe('从未更新')
  })

  it('should return "从未更新" for undefined', () => {
    expect(formatRelativeTime(undefined)).toBe('从未更新')
  })

  it('should return "从未更新" for empty string', () => {
    expect(formatRelativeTime('')).toBe('从未更新')
  })

  it('should return "刚刚" for very recent time', () => {
    const now = new Date()
    now.setSeconds(now.getSeconds() - 10)
    expect(formatRelativeTime(now.toISOString())).toBe('刚刚')
  })

  it('should return minutes ago', () => {
    const past = new Date(Date.now() - 5 * 60_000)
    expect(formatRelativeTime(past.toISOString())).toBe('5分钟前')
  })

  it('should return hours ago', () => {
    const past = new Date(Date.now() - 3 * 3600_000)
    expect(formatRelativeTime(past.toISOString())).toBe('3小时前')
  })

  it('should return days ago', () => {
    const past = new Date(Date.now() - 5 * 86400_000)
    expect(formatRelativeTime(past.toISOString())).toBe('5天前')
  })

  it('should return months ago', () => {
    const past = new Date(Date.now() - 60 * 86400_000)
    expect(formatRelativeTime(past.toISOString())).toBe('2个月前')
  })

  it('should return "刚刚" for future date', () => {
    const future = new Date(Date.now() + 3600_000)
    expect(formatRelativeTime(future.toISOString())).toBe('刚刚')
  })

  it('should handle boundary: 59 seconds → 刚刚', () => {
    const past = new Date(Date.now() - 59_000)
    expect(formatRelativeTime(past.toISOString())).toBe('刚刚')
  })

  it('should handle boundary: 60 seconds → 1分钟前', () => {
    const past = new Date(Date.now() - 60_000)
    expect(formatRelativeTime(past.toISOString())).toBe('1分钟前')
  })

  it('should handle boundary: 23 hours → 23小时前', () => {
    const past = new Date(Date.now() - 23 * 3600_000)
    expect(formatRelativeTime(past.toISOString())).toBe('23小时前')
  })

  it('should handle boundary: 24 hours → 1天前', () => {
    const past = new Date(Date.now() - 24 * 3600_000)
    expect(formatRelativeTime(past.toISOString())).toBe('1天前')
  })
})

// ── isDataStale ───────────────────────────────────────────────────────────────

describe('isDataStale', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should return true for null', () => {
    expect(isDataStale(null)).toBe(true)
  })

  it('should return true for undefined', () => {
    expect(isDataStale(undefined)).toBe(true)
  })

  it('should return true for empty string', () => {
    expect(isDataStale('')).toBe(true)
  })

  it('should return true for stale data (default 1 hour)', () => {
    const past = new Date(Date.now() - 2 * 3600_000)
    expect(isDataStale(past.toISOString())).toBe(true)
  })

  it('should return false for recent data (default 1 hour)', () => {
    const recent = new Date(Date.now() - 30 * 60_000)
    expect(isDataStale(recent.toISOString())).toBe(false)
  })

  it('should respect custom hours threshold', () => {
    const past = new Date(Date.now() - 3 * 3600_000)
    // 3 hours old — stale with 2 hour threshold
    expect(isDataStale(past.toISOString(), 2)).toBe(true)
    // 3 hours old — not stale with 5 hour threshold
    expect(isDataStale(past.toISOString(), 5)).toBe(false)
  })

  it('should return false for just-now data', () => {
    const now = new Date()
    expect(isDataStale(now.toISOString())).toBe(false)
  })

  it('should return true at exact threshold boundary', () => {
    const exactBoundary = new Date(Date.now() - 3600_000 - 1)
    expect(isDataStale(exactBoundary.toISOString(), 1)).toBe(true)
    const justInside = new Date(Date.now() - 3600_000 + 1000)
    expect(isDataStale(justInside.toISOString(), 1)).toBe(false)
  })
})
