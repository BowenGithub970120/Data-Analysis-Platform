import { describe, it, expect, vi } from 'vitest'
import { calcFileHash, formatSize } from '@/utils/file'

describe('utils/file', () => {
  describe('formatSize', () => {
    it('formats bytes', () => {
      expect(formatSize(0)).toBe('0 B')
      expect(formatSize(512)).toBe('512 B')
      expect(formatSize(1023)).toBe('1023 B')
    })

    it('formats kilobytes', () => {
      expect(formatSize(1024)).toBe('1.00 KB')
      expect(formatSize(1536)).toBe('1.50 KB')
      expect(formatSize(1024 * 1024 - 1)).toMatch(/\d+\.\d+ KB/)
    })

    it('formats megabytes', () => {
      expect(formatSize(1024 * 1024)).toBe('1.00 MB')
      expect(formatSize(1024 * 1024 * 100)).toBe('100.00 MB')
    })

    it('formats gigabytes', () => {
      expect(formatSize(1024 * 1024 * 1024)).toBe('1.00 GB')
      expect(formatSize(1024 * 1024 * 1024 * 2.5)).toBe('2.50 GB')
    })
  })

  describe('calcFileHash', () => {
    it('computes SHA-256 hash of a file', async () => {
      const content = new TextEncoder().encode('hello')
      const file = new File([content], 'hello.txt', { type: 'text/plain' })
      const hash = await calcFileHash(file)
      expect(hash).toMatch(/^[a-f0-9]{64}$/)
      expect(hash).toBe('2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824')
    })

    it('returns different hashes for different content', async () => {
      const file1 = new File([new TextEncoder().encode('a')], 'a.txt')
      const file2 = new File([new TextEncoder().encode('b')], 'b.txt')
      const hash1 = await calcFileHash(file1)
      const hash2 = await calcFileHash(file2)
      expect(hash1).not.toBe(hash2)
    })
  })
})
