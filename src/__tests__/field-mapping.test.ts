import { describe, it, expect } from 'vitest'
import {
  MOOKET_PRODUCT_CATEGORY_MAP,
  formatMooketProductCategory,
  getFieldValue,
  getProductCategoryTagType,
  getColumnConfigs,
  getFilterConfigs,
  getExportConfigs,
  type FieldMapping
} from '@/utils/market/field-mapping'

describe('utils/market/fieldMapping', () => {
  describe('MOOKET_PRODUCT_CATEGORY_MAP', () => {
    it('should map 牛 to 牛产品', () => {
      expect(MOOKET_PRODUCT_CATEGORY_MAP['牛']).toBe('牛产品')
    })

    it('should map 羊 to 羊产品', () => {
      expect(MOOKET_PRODUCT_CATEGORY_MAP['羊']).toBe('羊产品')
    })

    it('should map 猪 to 猪产品', () => {
      expect(MOOKET_PRODUCT_CATEGORY_MAP['猪']).toBe('猪产品')
    })

    it('should map 禽 to 禽产品', () => {
      expect(MOOKET_PRODUCT_CATEGORY_MAP['禽']).toBe('禽产品')
      expect(MOOKET_PRODUCT_CATEGORY_MAP['禽产品']).toBe('禽产品')
    })

    it('should be a plain object', () => {
      expect(typeof MOOKET_PRODUCT_CATEGORY_MAP).toBe('object')
    })
  })

  describe('formatMooketProductCategory', () => {
    it('should format 牛 to 牛产品', () => {
      expect(formatMooketProductCategory('牛')).toBe('牛产品')
    })

    it('should format 羊 to 羊产品', () => {
      expect(formatMooketProductCategory('羊')).toBe('羊产品')
    })

    it('should format 猪 to 猪产品', () => {
      expect(formatMooketProductCategory('猪')).toBe('猪产品')
    })

    it('should format 禽 to 禽产品', () => {
      expect(formatMooketProductCategory('禽')).toBe('禽产品')
      expect(formatMooketProductCategory('禽产品')).toBe('禽产品')
    })

    it('should return dash for undefined', () => {
      expect(formatMooketProductCategory(undefined)).toBe('-')
    })

    it('should return dash for null', () => {
      expect(formatMooketProductCategory(null)).toBe('-')
    })

    it('should return dash for empty string', () => {
      expect(formatMooketProductCategory('')).toBe('-')
    })

    it('should return original value for unknown category', () => {
      expect(formatMooketProductCategory('unknown')).toBe('unknown')
    })
  })

  describe('getFieldValue', () => {
    it('should return raw value as string', () => {
      const mapping: FieldMapping = { dataField: 'name', uiLabel: 'Name' }
      expect(getFieldValue({ name: 'John' }, mapping)).toBe('John')
    })

    it('should use valueMapper when provided', () => {
      const mapping: FieldMapping = {
        dataField: 'status',
        uiLabel: 'Status',
        valueMapper: (v) => (v === 1 ? 'Active' : 'Inactive')
      }
      expect(getFieldValue({ status: 1 }, mapping)).toBe('Active')
    })

    it('should return dash for null values', () => {
      const mapping: FieldMapping = { dataField: 'name', uiLabel: 'Name' }
      expect(getFieldValue({ name: null }, mapping)).toBe('-')
    })

    it('should return dash for undefined values', () => {
      const mapping: FieldMapping = { dataField: 'name', uiLabel: 'Name' }
      expect(getFieldValue({ name: undefined }, mapping)).toBe('-')
    })

    it('should convert numbers to strings', () => {
      const mapping: FieldMapping = { dataField: 'count', uiLabel: 'Count' }
      expect(getFieldValue({ count: 42 }, mapping)).toBe('42')
    })
  })

  describe('getProductCategoryTagType', () => {
    it('should return warning for 牛产品', () => {
      expect(getProductCategoryTagType('牛产品')).toBe('warning')
    })

    it('should return danger for 羊产品', () => {
      expect(getProductCategoryTagType('羊产品')).toBe('danger')
    })

    it('should return success for 猪产品', () => {
      expect(getProductCategoryTagType('猪产品')).toBe('success')
    })

    it('should return success for 禽产品', () => {
      expect(getProductCategoryTagType('禽产品')).toBe('success')
    })

    it('should return info for unknown type', () => {
      expect(getProductCategoryTagType('unknown')).toBe('info')
      expect(getProductCategoryTagType('')).toBe('info')
    })
  })

  describe('getColumnConfigs', () => {
    it('should return column configs for known source', () => {
      const configs = getColumnConfigs('mooket')
      expect(Array.isArray(configs)).toBe(true)
      expect(configs.length).toBeGreaterThan(0)
    })

    it('should return empty array for unknown source', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const configs = getColumnConfigs('__nonexistent__' as any)
      expect(configs).toEqual([])
    })
  })

  describe('getFilterConfigs', () => {
    it('should return filter configs for known source', () => {
      const configs = getFilterConfigs('mooket')
      expect(Array.isArray(configs)).toBe(true)
      expect(configs.length).toBeGreaterThan(0)
    })

    it('should return empty array for unknown source', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const configs = getFilterConfigs('__nonexistent__' as any)
      expect(configs).toEqual([])
    })
  })

  describe('getExportConfigs', () => {
    it('should return export configs for known source', () => {
      const configs = getExportConfigs('mooket')
      expect(Array.isArray(configs)).toBe(true)
      expect(configs.length).toBeGreaterThan(0)
    })

    it('should return empty array for unknown source', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const configs = getExportConfigs('__nonexistent__' as any)
      expect(configs).toEqual([])
    })
  })
})
