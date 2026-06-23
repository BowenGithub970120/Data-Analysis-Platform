/**
 * time-extra.test.ts
 * 覆盖 time/index.ts barrel 导出 + time/format.ts 补充用例
 * 不与已有的 time-format.test.ts 重复
 */
import { describe, it, expect, vi } from 'vitest'

// ── 导入被测模块 ────────────────────────────────────────────
import * as timeIndex from '@/utils/time/index'
import { formatWithDayjs, toStartOfDayUTC, toNextDayStartUTC } from '@/utils/time/format'

// ── barrel 导出完整性 ───────────────────────────────────────

describe('utils/time/index (barrel export)', () => {
  it('应导出 formatWithDayjs', () => {
    expect(timeIndex.formatWithDayjs).toBeDefined()
    expect(typeof timeIndex.formatWithDayjs).toBe('function')
  })

  it('应导出 toStartOfDayUTC', () => {
    expect(timeIndex.toStartOfDayUTC).toBeDefined()
    expect(typeof timeIndex.toStartOfDayUTC).toBe('function')
  })

  it('应导出 toNextDayStartUTC', () => {
    expect(timeIndex.toNextDayStartUTC).toBeDefined()
    expect(typeof timeIndex.toNextDayStartUTC).toBe('function')
  })

  it('barrel 导出应与直接导入一致', () => {
    expect(timeIndex.formatWithDayjs).toBe(formatWithDayjs)
    expect(timeIndex.toStartOfDayUTC).toBe(toStartOfDayUTC)
    expect(timeIndex.toNextDayStartUTC).toBe(toNextDayStartUTC)
  })
})

// ── formatWithDayjs 补充用例 ────────────────────────────────

describe('utils/time/format - formatWithDayjs extra cases', () => {
  it('应格式化完整的 ISO 字符串', () => {
    const result = formatWithDayjs('2024-06-15T08:30:00')
    expect(result).toBe('2024-06-15 08:30:00')
  })

  it('应格式化 Date 对象', () => {
    const date = new Date('2024-06-15T08:30:00')
    const result = formatWithDayjs(date)
    expect(result).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/)
  })

  it('null 输入应返回 null', () => {
    expect(formatWithDayjs(null)).toBeNull()
  })

  it('undefined 输入应返回 null', () => {
    expect(formatWithDayjs(undefined)).toBeNull()
  })

  it('无效日期字符串应返回原始输入', () => {
    const result = formatWithDayjs('not-a-date')
    expect(result).toBe('not-a-date')
  })

  it('无效日期字符串带时区也应返回原始输入', () => {
    const result = formatWithDayjs('not-a-date', 'UTC')
    expect(result).toBe('not-a-date')
  })

  it('HH:mm:ss 格式应拼接今天日期', () => {
    const result = formatWithDayjs('14:30:00')
    const today = new Date()
    const expectedDate = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
    expect(result).toBe(`${expectedDate} 14:30:00`)
  })

  it('HH:mm 格式应拼接今天日期并补全秒数', () => {
    const result = formatWithDayjs('09:15')
    expect(result).toMatch(/^\d{4}-\d{2}-\d{2} 09:15:00$/)
  })

  it('带时区格式化时间字符串', () => {
    const result = formatWithDayjs('14:30:00', 'UTC')
    expect(result).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/)
  })

  it('带时区格式化完整时间戳', () => {
    const result = formatWithDayjs('2024-01-15T10:30:00Z', 'UTC')
    expect(result).toBe('2024-01-15 10:30:00')
  })

  it('Asia/Shanghai 时区应正确偏移', () => {
    // UTC 2024-01-15T02:00:00Z → Shanghai 10:00:00
    const result = formatWithDayjs('2024-01-15T02:00:00Z', 'Asia/Shanghai')
    expect(result).toBe('2024-01-15 10:00:00')
  })

  it('应格式化带毫秒的 ISO 字符串', () => {
    const result = formatWithDayjs('2024-06-15T08:30:45.123')
    expect(result).toBe('2024-06-15 08:30:45')
  })
})

// ── toStartOfDayUTC 补充用例 ────────────────────────────────

describe('utils/time/format - toStartOfDayUTC extra cases', () => {
  it('应返回当天 UTC 00:00:00.000Z', () => {
    expect(toStartOfDayUTC('2024-06-15')).toBe('2024-06-15T00:00:00.000Z')
  })

  it('空字符串应返回 null', () => {
    expect(toStartOfDayUTC('')).toBeNull()
  })

  it('应处理年初日期', () => {
    expect(toStartOfDayUTC('2024-01-01')).toBe('2024-01-01T00:00:00.000Z')
  })

  it('应处理年末日期', () => {
    expect(toStartOfDayUTC('2024-12-31')).toBe('2024-12-31T00:00:00.000Z')
  })

  it('应处理闰年日期', () => {
    expect(toStartOfDayUTC('2024-02-29')).toBe('2024-02-29T00:00:00.000Z')
  })
})

// ── toNextDayStartUTC 补充用例 ──────────────────────────────

describe('utils/time/format - toNextDayStartUTC extra cases', () => {
  it('应返回次天 UTC 00:00:00.000Z', () => {
    expect(toNextDayStartUTC('2024-06-15')).toBe('2024-06-16T00:00:00.000Z')
  })

  it('空字符串应返回 null', () => {
    expect(toNextDayStartUTC('')).toBeNull()
  })

  it('应处理月末跨月', () => {
    expect(toNextDayStartUTC('2024-01-31')).toBe('2024-02-01T00:00:00.000Z')
  })

  it('应处理年末跨年', () => {
    expect(toNextDayStartUTC('2024-12-31')).toBe('2025-01-01T00:00:00.000Z')
  })

  it('应处理闰年2月', () => {
    expect(toNextDayStartUTC('2024-02-28')).toBe('2024-02-29T00:00:00.000Z')
    expect(toNextDayStartUTC('2024-02-29')).toBe('2024-03-01T00:00:00.000Z')
  })

  it('连续两天调用应相差一天', () => {
    const day1 = toStartOfDayUTC('2024-06-15')
    const day2 = toNextDayStartUTC('2024-06-15')
    const diff = new Date(day2!).getTime() - new Date(day1!).getTime()
    expect(diff).toBe(24 * 60 * 60 * 1000) // 1 day in ms
  })
})
