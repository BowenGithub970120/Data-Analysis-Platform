import { describe, it, expect } from 'vitest'
import {
  tbl,
  num,
  sortByDate,
  normDate,
  detectFrequency,
  formatDateLabel,
  yoy,
  rowsToRecords
} from '@/utils/cattle-global/helpers'

// ── tbl ───────────────────────────────────────────────────────────────────────

describe('tbl', () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const tables: Record<string, any[]> = {
    cepea: [
      { indicador: 'Boi Gordo', brl_arroba: 320 },
      { indicador: 'Vaca Gorda', brl_arroba: 280 },
      { indicador: 'Boi Gordo', brl_arroba: 315 }
    ],
    empty_table: []
  }

  it('should return rows for existing table', () => {
    expect(tbl(tables, 'cepea')).toHaveLength(3)
  })

  it('should return empty array for missing table', () => {
    expect(tbl(tables, 'nonexistent')).toEqual([])
  })

  it('should throw for null tables (no defensive null check)', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(() => tbl(null as unknown as Record<string, any[]>, 'cepea')).toThrow()
  })

  it('should throw for undefined tables (no defensive undefined check)', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(() => tbl(undefined as unknown as Record<string, any[]>, 'cepea')).toThrow()
  })

  it('should filter rows by column and value', () => {
    const result = tbl(tables, 'cepea', { column: 'indicador', value: 'Boi Gordo' })
    expect(result).toHaveLength(2)
    expect(result.every((r) => r.indicador === 'Boi Gordo')).toBe(true)
  })

  it('should return empty array when filter matches nothing', () => {
    const result = tbl(tables, 'cepea', { column: 'indicador', value: 'Nonexistent' })
    expect(result).toEqual([])
  })

  it('should handle null rows in filtered result', () => {
    const tablesWithNull = { mixed: [{ indicador: 'A' }, null, { indicador: 'B' }] }
    const result = tbl(tablesWithNull, 'mixed', { column: 'indicador', value: 'B' })
    expect(result).toHaveLength(1)
  })

  it('should return all rows from empty_table', () => {
    expect(tbl(tables, 'empty_table')).toEqual([])
  })
})

// ── num ───────────────────────────────────────────────────────────────────────

describe('num', () => {
  it('should convert valid number string', () => {
    expect(num('123')).toBe(123)
    expect(num('3.14')).toBe(3.14)
  })

  it('should return number as-is', () => {
    expect(num(42)).toBe(42)
    expect(num(0)).toBe(0)
    expect(num(-5)).toBe(-5)
  })

  it('should return 0 for null and undefined', () => {
    expect(num(null)).toBe(0)
    expect(num(undefined)).toBe(0)
  })

  it('should return 0 for NaN string', () => {
    expect(num('abc')).toBe(0)
    expect(num('')).toBe(0)
  })

  it('should return 0 for NaN', () => {
    expect(num(NaN)).toBe(0)
  })

  it('should handle Infinity strings', () => {
    expect(num('Infinity')).toBe(Infinity)
  })

  it('should handle boolean values', () => {
    expect(num(true)).toBe(1)
    expect(num(false)).toBe(0)
  })
})

// ── sortByDate ────────────────────────────────────────────────────────────────

describe('sortByDate', () => {
  it('should sort by date ascending', () => {
    const data = [
      { date: '2024-03-15', value: 3 },
      { date: '2024-01-01', value: 1 },
      { date: '2024-06-30', value: 6 }
    ]
    const sorted = sortByDate(data)
    expect(sorted[0].date).toBe('2024-01-01')
    expect(sorted[1].date).toBe('2024-03-15')
    expect(sorted[2].date).toBe('2024-06-30')
  })

  it('should handle empty array', () => {
    expect(sortByDate([])).toEqual([])
  })

  it('should handle single element', () => {
    expect(sortByDate([{ date: '2024-01-01' }])).toEqual([{ date: '2024-01-01' }])
  })

  it('should handle same date (stable-like)', () => {
    const data = [
      { date: '2024-01-01', id: 2 },
      { date: '2024-01-01', id: 1 }
    ]
    const sorted = sortByDate(data)
    expect(sorted).toHaveLength(2)
  })
})

// ── normDate ──────────────────────────────────────────────────────────────────

