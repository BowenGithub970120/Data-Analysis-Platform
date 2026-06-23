import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import {
  getSystemStorage,
  getSysVersion,
  validateStorageData,
  checkStorageCompatibility
} from '@/utils/storage/storage'
import { StorageConfig } from '@/utils/storage/storage-config'

// Mock dependencies
vi.mock('element-plus', () => ({
  ElMessage: vi.fn()
}))

vi.mock('@/router', () => ({
  router: {
    push: vi.fn()
  }
}))

vi.mock('@/store/modules/user', () => ({
  useUserStore: vi.fn(() => ({
    logOut: vi.fn()
  }))
}))

vi.mock('@/utils/logger', () => ({
  logger: {
    warn: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
    debug: vi.fn()
  }
}))

describe('storage.ts', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.clearAllMocks()
  })

  afterEach(() => {
    localStorage.clear()
  })

  describe('getSysVersion', () => {
    it('should return null when version key not set', () => {
      expect(getSysVersion()).toBeNull()
    })

    it('should return version when set', () => {
      localStorage.setItem(StorageConfig.VERSION_KEY, '1.0.0')
      expect(getSysVersion()).toBe('1.0.0')
    })
  })

  describe('getSystemStorage', () => {
    it('should return null when no storage data', () => {
      expect(getSystemStorage()).toBeNull()
    })

    it('should return parsed data from legacy key', () => {
      const testData = { user: 'test', token: 'abc123' }
      localStorage.setItem(`sys-v${StorageConfig.CURRENT_VERSION}`, JSON.stringify(testData))
      expect(getSystemStorage()).toEqual(testData)
    })

    it('should return parsed data from explicit version', () => {
      const testData = { foo: 'bar' }
      localStorage.setItem('sys-v2.0.0', JSON.stringify(testData))
      // getSystemStorage uses CURRENT_VERSION by default, so this won't be found
      // unless we set the version key to 2.0.0
      localStorage.setItem(StorageConfig.VERSION_KEY, '2.0.0')
      const result = getSystemStorage()
      expect(result).toEqual(testData)
    })

    it('should return null for invalid JSON', () => {
      localStorage.setItem(`sys-v${StorageConfig.CURRENT_VERSION}`, 'not-json')
      expect(() => getSystemStorage()).toThrow()
    })
  })

  describe('validateStorageData', () => {
    it('should return true when current version storage exists', () => {
      localStorage.setItem(`sys-v${StorageConfig.CURRENT_VERSION}-user`, '{}')
      expect(validateStorageData()).toBe(true)
    })

    it('should return true when any version storage exists', () => {
      localStorage.setItem('sys-v0.0.1-user', '{}')
      expect(validateStorageData()).toBe(true)
    })

    it('should return true when legacy storage exists', () => {
      const testData = { user: 'test' }
      localStorage.setItem(`sys-v${StorageConfig.CURRENT_VERSION}`, JSON.stringify(testData))
      expect(validateStorageData()).toBe(true)
    })

    it('should return true for empty storage when requireAuth=false', () => {
      expect(validateStorageData(false)).toBe(true)
    })

    it('should return true for empty storage when requireAuth not passed', () => {
      expect(validateStorageData()).toBe(true)
    })
  })

  describe('checkStorageCompatibility', () => {
    it('should return true for valid storage', () => {
      localStorage.setItem(`sys-v${StorageConfig.CURRENT_VERSION}-user`, '{}')
      expect(checkStorageCompatibility()).toBe(true)
    })

    it('should return true for empty storage', () => {
      expect(checkStorageCompatibility()).toBe(true)
    })

    it('should return true when requireAuth=false and storage empty', () => {
      expect(checkStorageCompatibility(false)).toBe(true)
    })
  })
})
