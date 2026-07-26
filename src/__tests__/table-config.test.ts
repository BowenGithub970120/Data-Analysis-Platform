import { describe, it, expect } from 'vitest'
import { tableConfig } from '@/utils/table/table-config'

describe('utils/table/table-config', () => {
  describe('recordFields', () => {
    it('should include common list data field names', () => {
      expect(tableConfig.recordFields).toContain('list')
      expect(tableConfig.recordFields).toContain('data')
      expect(tableConfig.recordFields).toContain('records')
      expect(tableConfig.recordFields).toContain('items')
    })

    it('should be an array of strings', () => {
      expect(Array.isArray(tableConfig.recordFields)).toBe(true)
      tableConfig.recordFields.forEach((field) => {
        expect(typeof field).toBe('string')
      })
    })

    it('should have at least 3 common field names', () => {
      expect(tableConfig.recordFields.length).toBeGreaterThanOrEqual(3)
    })
  })

  describe('totalFields', () => {
    it('should include total and count field names', () => {
      expect(tableConfig.totalFields).toContain('total')
      expect(tableConfig.totalFields).toContain('count')
    })

    it('should be an array of strings', () => {
      expect(Array.isArray(tableConfig.totalFields)).toBe(true)
    })
  })

  describe('currentFields', () => {
    it('should include common current page field names', () => {
      expect(tableConfig.currentFields).toContain('current')
      expect(tableConfig.currentFields).toContain('page')
      expect(tableConfig.currentFields).toContain('pageNum')
    })

    it('should be an array of strings', () => {
      expect(Array.isArray(tableConfig.currentFields)).toBe(true)
    })
  })

  describe('sizeFields', () => {
    it('should include common page size field names', () => {
      expect(tableConfig.sizeFields).toContain('size')
      expect(tableConfig.sizeFields).toContain('pageSize')
      expect(tableConfig.sizeFields).toContain('limit')
    })

    it('should be an array of strings', () => {
      expect(Array.isArray(tableConfig.sizeFields)).toBe(true)
    })
  })

  describe('paginationKey', () => {
    it('should have current and size keys', () => {
      expect(tableConfig.paginationKey).toHaveProperty('current')
      expect(tableConfig.paginationKey).toHaveProperty('size')
    })

    it('should use "current" as current page key', () => {
      expect(tableConfig.paginationKey.current).toBe('current')
    })

    it('should use "size" as page size key', () => {
      expect(tableConfig.paginationKey.size).toBe('size')
    })
  })

  describe('config structure', () => {
    it('should have all required top-level keys', () => {
      expect(tableConfig).toHaveProperty('recordFields')
      expect(tableConfig).toHaveProperty('totalFields')
      expect(tableConfig).toHaveProperty('currentFields')
      expect(tableConfig).toHaveProperty('sizeFields')
      expect(tableConfig).toHaveProperty('paginationKey')
    })

    it('should be a plain object', () => {
      expect(typeof tableConfig).toBe('object')
      expect(tableConfig).not.toBeNull()
      expect(Array.isArray(tableConfig)).toBe(false)
    })
  })
})
