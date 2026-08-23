import { describe, it, expect, vi } from 'vitest'
import {
  defaultResponseAdapter,
  extractTableData,
  updatePaginationFromResponse,
  createSmartDebounce,
  createErrorHandler,
  pageInfoHandler
} from '@/utils/table/table-utils'

describe('utils/table/table-utils', () => {
  describe('defaultResponseAdapter', () => {
    it('should return empty result for null/undefined', () => {
      expect(defaultResponseAdapter(null)).toEqual({ records: [], total: 0 })
      expect(defaultResponseAdapter(undefined)).toEqual({ records: [], total: 0 })
    })

    it('should handle array response', () => {
      const items = [{ id: 1 }, { id: 2 }]
      const result = defaultResponseAdapter(items)
      expect(result.records).toEqual(items)
      expect(result.total).toBe(2)
    })

    it('should handle standard object with records field', () => {
      const items = [{ id: 1 }, { id: 2 }]
      const result = defaultResponseAdapter({ records: items, total: 10 })
      expect(result.records).toEqual(items)
      expect(result.total).toBe(10)
    })

    it('should handle object with list field', () => {
      const items = [{ id: 1 }]
      const result = defaultResponseAdapter({ list: items, total: 5 })
      expect(result.records).toEqual(items)
      expect(result.total).toBe(5)
    })

    it('should handle object with data field', () => {
      const items = [{ id: 1 }, { id: 2 }, { id: 3 }]
      const result = defaultResponseAdapter({ data: items })
      expect(result.records).toEqual(items)
      expect(result.total).toBe(3)
    })

    it('should handle object with items field', () => {
      const items = [{ id: 1 }]
      const result = defaultResponseAdapter({ items })
      expect(result.records).toEqual(items)
      expect(result.total).toBe(1)
    })

    it('should handle nested data structure', () => {
      const items = [{ id: 1 }]
      const result = defaultResponseAdapter({ data: { list: items, total: 10 } })
      expect(result.records).toEqual(items)
      expect(result.total).toBe(10)
    })

    it('should extract count field as total', () => {
      const items = [{ id: 1 }]
      const result = defaultResponseAdapter({ records: items, count: 50 })
      expect(result.total).toBe(50)
    })

    it('should return empty records for unknown object format', () => {
      const result = defaultResponseAdapter({ foo: 'bar' })
      expect(result.records).toEqual([])
      expect(result.total).toBe(0)
    })

    it('should return empty records for non-object non-array', () => {
      console.warn = vi.fn()
      const result = defaultResponseAdapter(42)
      expect(result.records).toEqual([])
      expect(result.total).toBe(0)
    })

    it('should extract pagination info when available', () => {
      const items = [{ id: 1 }]
      const result = defaultResponseAdapter({ records: items, total: 10, current: 1, size: 10 })
      expect(result.current).toBe(1)
      expect(result.size).toBe(10)
    })

    it('should return empty records for string input', () => {
      console.warn = vi.fn()
      const result = defaultResponseAdapter('str')
      expect(result.records).toEqual([])
      expect(result.total).toBe(0)
    })

    it('should preserve current/size from list format', () => {
      const result = defaultResponseAdapter({ list: [{ id: 2 }], total: 50, current: 2, size: 10 })
      expect(result.records).toEqual([{ id: 2 }])
      expect(result.total).toBe(50)
      expect(result.current).toBe(2)
      expect(result.size).toBe(10)
    })

    it('should handle empty records with total 0', () => {
      const result = defaultResponseAdapter({ records: [], total: 0 })
      expect(result.records).toEqual([])
      expect(result.total).toBe(0)
    })
  })

  describe('extractTableData', () => {
    it('should extract records from response', () => {
      const data = [{ id: 1 }, { id: 2 }]
      const result = extractTableData({ records: data, total: 2 })
      expect(result).toEqual(data)
    })

    it('should extract data field if records not present', () => {
      const data = [{ id: 1 }]
      const result = extractTableData({ data, total: 1 })
      expect(result).toEqual(data)
    })

    it('should return empty array for empty response', () => {
      const result = extractTableData({})
      expect(result).toEqual([])
    })

    it('should handle non-array value', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const result = extractTableData({ records: 'not-array' as any, total: 0 })
      expect(result).toEqual([])
    })

    it('should return empty array for empty records array', () => {
      const result = extractTableData({ records: [], total: 0 })
      expect(result).toEqual([])
    })
  })

  describe('updatePaginationFromResponse', () => {
    it('should update total from response', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const pagination = { current: 1, size: 10 } as any
      updatePaginationFromResponse(pagination, { records: [], total: 100 })
      expect(pagination.total).toBe(100)
    })

    it('should update current page from response', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const pagination = { current: 1, size: 10 } as any
      updatePaginationFromResponse(pagination, { records: [], total: 100, current: 3 })
      expect(pagination.current).toBe(3)
    })

    it('should clip current page to max page', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const pagination = { current: 10, size: 10 } as any
      updatePaginationFromResponse(pagination, { records: [], total: 50 })
      expect(pagination.current).toBe(5)
    })

    it('should not change total if response has no total', () => {
      const pagination = { current: 1, size: 10, total: 50 }
      updatePaginationFromResponse(pagination, { records: [] })
      expect(pagination.total).toBe(50)
    })

    it('should handle default size 0 gracefully', () => {
      const pagination = { current: 5, size: 0, total: 0 }
      updatePaginationFromResponse(pagination, { records: [], total: 20 })
      // size||1 = 1, maxPage = Math.ceil(20/1) = 20, current 5 < 20 => stays 5
      expect(pagination.current).toBe(5)
    })

    it('should clip current to 1 when total is 0', () => {
      const pagination = { current: 3, size: 10, total: 0 }
      updatePaginationFromResponse(pagination, { records: [], total: 0 })
      // total=0 → maxPage=1, current 3 > 1 → clipped to 1
      expect(pagination.current).toBe(1)
    })
  })

  describe('createSmartDebounce', () => {
    it('should create a debounced function', async () => {
      const fn = vi.fn().mockResolvedValue('result')
      const debounced = createSmartDebounce(fn, 10)

      const promise = debounced('arg1')
      const result = await promise
      expect(result).toBe('result')
      expect(fn).toHaveBeenCalledWith('arg1')
    })

    it('should debounce multiple calls', async () => {
      const fn = vi.fn().mockResolvedValue('ok')
      const debounced = createSmartDebounce(fn, 50)

      debounced('first')
      debounced('second')
      const result = await debounced('last')

      expect(result).toBe('ok')
      expect(fn).toHaveBeenCalledTimes(1)
    })

    it('should support cancel', () => {
      const fn = vi.fn()
      const debounced = createSmartDebounce(fn, 100)
      debounced('test')
      debounced.cancel()
      expect(fn).not.toHaveBeenCalled()
    })

    it('should flush pending call (success)', async () => {
      const fn = vi.fn().mockResolvedValue('flushed')
      const debounced = createSmartDebounce(fn, 5000) // long delay

      const _promise = debounced('arg1') // starts timer
      const result = await debounced.flush() // force immediate execution

      expect(result).toBe('flushed')
      expect(fn).toHaveBeenCalledWith('arg1')
    })

    it('should flush pending call (error propagates)', async () => {
      const err = new Error('debounced fn failed')
      const fn = vi.fn().mockRejectedValue(err)
      const debounced = createSmartDebounce(fn, 5000)

      // 保存 deferred promise，防止 unhandled rejection
      const deferred = debounced('bad')
      await expect(debounced.flush()).rejects.toThrow('debounced fn failed')
      await expect(deferred).rejects.toThrow('debounced fn failed')
      expect(fn).toHaveBeenCalledWith('bad')
    })

    it('should return resolved Promise when flushing with no pending call', async () => {
      const fn = vi.fn()
      const debounced = createSmartDebounce(fn, 100)
      const result = await debounced.flush()
      expect(result).toBeUndefined()
    })
  })

  describe('createErrorHandler', () => {
    it('should create an error handler that returns TableError', () => {
      const handler = createErrorHandler()
      const result = handler(new Error('test error'), 'context')

      expect(result).toHaveProperty('code')
      expect(result).toHaveProperty('message')
      expect(result).toHaveProperty('details')
      expect(result.message).toBe('test error')
    })

    it('should use Error.name as code', () => {
      const handler = createErrorHandler()
      const result = handler(new TypeError('type error'), 'test')
      expect(result.code).toBe('TypeError')
    })

    it('should handle string errors', () => {
      const handler = createErrorHandler()
      const result = handler('plain text error', 'test')
      expect(result.message).toBe('plain text error')
    })

    it('should handle unknown errors gracefully', () => {
      const handler = createErrorHandler()
      const result = handler({}, 'test')
      expect(result.code).toBe('UNKNOWN_ERROR')
      expect(result.details).toEqual({})
    })

    it('should call onError callback if provided', () => {
      const onError = vi.fn()
      const handler = createErrorHandler(onError)
      handler(new Error('callback test'), 'ctx')
      expect(onError).toHaveBeenCalledTimes(1)
      expect(onError).toHaveBeenCalledWith(expect.objectContaining({ message: 'callback test' }))
    })
  })

  describe('pageInfoHandler', () => {
    it('should calculate from/to for first page', () => {
      const result = pageInfoHandler({ current: 1, size: 10 })
      expect(result).toEqual({ from: 0, to: 10 })
    })

    it('should calculate from/to for middle page', () => {
      const result = pageInfoHandler({ current: 3, size: 20 })
      expect(result).toEqual({ from: 40, to: 60 })
    })

    it('should handle page size of 1', () => {
      const result = pageInfoHandler({ current: 5, size: 1 })
      expect(result).toEqual({ from: 4, to: 5 })
    })

    it('should handle first page with offset', () => {
      const result = pageInfoHandler({ current: 1, size: 50 })
      expect(result).toEqual({ from: 0, to: 50 })
    })
  })
})
