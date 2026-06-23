import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { useStorage } from '@/composables/useStorage'

describe('composables/useStorage', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
    vi.clearAllMocks()
  })

  afterEach(() => {
    localStorage.clear()
    sessionStorage.clear()
  })

  describe('basic read/write', () => {
    it('returns default value when key does not exist', () => {
      const { value } = useStorage('nonexistent', 'default')
      expect(value.value).toBe('default')
    })

    it('returns stored value when key exists', () => {
      localStorage.setItem('test-key', JSON.stringify('stored'))
      const { value } = useStorage('test-key', 'default')
      expect(value.value).toBe('stored')
    })

    it('set updates value and localStorage', () => {
      const { value, set } = useStorage('test-key', 'default')
      set('new-value')
      expect(value.value).toBe('new-value')
      expect(localStorage.getItem('test-key')).toBe(JSON.stringify('new-value'))
    })

    it('set works with numbers', () => {
      const { value, set } = useStorage<number>('count', 0)
      set(42)
      expect(value.value).toBe(42)
      expect(localStorage.getItem('count')).toBe('42')
    })

    it('set works with booleans', () => {
      const { value, set } = useStorage<boolean>('flag', false)
      set(true)
      expect(value.value).toBe(true)
      expect(localStorage.getItem('flag')).toBe('true')
    })

    it('set works with objects', () => {
      interface Settings {
        theme: string
        lang: string
      }
      const { value, set } = useStorage<Settings>('settings', { theme: 'light', lang: 'en' })
      set({ theme: 'dark', lang: 'zh' })
      expect(value.value).toEqual({ theme: 'dark', lang: 'zh' })
      expect(localStorage.getItem('settings')).toBe(JSON.stringify({ theme: 'dark', lang: 'zh' }))
    })

    it('set works with arrays', () => {
      const { value, set } = useStorage<number[]>('list', [])
      set([1, 2, 3])
      expect(value.value).toEqual([1, 2, 3])
      expect(localStorage.getItem('list')).toBe('[1,2,3]')
    })
  })

  describe('remove', () => {
    it('removes key from storage and resets to default', () => {
      const { value, set, remove } = useStorage('test-key', 'default')
      set('custom')
      expect(localStorage.getItem('test-key')).not.toBeNull()

      remove()
      expect(value.value).toBe('default')
      expect(localStorage.getItem('test-key')).toBeNull()
    })

    it('remove works even if key was never set', () => {
      const { value, remove } = useStorage('never-set', 'default')
      remove()
      expect(value.value).toBe('default')
    })
  })

  describe('session storage option', () => {
    it('uses sessionStorage when session: true', () => {
      const { set } = useStorage('session-key', 'default', { session: true })
      set('session-value')
      expect(sessionStorage.getItem('session-key')).toBe(JSON.stringify('session-value'))
      expect(localStorage.getItem('session-key')).toBeNull()
    })

    it('reads from sessionStorage when session: true', () => {
      sessionStorage.setItem('session-key', JSON.stringify('stored-session'))
      const { value } = useStorage('session-key', 'default', { session: true })
      expect(value.value).toBe('stored-session')
    })

    it('defaults to localStorage', () => {
      const { set } = useStorage('local-key', 'default')
      set('local-value')
      expect(localStorage.getItem('local-key')).toBe(JSON.stringify('local-value'))
      expect(sessionStorage.getItem('local-key')).toBeNull()
    })
  })

  describe('error handling', () => {
    it('returns default value when stored JSON is invalid', () => {
      localStorage.setItem('broken', '{invalid json}')
      const { value } = useStorage('broken', 'fallback')
      expect(value.value).toBe('fallback')
    })

    it('does not throw when set fails (storage full)', () => {
      const originalSetItem = Storage.prototype.setItem
      Storage.prototype.setItem = vi.fn(() => {
        throw new DOMException('QuotaExceededError')
      })

      const { value, set } = useStorage('test-key', 'default')
      expect(() => set('new-value')).not.toThrow()
      // Value is still updated even if storage fails
      expect(value.value).toBe('new-value')

      Storage.prototype.setItem = originalSetItem
    })

    it('does not throw when read fails', () => {
      const originalGetItem = Storage.prototype.getItem
      Storage.prototype.getItem = vi.fn(() => {
        throw new Error('Security error')
      })

      const { value } = useStorage('test-key', 'fallback')
      expect(value.value).toBe('fallback')

      Storage.prototype.getItem = originalGetItem
    })
  })

  describe('null/undefined handling', () => {
    it('set(null) removes the key from storage', () => {
      const { set } = useStorage<string | null>('test-key', 'default')
      set(null)
      expect(localStorage.getItem('test-key')).toBeNull()
    })

    it('set(undefined) removes the key from storage', () => {
      const { set } = useStorage<string | undefined>('test-key', 'default')
      set(undefined)
      expect(localStorage.getItem('test-key')).toBeNull()
    })
  })

  describe('reactivity', () => {
    it('value is reactive (multiple set calls)', () => {
      const { value, set } = useStorage('counter', 0)
      expect(value.value).toBe(0)

      set(1)
      expect(value.value).toBe(1)

      set(2)
      expect(value.value).toBe(2)

      set(3)
      expect(value.value).toBe(3)
    })
  })

  describe('different key isolation', () => {
    it('different keys do not interfere', () => {
      const { set: setA } = useStorage('key-a', 'default-a')
      const { set: setB } = useStorage('key-b', 'default-b')

      setA('value-a')
      setB('value-b')

      expect(localStorage.getItem('key-a')).toBe(JSON.stringify('value-a'))
      expect(localStorage.getItem('key-b')).toBe(JSON.stringify('value-b'))
    })
  })

  describe('type safety', () => {
    it('preserves object types through set/get cycle', () => {
      interface Config {
        url: string
        timeout: number
        retries: boolean
      }
      const defaultConfig: Config = { url: 'http://localhost', timeout: 5000, retries: false }
      const { value, set, remove } = useStorage<Config>('config', defaultConfig)

      const newConfig: Config = { url: 'http://example.com', timeout: 10000, retries: true }
      set(newConfig)

      expect(value.value.url).toBe('http://example.com')
      expect(value.value.timeout).toBe(10000)
      expect(value.value.retries).toBe(true)

      remove()
      expect(value.value.url).toBe('http://localhost')
    })
  })
})
