import { describe, it, expect } from 'vitest'
import {
  getSpiderName,
  SPIDER_REGISTRY,
  SPIDER_NAME_MAP,
  SPIDER_COLORS
} from '@/utils/crawler-registry'

describe('crawler-registry', () => {
  describe('getSpiderName', () => {
    it('should return name for known key', () => {
      expect(getSpiderName('usda_fas')).toBe('USDA外国农业服务局')
      expect(getSpiderName('globo_rural')).toBe('Globo Rural（巴西）')
    })

    it('should return key itself for unknown key', () => {
      expect(getSpiderName('unknown_key')).toBe('unknown_key')
    })

    it('should handle empty string', () => {
      expect(getSpiderName('')).toBe('')
    })
  })

  describe('SPIDER_REGISTRY', () => {
    it('should have required fields for each entry', () => {
      SPIDER_REGISTRY.forEach((spider) => {
        expect(spider.key).toBeDefined()
        expect(spider.name).toBeDefined()
        expect(typeof spider.key).toBe('string')
        expect(typeof spider.name).toBe('string')
      })
    })

    it('should have unique keys', () => {
      const keys = SPIDER_REGISTRY.map((s) => s.key)
      const uniqueKeys = new Set(keys)
      expect(uniqueKeys.size).toBe(keys.length)
    })
  })

  describe('SPIDER_NAME_MAP', () => {
    it('should contain known keys', () => {
      expect(SPIDER_NAME_MAP['usda_fas']).toBe('USDA外国农业服务局')
      expect(SPIDER_NAME_MAP['bls']).toBe('BLS（美国劳工统计局）')
    })

    it('should have more entries than registry (includes sub-sources)', () => {
      expect(Object.keys(SPIDER_NAME_MAP).length).toBeGreaterThan(SPIDER_REGISTRY.length)
    })
  })

  describe('SPIDER_COLORS', () => {
    it('should have valid color classes', () => {
      expect(SPIDER_COLORS).toContain('bg-primary')
      expect(SPIDER_COLORS).toContain('bg-success')
      expect(SPIDER_COLORS.length).toBeGreaterThan(0)
    })
  })
})
