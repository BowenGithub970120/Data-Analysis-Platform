/**
 * id.ts 测试 — 完整覆盖：基础行为 + crypto.randomUUID 路径 + Date.now 降级
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { safeRandomId } from '@/utils/id'

describe('utils/id', () => {
  describe('safeRandomId — basic behavior', () => {
    it('should generate id with default prefix', () => {
      const id = safeRandomId()
      expect(id).toMatch(/^id-/)
    })

    it('should generate id with custom prefix', () => {
      const id = safeRandomId('user')
      expect(id).toMatch(/^user-/)
    })

    it('should generate unique ids', () => {
      const id1 = safeRandomId()
      const id2 = safeRandomId()
      expect(id1).not.toBe(id2)
    })

    it('should include timestamp part', () => {
      const id = safeRandomId('test')
      const parts = id.split('-')
      // format: prefix-timestamp-random
      expect(parts.length).toBeGreaterThanOrEqual(3)
    })

    it('should handle empty string prefix', () => {
      const id = safeRandomId('')
      expect(id).toMatch(/^-/)
    })

    it('should handle special characters in prefix', () => {
      const id = safeRandomId('user_123')
      expect(id).toMatch(/^user_123-/)
    })
  })

  describe('safeRandomId — crypto.randomUUID path', () => {
    beforeEach(() => {
      vi.resetModules()
      vi.unstubAllGlobals()
    })

    it('should use crypto.randomUUID when available', async () => {
      vi.stubGlobal('crypto', {
        randomUUID: () => 'test-uuid-123'
      })
      const mod = await import('@/utils/id')
      const id = mod.safeRandomId()
      expect(id).toBe('id-test-uuid-123')
    })

    it('should use prefix in crypto path', async () => {
      vi.stubGlobal('crypto', {
        randomUUID: () => 'uuid-x'
      })
      const mod = await import('@/utils/id')
      expect(mod.safeRandomId('custom')).toBe('custom-uuid-x')
    })
  })

  describe('safeRandomId — Date.now fallback', () => {
    beforeEach(() => {
      vi.resetModules()
      vi.unstubAllGlobals()
    })

    it('should fallback to Date.now when crypto is unavailable', async () => {
      vi.stubGlobal('crypto', undefined)
      const now = Date.now()
      vi.setSystemTime(now)
      const mod = await import('@/utils/id')
      const id = mod.safeRandomId()
      expect(id).toMatch(/^id-\d+-[\w]{8}$/)
    })

    it('should use prefix in fallback path', async () => {
      vi.stubGlobal('crypto', undefined)
      vi.setSystemTime(Date.now())
      const mod = await import('@/utils/id')
      const id = mod.safeRandomId('fallback')
      expect(id).toMatch(/^fallback-\d+-[\w]{8}$/)
    })
  })
})
