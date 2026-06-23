import { describe, it, expect } from 'vitest'
import {
  calculateResponsiveSpan,
  createResponsiveSpanCalculator,
  type ResponsiveBreakpoint
} from '@/utils/form/responsive'

describe('utils/form/responsive', () => {
  describe('calculateResponsiveSpan', () => {
    it('should use fallback for xs when span < 12', () => {
      expect(calculateResponsiveSpan(6, 6, 'xs')).toBe(24)
    })

    it('should use original span for xs when span >= 12', () => {
      expect(calculateResponsiveSpan(12, 12, 'xs')).toBe(12)
      expect(calculateResponsiveSpan(24, 12, 'xs')).toBe(24)
    })

    it('should use fallback for sm when span < 12', () => {
      expect(calculateResponsiveSpan(8, 8, 'sm')).toBe(12)
    })

    it('should use original span for sm when span >= 12', () => {
      expect(calculateResponsiveSpan(12, 8, 'sm')).toBe(12)
      expect(calculateResponsiveSpan(16, 8, 'sm')).toBe(16)
    })

    it('should use fallback for md when span < 8', () => {
      expect(calculateResponsiveSpan(6, 6, 'md')).toBe(8)
    })

    it('should use original span for md when span >= 8', () => {
      expect(calculateResponsiveSpan(8, 6, 'md')).toBe(8)
      expect(calculateResponsiveSpan(12, 6, 'md')).toBe(12)
    })

    it('should use original span for lg (no config)', () => {
      expect(calculateResponsiveSpan(6, 6, 'lg')).toBe(6)
      expect(calculateResponsiveSpan(24, 6, 'lg')).toBe(24)
    })

    it('should use original span for xl (no config)', () => {
      expect(calculateResponsiveSpan(6, 6, 'xl')).toBe(6)
      expect(calculateResponsiveSpan(8, 6, 'xl')).toBe(8)
    })

    it('should use itemSpan over defaultSpan', () => {
      expect(calculateResponsiveSpan(8, 12, 'xs')).toBe(24)
    })

    it('should use defaultSpan when itemSpan is undefined', () => {
      expect(calculateResponsiveSpan(undefined, 24, 'xs')).toBe(24)
    })
  })

  describe('createResponsiveSpanCalculator', () => {
    it('should create a calculator that uses defaultSpan', () => {
      const getSpan = createResponsiveSpanCalculator(6)
      expect(getSpan(undefined, 'xs')).toBe(24)
      expect(getSpan(undefined, 'lg')).toBe(6)
    })

    it('should allow override of default span', () => {
      const getSpan = createResponsiveSpanCalculator(6)
      expect(getSpan(12, 'xs')).toBe(12)
    })

    it('should handle 0 as default span', () => {
      const getSpan = createResponsiveSpanCalculator(0)
      expect(getSpan(undefined, 'xs')).toBe(24) // 0 < 12 → fallback
    })

    it('should handle large default span', () => {
      const getSpan = createResponsiveSpanCalculator(24)
      expect(getSpan(undefined, 'xs')).toBe(24)
      expect(getSpan(undefined, 'sm')).toBe(24)
    })
  })

  describe('all breakpoints', () => {
    it('should have correct fallback behavior for each breakpoint', () => {
      const breakpoints: ResponsiveBreakpoint[] = ['xs', 'sm', 'md', 'lg', 'xl']
      const smallSpan = 4

      for (const bp of breakpoints) {
        const result = calculateResponsiveSpan(smallSpan, smallSpan, bp)
        expect(typeof result).toBe('number')
        expect(result).toBeGreaterThan(0)
      }
    })
  })
})