describe('normDate', () => {
  it('should pass through YYYY-MM-DD', () => {
    expect(normDate('2024-03-15')).toBe('2024-03-15')
    expect(normDate('2024-01-01')).toBe('2024-01-01')
  })

  it('should convert YYYY-MM to YYYY-MM-01', () => {
    expect(normDate('2024-03')).toBe('2024-03-01')
    expect(normDate('2024-12')).toBe('2024-12-01')
  })

  it('should convert YYYY-QN to quarter end month', () => {
    expect(normDate('2024-Q1')).toBe('2024-03-01')
    expect(normDate('2024-Q2')).toBe('2024-06-01')
    expect(normDate('2024-Q3')).toBe('2024-09-01')
    expect(normDate('2024-Q4')).toBe('2024-12-01')
  })

  it('should convert YYYY to YYYY-01-01', () => {
    expect(normDate('2024')).toBe('2024-01-01')
    expect(normDate('2020')).toBe('2020-01-01')
  })

  it('should return empty string for falsy input', () => {
    expect(normDate('')).toBe('')
    expect(normDate(null as unknown as string)).toBe('')
    expect(normDate(undefined as unknown as string)).toBe('')
  })

  it('should handle YYYY-MM-DD with time component (slice to 10)', () => {
    expect(normDate('2024-03-15T10:30:00')).toBe('2024-03-15')
  })

  it('should return original for unrecognized format', () => {
    expect(normDate('not-a-date')).toBe('not-a-date')
  })
})

// ── detectFrequency ───────────────────────────────────────────────────────────

describe('detectFrequency', () => {
  it('should detect daily frequency (80%+ have day)', () => {
    const dates = Array.from({ length: 20 }, (_, i) => `2024-01-${String(i + 1).padStart(2, '0')}`)
    expect(detectFrequency(dates)).toBe('day')
  })

  it('should detect monthly frequency', () => {
    const dates = [
      '2024-01-01',
      '2024-02-01',
      '2024-03-01',
      '2024-05-01',
      '2024-06-01',
      '2024-07-01',
      '2024-08-01',
      '2024-09-01',
      '2024-10-01',
      '2024-11-01',
      '2024-12-01'
    ]
    expect(detectFrequency(dates)).toBe('month')
  })

  it('should detect quarterly frequency', () => {
    const dates = ['2024-03-01', '2024-06-01', '2024-09-01', '2024-12-01']
    expect(detectFrequency(dates)).toBe('quarter')
  })

  it('should detect yearly frequency (YYYY-01-01 with multiple years)', () => {
    const dates = ['2020-01-01', '2021-01-01', '2022-01-01', '2023-01-01', '2024-01-01']
    expect(detectFrequency(dates)).toBe('year')
  })

  it('should detect year from YYYY format', () => {
    const dates = ['2020', '2021', '2022', '2023', '2024']
    expect(detectFrequency(dates)).toBe('year')
  })

  it('should detect quarter from YYYY-QN format', () => {
    const dates = ['2024-Q1', '2024-Q2', '2024-Q3', '2024-Q4']
    expect(detectFrequency(dates)).toBe('quarter')
  })

  it('should detect month from YYYY-MM format', () => {
    const dates = ['2024-01', '2024-02', '2024-03', '2024-04', '2024-05', '2024-06']
    expect(detectFrequency(dates)).toBe('month')
  })

  it('should return day for empty array', () => {
    expect(detectFrequency([])).toBe('day')
  })

  it('should detect yearly from comtrade-style YYYY-01-01 dates', () => {
    const dates = ['2020-01-01', '2021-01-01', '2022-01-01']
    // All are 01-01 with multiple years → year
    expect(detectFrequency(dates)).toBe('year')
  })

  it('should prioritize day when day count >= 20%', () => {
    // Need significant day count: the day-priority check is
    //   day > 0 && day/total >= 0.2 && quarter/total < 0.5
    // With dates that have distinct DD values (not just 01), day counter goes up.
    // The loop classifies dates ending in '-01' as quarter if month is in {03,06,09,12},
    // but non-01 DD dates increment `day`.
    const dates = [
      '2024-01-02',
      '2024-01-03',
      '2024-01-04',
      '2024-01-05',
      '2024-01-08', // 5 day dates
      '2024-03-01',
      '2024-06-01',
      '2024-09-01' // 3 quarter-ish (month=03/06/09, DD=01)
    ]
    // day=5, quarter=3, total=8, day/total=62.5% >= 20%, quarter/total=37.5% < 50% → day
    expect(detectFrequency(dates)).toBe('day')
  })
})

