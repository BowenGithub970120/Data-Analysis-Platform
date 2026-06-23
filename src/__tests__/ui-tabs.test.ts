import { describe, it, expect } from 'vitest'
import { TAB_CONFIG, getTabConfig } from '@/utils/ui/tabs'

describe('utils/ui/tabs', () => {
  describe('TAB_CONFIG', () => {
    it('should have tab-default config', () => {
      expect(TAB_CONFIG['tab-default']).toBeDefined()
      expect(TAB_CONFIG['tab-default'].openTop).toBe(106)
      expect(TAB_CONFIG['tab-default'].closeTop).toBe(60)
      expect(TAB_CONFIG['tab-default'].openHeight).toBe(121)
      expect(TAB_CONFIG['tab-default'].closeHeight).toBe(75)
    })

    it('should have tab-card config', () => {
      expect(TAB_CONFIG['tab-card']).toBeDefined()
      expect(TAB_CONFIG['tab-card'].openTop).toBe(122)
      expect(TAB_CONFIG['tab-card'].closeTop).toBe(78)
      expect(TAB_CONFIG['tab-card'].openHeight).toBe(139)
      expect(TAB_CONFIG['tab-card'].closeHeight).toBe(95)
    })

    it('should have tab-google config', () => {
      expect(TAB_CONFIG['tab-google']).toBeDefined()
      expect(TAB_CONFIG['tab-google'].openTop).toBe(122)
      expect(TAB_CONFIG['tab-google'].closeTop).toBe(78)
      expect(TAB_CONFIG['tab-google'].openHeight).toBe(139)
      expect(TAB_CONFIG['tab-google'].closeHeight).toBe(95)
    })

    it('should have correct types for config values', () => {
      const config = TAB_CONFIG['tab-default']
      expect(typeof config.openTop).toBe('number')
      expect(typeof config.closeTop).toBe('number')
      expect(typeof config.openHeight).toBe('number')
      expect(typeof config.closeHeight).toBe('number')
    })
  })

  describe('getTabConfig', () => {
    it('should return tab-default config for "tab-default"', () => {
      const config = getTabConfig('tab-default')
      expect(config).toEqual(TAB_CONFIG['tab-default'])
    })

    it('should return tab-card config for "tab-card"', () => {
      const config = getTabConfig('tab-card')
      expect(config).toEqual(TAB_CONFIG['tab-card'])
    })

    it('should return tab-google config for "tab-google"', () => {
      const config = getTabConfig('tab-google')
      expect(config).toEqual(TAB_CONFIG['tab-google'])
    })

    it('should return tab-card config for unknown style (default)', () => {
      const config = getTabConfig('unknown-style')
      expect(config).toEqual(TAB_CONFIG['tab-card'])
    })

    it('should return tab-card config for empty string', () => {
      const config = getTabConfig('')
      expect(config).toEqual(TAB_CONFIG['tab-card'])
    })

    it('should return tab-card config for null-like input', () => {
      const config = getTabConfig('invalid')
      expect(config).toEqual(TAB_CONFIG['tab-card'])
    })
  })
})
