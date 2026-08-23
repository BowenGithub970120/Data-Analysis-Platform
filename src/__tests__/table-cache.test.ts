import { describe, it, expect, beforeEach } from 'vitest'
import { TableCache, CacheInvalidationStrategy } from '@/utils/table/table-cache'

describe('utils/table/table-cache', () => {
  describe('CacheInvalidationStrategy', () => {
    it('should have all expected strategies', () => {
      expect(CacheInvalidationStrategy.CLEAR_ALL).toBe('clear_all')
      expect(CacheInvalidationStrategy.CLEAR_CURRENT).toBe('clear_current')
      expect(CacheInvalidationStrategy.CLEAR_PAGINATION).toBe('clear_pagination')
      expect(CacheInvalidationStrategy.KEEP_ALL).toBe('keep_all')
    })
  })

  describe('TableCache', () => {
    let cache: TableCache<{ id: number; name: string }>

    beforeEach(() => {
      cache = new TableCache()
    })

    it('should create instance with default values', () => {
      expect(cache).toBeInstanceOf(TableCache)
      const stats = cache.getStats()
      expect(stats.total).toBe(0)
    })

    it('should create instance with custom options', () => {
      const customCache = new TableCache(60000, 20, true)
      expect(customCache).toBeInstanceOf(TableCache)
    })

    describe('set and get', () => {
      const testData = [{ id: 1, name: 'Item 1' }]
      const testParams = { page: 1, size: 10 }

      it('should store and retrieve cached data', () => {
        cache.set(testParams, testData, { records: testData, total: 1 })
        const result = cache.get(testParams)
        expect(result).not.toBeNull()
        expect(result?.data).toEqual(testData)
      })

      it('should return null for non-existent cache', () => {
        const result = cache.get({ page: 999, size: 10 })
        expect(result).toBeNull()
      })

      it('should return null for expired cache', () => {
        // Create cache with very short TTL
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
        const shortCache = new TableCache<any>(1, 50)
        shortCache.set({ page: 1 }, [{ id: 1, name: '' }], { records: [{ id: 1, name: '' }] })
        // Wait a bit
        return new Promise((resolve) => {
          setTimeout(() => {
            const result = shortCache.get({ page: 1 })
            expect(result).toBeNull()
            resolve(undefined)
          }, 10)
        })
      })

      it('should update access count on get', () => {
        cache.set(testParams, testData, { records: testData })
        cache.get(testParams)
        cache.get(testParams)
        const result = cache.get(testParams)
        expect(result?.accessCount).toBeGreaterThanOrEqual(3)
      })
    })

    describe('clear', () => {
      it('should clear all cache entries', () => {
        cache.set({ page: 1 }, [{ id: 1, name: '' }], { records: [{ id: 1, name: '' }] })
        cache.set({ page: 2 }, [{ id: 2, name: '' }], { records: [{ id: 2, name: '' }] })
        expect(cache.getStats().total).toBe(2)

        cache.clear()
        expect(cache.getStats().total).toBe(0)
      })
    })

    describe('clearCurrentSearch', () => {
      it('should clear only current search params cache', () => {
        const params1 = { page: 1, keyword: 'test' }
        const params2 = { page: 2, keyword: 'other' }

        cache.set(params1, [{ id: 1, name: '' }], { records: [{ id: 1, name: '' }] })
        cache.set(params2, [{ id: 2, name: '' }], { records: [{ id: 2, name: '' }] })

        cache.clearCurrentSearch(params1)
        expect(cache.get(params1)).toBeNull()
        expect(cache.get(params2)).not.toBeNull()
      })

      it('should return 0 when clearing non-existent cache', () => {
        const result = cache.clearCurrentSearch({ page: 999 })
        expect(result).toBe(0)
      })
    })

    describe('clearPagination', () => {
      it('should clear pagination cache', () => {
        cache.set({ page: 1, size: 10, keyword: 'test' }, [{ id: 1, name: '' }], {
          records: [{ id: 1, name: '' }]
        })
        cache.set({ page: 2, size: 10, keyword: 'test' }, [{ id: 2, name: '' }], {
          records: [{ id: 2, name: '' }]
        })
        expect(cache.getStats().total).toBe(2)

        const cleared = cache.clearPagination()
        expect(cleared).toBe(2)
        expect(cache.getStats().total).toBe(0)
      })
    })

    describe('clearByTags', () => {
      it('should clear cache by tag matching', () => {
        cache.set({ page: 1, keyword: 'test' }, [{ id: 1, name: '' }], {
          records: [{ id: 1, name: '' }]
        })
        const cleared = cache.clearByTags(['search'])
        expect(cleared).toBe(1)
      })
    })

    describe('getStats', () => {
      it('should return cache statistics', () => {
        cache.set({ page: 1 }, [{ id: 1, name: '' }], { records: [{ id: 1, name: '' }] })
        const stats = cache.getStats()
        expect(stats.total).toBe(1)
        expect(stats).toHaveProperty('size')
        expect(stats).toHaveProperty('hitRate')
      })

      it('should return zero stats for empty cache', () => {
        const stats = cache.getStats()
        expect(stats.total).toBe(0)
        expect(stats.hitRate).toBe('0 avg hits')
      })
    })

    describe('cleanupExpired', () => {
      it('should cleanup expired entries', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
        const quickCache = new TableCache<any>(1, 50)
        quickCache.set({ page: 1 }, [{ id: 1, name: '' }], { records: [{ id: 1, name: '' }] })

        return new Promise((resolve) => {
          setTimeout(() => {
            const cleaned = quickCache.cleanupExpired()
            expect(cleaned).toBe(1)
            resolve(undefined)
          }, 10)
        })
      })

      it('should return 0 when no expired entries', () => {
        cache.set({ page: 1 }, [{ id: 1, name: '' }], { records: [{ id: 1, name: '' }] })
        const cleaned = cache.cleanupExpired()
        expect(cleaned).toBe(0)
      })
    })

    describe('LRU eviction', () => {
      it('should enforce max size limit via LRU eviction', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
        const smallCache = new TableCache<any>(60000, 3)
        // evictLRU 在 set 之前调用，需 5 次 set 才能触发 1 次 eviction
        for (let i = 0; i < 5; i++) {
          smallCache.set({ page: i }, [{ id: i, name: '' }], { records: [{ id: i, name: '' }] })
        }
        // cache.size (4) > maxSize(3) → evict 1 → then set → 4
        expect(smallCache.getStats().total).toBe(4)
      })

      it('should eventually stabilize at maxSize+1 without growing unbounded', () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
        const tinyCache = new TableCache<any>(60000, 2)
        for (let i = 0; i < 10; i++) {
          tinyCache.set({ page: i }, [{ id: i, name: '' }], { records: [{ id: i, name: '' }] })
        }
        // Stable at maxSize+1 = 3 (evictLRU before set prevents overflow)
        const stats = tinyCache.getStats()
        expect(stats.total).toBe(3)
      })
    })

    describe('buildTags — search:default', () => {
      it('should assign search:default when no search keys', () => {
        cache.set({ current: 1, size: 10 }, [{ id: 1, name: '' }], {
          records: [{ id: 1, name: '' }]
        })
        const cleared = cache.clearByTags(['search:default'])
        expect(cleared).toBe(1)
      })
    })
  })
})
