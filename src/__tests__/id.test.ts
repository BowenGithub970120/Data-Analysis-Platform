import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { safeRandomId } from '@/utils/id'

describe('utils/id', () => {
  describe('safeRandomId', () => {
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
})
