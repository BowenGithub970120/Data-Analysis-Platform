import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { ipHelper } from '@/utils/ip-helper'

// Mock sessionStorage
const mockSessionStorage = {
  data: {} as Record<string, string>,
  getItem: vi.fn((key: string) => mockSessionStorage.data[key] || null),
  setItem: vi.fn((key: string, value: string) => {
    mockSessionStorage.data[key] = value
  }),
  removeItem: vi.fn((key: string) => {
    delete mockSessionStorage.data[key]
  }),
  clear: vi.fn(() => {
    mockSessionStorage.data = {}
  })
}

Object.defineProperty(global, 'sessionStorage', {
  value: mockSessionStorage,
  writable: true
})

// Mock logger to avoid console errors in tests
vi.mock('@/utils/logger', () => ({
  logger: {
    warn: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
    debug: vi.fn()
  }
}))

describe('ip-helper', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockSessionStorage.data = {}
  })

  describe('getClientIP', () => {
    it('should return stored IP if available', async () => {
      mockSessionStorage.data['client_ip'] = '192.168.1.1'

      const ip = await ipHelper.getClientIP()
      expect(ip).toBe('192.168.1.1')
    })

    it('should fetch from API when no stored IP', async () => {
      global.fetch = vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ ip: '8.8.8.8' })
      }) as unknown as typeof fetch

      const ip = await ipHelper.getClientIP()
      expect(ip).toBe('8.8.8.8')
    })

    it('should return empty string on API error', async () => {
      global.fetch = vi.fn().mockResolvedValue({
        ok: false
      }) as unknown as typeof fetch

      const ip = await ipHelper.getClientIP()
      expect(ip).toBe('')
    })

    it('should return empty string on fetch exception', async () => {
      global.fetch = vi.fn().mockRejectedValue(new Error('Network error'))

      const ip = await ipHelper.getClientIP()
      expect(ip).toBe('')
    })

    it('should store fetched IP in sessionStorage', async () => {
      global.fetch = vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ ip: '8.8.8.8' })
      }) as unknown as typeof fetch

      await ipHelper.getClientIP()
      expect(mockSessionStorage.setItem).toHaveBeenCalledWith('client_ip', '8.8.8.8')
    })

    it('should return empty string when sessionStorage.getItem throws', async () => {
      mockSessionStorage.getItem.mockImplementationOnce(() => {
        throw new Error('Storage error')
      })
      const ip = await ipHelper.getClientIP()
      expect(ip).toBe('')
    })

    it('should try next service when first returns empty ip', async () => {
      // first service returns ok but empty ip, should fall through to second
      global.fetch = vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ ip: '' })
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ ip: '9.9.9.9' })
        }) as unknown as typeof fetch

      const ip = await ipHelper.getClientIP()
      expect(ip).toBe('9.9.9.9')
    })
  })

  describe('clearCache', () => {
    it('should remove client_ip from sessionStorage', () => {
      mockSessionStorage.data['client_ip'] = '192.168.1.1'

      ipHelper.clearCache()
      expect(mockSessionStorage.removeItem).toHaveBeenCalledWith('client_ip')
    })
  })

  describe('getUserAgent', () => {
    it('should return user agent string', () => {
      const ua = ipHelper.getUserAgent()
      expect(typeof ua).toBe('string')
      expect(ua.length).toBeGreaterThan(0)
    })

    it('should return "unknown" when navigator.userAgent is falsy', () => {
      const origUA = Object.getOwnPropertyDescriptor(navigator, 'userAgent')
      Object.defineProperty(navigator, 'userAgent', {
        value: '',
        configurable: true
      })
      expect(ipHelper.getUserAgent()).toBe('unknown')
      if (origUA) {
        Object.defineProperty(navigator, 'userAgent', origUA)
      }
    })
  })
})
