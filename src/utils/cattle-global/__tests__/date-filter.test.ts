/**
 * date-filter 单元测试
 *
 * 覆盖 filterByDateRange 和 filterRecordByDateRange 的边界场景。
 *
 * Bug 背景：localStorage 恢复的 displayDateEnd 可能过期（如 "2026-07-03"），
 * 导致 filterByDateRange 将 2026-07-04 ~ 2026-07-31 的数据全部截断。
 *
 * 关键验证点：
 * 1. dateEnd 使用 endOf('month') 值（如 "2026-07-31"）时，当月最后一天不被截断
 * 2. dateEnd 使用过期值（如 "2026-07-03"）时，之后的数据被正确截断
 * 3. 字符串比较的正确性（YYYY-MM-DD 格式）
 */
import { describe, it, expect } from 'vitest'
import { filterByDateRange, filterRecordByDateRange } from '../date-filter'

// ── filterByDateRange ──────────────────────────────────────────────────────────

describe('filterByDateRange', () => {
  const sampleData = [
    { date: '2026-06-30', value: 100 },
    { date: '2026-07-01', value: 101 },
    { date: '2026-07-03', value: 103 },
    { date: '2026-07-15', value: 115 },
    { date: '2026-07-30', value: 130 },
    { date: '2026-07-31', value: 131 },
    { date: '2026-08-01', value: 201 }
  ]

  // ── dateEnd 边界测试 ──

  it('dateEnd 为月末最后一天时，当月所有数据都保留', () => {
    const result = filterByDateRange(sampleData, '2026-06-01', '2026-07-31')
    const dates = result.map((r) => r.date)
    expect(dates).toEqual([
      '2026-06-30',
      '2026-07-01',
      '2026-07-03',
      '2026-07-15',
      '2026-07-30',
      '2026-07-31'
    ])
    expect(result).toHaveLength(6)
  })

  it('dateEnd 为过期值（如 2026-07-03）时，之后的数据被截断', () => {
    const result = filterByDateRange(sampleData, '2026-06-01', '2026-07-03')
    const dates = result.map((r) => r.date)
    expect(dates).toEqual(['2026-06-30', '2026-07-01', '2026-07-03'])
    // 关键断言：2026-07-15, 2026-07-30, 2026-07-31 被截断
    expect(result.find((r) => r.date === '2026-07-31')).toBeUndefined()
    expect(result.find((r) => r.date === '2026-07-15')).toBeUndefined()
    expect(result.find((r) => r.date === '2026-07-30')).toBeUndefined()
  })

  it('dateEnd 精确等于某条数据日期时，该条数据保留（使用 <= 语义）', () => {
    const result = filterByDateRange(sampleData, '2026-07-01', '2026-07-03')
    const dates = result.map((r) => r.date)
    // 2026-07-01 和 2026-07-03 都应保留
    expect(dates).toEqual(['2026-07-01', '2026-07-03'])
  })

  // ── dateStart 边界测试 ──

  it('dateStart 精确等于某条数据日期时，该条数据保留（使用 >= 语义）', () => {
    const result = filterByDateRange(sampleData, '2026-07-01', '2026-07-31')
    expect(result[0].date).toBe('2026-07-01')
  })

  it('dateStart 在某月中间时，之前的数据被截断', () => {
    const result = filterByDateRange(sampleData, '2026-07-15', '2026-07-31')
    const dates = result.map((r) => r.date)
    expect(dates).toEqual(['2026-07-15', '2026-07-30', '2026-07-31'])
  })

  // ── null/undefined 参数 ──

  it('dateStart 为 null 时不限制起始日期', () => {
    const result = filterByDateRange(sampleData, null, '2026-07-03')
    expect(result).toHaveLength(3) // 06-30, 07-01, 07-03
  })

  it('dateEnd 为 null 时不限制结束日期', () => {
    const result = filterByDateRange(sampleData, '2026-07-30', null)
    expect(result).toHaveLength(3) // 07-30, 07-31, 08-01
  })

  it('dateStart 和 dateEnd 都为 null 时返回原数组', () => {
    const result = filterByDateRange(sampleData, null, null)
    expect(result).toBe(sampleData)
  })

  it('dateStart 和 dateEnd 都为 undefined 时返回原数组', () => {
    const result = filterByDateRange(sampleData, undefined, undefined)
    expect(result).toBe(sampleData)
  })

  // ── 空数组 ──

  it('空数组直接返回空数组', () => {
    const result = filterByDateRange([], '2026-01-01', '2026-12-31')
    expect(result).toEqual([])
  })

  // ── 缺少日期字段 ──

  it('元素缺少日期字段时保留该元素（不截断）', () => {
    const data = [{ date: '2026-07-01', v: 1 }, { v: 2 }]
    const result = filterByDateRange(data, '2026-07-01', '2026-07-31')
    expect(result).toHaveLength(2)
  })

  it('元素日期字段为 null/undefined 时保留该元素', () => {
    const data = [
      { date: null, v: 1 },
      { date: undefined, v: 2 },
      { date: '2026-07-15', v: 3 }
    ]
    const result = filterByDateRange(data, '2026-07-01', '2026-07-31')
    expect(result).toHaveLength(3)
  })

  // ── 自定义 dateField ──

  it('支持自定义 dateField 参数', () => {
    const data = [
      { ts: '2026-07-01', v: 1 },
      { ts: '2026-07-15', v: 2 },
      { ts: '2026-08-01', v: 3 }
    ]
    const result = filterByDateRange(data, '2026-07-01', '2026-07-31', 'ts')
    expect(result).toHaveLength(2)
    expect(result.map((r) => r.ts)).toEqual(['2026-07-01', '2026-07-15'])
  })

  // ── 跨年日期 ──

  it('跨年日期范围正确过滤', () => {
    const data = [
      { date: '2025-12-30' },
      { date: '2025-12-31' },
      { date: '2026-01-01' },
      { date: '2026-01-02' }
    ]
    const result = filterByDateRange(data, '2025-12-31', '2026-01-01')
    const dates = result.map((r) => r.date)
    expect(dates).toEqual(['2025-12-31', '2026-01-01'])
  })

  // ── 不修改原数组 ──

  it('返回新数组，不修改原数组', () => {
    const original = [...sampleData]
    filterByDateRange(sampleData, '2026-07-01', '2026-07-15')
    expect(sampleData).toEqual(original)
  })
})