// ── formatDateLabel ───────────────────────────────────────────────────────────

describe('formatDateLabel', () => {
  it('should return full date for day frequency', () => {
    expect(formatDateLabel('2024-03-15', 'day')).toBe('2024-03-15')
  })

  it('should return YYYY-MM for month frequency', () => {
    expect(formatDateLabel('2024-03-01', 'month')).toBe('2024-03')
    expect(formatDateLabel('2024-12-15', 'month')).toBe('2024-12')
  })

  it('should return YYYY-MM（季度末月） for quarter frequency', () => {
    expect(formatDateLabel('2024-03-01', 'quarter')).toBe('2024-03')
    expect(formatDateLabel('2024-06-01', 'quarter')).toBe('2024-06')
    expect(formatDateLabel('2024-09-01', 'quarter')).toBe('2024-09')
    expect(formatDateLabel('2024-12-01', 'quarter')).toBe('2024-12')
  })

  it('should return YYYY for year frequency', () => {
    expect(formatDateLabel('2024-01-01', 'year')).toBe('2024')
    expect(formatDateLabel('2024-06-15', 'year')).toBe('2024')
  })

  it('should handle quarter from YYYY-QN input (converts to end-month)', () => {
    expect(formatDateLabel('2024-Q2', 'quarter')).toBe('2024-06')
  })

  it('should return empty for falsy input', () => {
    expect(formatDateLabel('', 'day')).toBe('')
  })

  it('should return original for unrecognized format in quarter mode', () => {
    expect(formatDateLabel('unknown', 'quarter')).toBe('unknown')
  })
})

// ── yoy ───────────────────────────────────────────────────────────────────────

describe('yoy', () => {
  it('should calculate positive YoY', () => {
    const result = yoy(120, 100)
    expect(result.yoy).toBe(20)
    expect(result.trend).toBe('up')
  })

  it('should calculate negative YoY', () => {
    const result = yoy(80, 100)
    expect(result.yoy).toBe(-20)
    expect(result.trend).toBe('down')
  })

  it('should return flat for small changes (±0.5 threshold)', () => {
    const result = yoy(100.3, 100)
    expect(result.trend).toBe('flat')
    const result2 = yoy(99.7, 100)
    expect(result2.trend).toBe('flat')
  })

  it('should return null yoy for zero prev value', () => {
    expect(yoy(100, 0)).toEqual({ yoy: null, trend: 'flat' })
  })

  it('should return null yoy for zero curr value', () => {
    expect(yoy(0, 100)).toEqual({ yoy: null, trend: 'flat' })
  })

  it('should round to 1 decimal', () => {
    const result = yoy(333, 300)
    // (333-300)/300 * 100 = 11.0
    expect(result.yoy).toBe(11)
  })

  it('should handle large values', () => {
    const result = yoy(2000000, 1000000)
    expect(result.yoy).toBe(100)
    expect(result.trend).toBe('up')
  })
})

// ── rowsToRecords ─────────────────────────────────────────────────────────────

describe('rowsToRecords', () => {
  const columns = [
    { name: 'year', type: 'INTEGER' },
    { name: 'value', type: 'REAL' },
    { name: 'label', type: 'TEXT' }
  ]

  it('should convert rows to records', () => {
    const rows = [[2024, 123.45, 'Test']]
    const records = rowsToRecords(columns, rows)
    expect(records).toHaveLength(1)
    expect(records[0]).toEqual({ year: 2024, value: 123.45, label: 'Test' })
  })

  it('should handle multiple rows', () => {
    const rows = [
      [2023, 100, 'A'],
      [2024, 200, 'B']
    ]
    const records = rowsToRecords(columns, rows)
    expect(records).toHaveLength(2)
    expect(records[1].year).toBe(2024)
  })

  it('should fill missing values with null', () => {
    const rows = [[2024]]
    const records = rowsToRecords(columns, rows)
    expect(records[0]).toEqual({ year: 2024, value: null, label: null })
  })

  it('should handle empty rows', () => {
    expect(rowsToRecords(columns, [])).toEqual([])
  })

  it('should handle empty columns', () => {
    expect(rowsToRecords([], [[1, 2]])).toEqual([{}])
  })
})
