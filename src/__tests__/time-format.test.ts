import { describe, it, expect } from 'vitest'
import { formatWithDayjs, toStartOfDayUTC, toNextDayStartUTC } from '@/utils/time/format'

describe('utils/time/format', () => {
  describe('formatWithDayjs', () => {
    it('should format ISO timestamp string', () => {
      const result = formatWithDayjs('2024-01-15T10:30:00')
      expect(result).toBe('2024-01-15 10:30:00')
    })

    it('should format Date object', () => {
      const date = new Date('2024-01-15T10:30:00')
      const result = formatWithDayjs(date)
      expect(result).toBe('2024-01-15 10:30:00')
    })

    it('should return null for null input', () => {
      expect(formatWithDayjs(null)).toBeNull()
    })

    it('should return null for undefined input', () => {
      expect(formatWithDayjs(undefined)).toBeNull()
    })

    it('should handle time-only string (HH:mm:ss)', () => {
      const result = formatWithDayjs('14:30:00')
      expect(result).toBeTruthy()
      expect(result).toMatch(/^\d{4}-\d{2}-\d{2} 14:30:00$/)
    })

    it('should handle time-only string (HH:mm)', () => {
      const result = formatWithDayjs('09:15')
      expect(result).toBeTruthy()
      expect(result).toMatch(/^\d{4}-\d{2}-\d{2} 09:15:00$/)
    })

    it('should format time-only string with timezone', () => {
      const result = formatWithDayjs('14:30:00', 'Asia/Shanghai')
      expect(result).toBeTruthy()
      expect(result).toMatch(/^\d{4}-\d{2}-\d{2} 14:30:00$/)
    })

    it('should format full timestamp string with timezone', () => {
      const result = formatWithDayjs('2024-01-15T10:30:00', 'UTC')
      expect(result).toBeTruthy()
      expect(result).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/)
    })

    it('should return original string for invalid date with tz', () => {
      const result = formatWithDayjs('not-a-date', 'Asia/Shanghai')
      expect(result).toBe('not-a-date')
    })
  })

  describe('toStartOfDayUTC', () => {
    it('should convert date string to UTC start of day', () => {
      const result = toStartOfDayUTC('2024-01-15')
      expect(result).toBe('2024-01-15T00:00:00.000Z')
    })

    it('should return null for empty string', () => {
      expect(toStartOfDayUTC('')).toBeNull()
    })

    it('should return null for falsy values', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(toStartOfDayUTC(null as any)).toBeNull()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(toStartOfDayUTC(undefined as any)).toBeNull()
    })
  })

  describe('toNextDayStartUTC', () => {
    it('should convert date string to next day UTC start', () => {
      const result = toNextDayStartUTC('2024-01-15')
      expect(result).toBe('2024-01-16T00:00:00.000Z')
    })

    it('should handle month boundary', () => {
      const result = toNextDayStartUTC('2024-01-31')
      expect(result).toBe('2024-02-01T00:00:00.000Z')
    })

    it('should return null for empty string', () => {
      expect(toNextDayStartUTC('')).toBeNull()
    })
  })
})