// ── filterRecordByDateRange ─────────────────────────────────────────────────────

describe('filterRecordByDateRange', () => {
  const sampleRecord = {
    period: ['2026-06-30', '2026-07-01', '2026-07-15', '2026-07-31', '2026-08-01'],
    value: [100, 101, 115, 131, 201],
    label: ['Jun', 'Jul-1', 'Jul-15', 'Jul-31', 'Aug']
  }

  // ── 月末边界 ──

  it('dateEnd 为月末最后一天时，当月所有索引都保留', () => {
    const result = filterRecordByDateRange(sampleRecord, '2026-06-01', '2026-07-31')
    expect(result.period).toEqual(['2026-06-30', '2026-07-01', '2026-07-15', '2026-07-31'])
    expect(result.value).toEqual([100, 101, 115, 131])
    expect(result.label).toEqual(['Jun', 'Jul-1', 'Jul-15', 'Jul-31'])
  })

  it('dateEnd 为过期值时，之后的索引被截断', () => {
    const result = filterRecordByDateRange(sampleRecord, '2026-06-01', '2026-07-03')
    expect(result.period).toEqual(['2026-06-30', '2026-07-01'])
    expect(result.value).toEqual([100, 101])
  })

  // ── dateStart 边界 ──

  it('dateStart 在中间时，之前的索引被截断', () => {
    const result = filterRecordByDateRange(sampleRecord, '2026-07-15', '2026-07-31')
    expect(result.period).toEqual(['2026-07-15', '2026-07-31'])
    expect(result.value).toEqual([115, 131])
  })

  // ── null/undefined ──

  it('dateStart 和 dateEnd 都为 null 时返回原对象', () => {
    const result = filterRecordByDateRange(sampleRecord, null, null)
    expect(result).toBe(sampleRecord)
  })

  it('dateStart 和 dateEnd 都为 undefined 时返回原对象', () => {
    const result = filterRecordByDateRange(sampleRecord, undefined, undefined)
    expect(result).toBe(sampleRecord)
  })

  // ── 空记录 ──

  it('空 period 数组返回原记录', () => {
    const empty = { period: [] as string[], value: [] as number[] }
    const result = filterRecordByDateRange(empty, '2026-01-01', '2026-12-31')
    expect(result).toBe(empty)
  })

  it('缺少 period 字段时返回原记录', () => {
    const noPeriod = { value: [1, 2, 3] }
    const result = filterRecordByDateRange(noPeriod, '2026-01-01', '2026-12-31')
    expect(result).toBe(noPeriod)
  })

  // ── 所有索引有效时返回原对象（优化路径） ──

  it('所有索引都有效时返回原对象引用', () => {
    const result = filterRecordByDateRange(sampleRecord, '2025-01-01', '2027-12-31')
    expect(result).toBe(sampleRecord)
  })

  // ── 自定义 timeKey ──

  it('支持自定义 timeKey 参数', () => {
    const record = {
      Periodo: ['2026-07-01', '2026-07-15', '2026-08-01'],
      val: [1, 2, 3]
    }
    const result = filterRecordByDateRange(record, '2026-07-01', '2026-07-31', 'Periodo')
    expect(result.Periodo).toEqual(['2026-07-01', '2026-07-15'])
  })

  // ── 空字符串日期 ──

  it('日期为空字符串的索引保留', () => {
    const record = {
      period: ['', '2026-07-01', '2026-07-15'],
      value: [0, 1, 2]
    }
    const result = filterRecordByDateRange(record, '2026-07-01', '2026-07-31')
    expect(result.period).toHaveLength(3)
  })

  // ── 非数组字段保持原样 ──

  it('非数组字段保持原样传递', () => {
    const record = {
      period: ['2026-07-01', '2026-08-01'],
      value: [1, 2],
      meta: { source: 'test' }
    }
    const result = filterRecordByDateRange(record, '2026-07-01', '2026-07-31')
    expect(result.meta).toEqual({ source: 'test' })
    expect(result.period).toEqual(['2026-07-01'])
  })
})
