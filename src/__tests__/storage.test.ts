/**
 * utils/storage/storage.ts 测试
 * mock ElMessage, router, logger, useUserStore, localStorage (Proxy)
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── vi.hoisted ──
const { mockElMessage, mockLogOut, mockRouterPush, dataStore } = vi.hoisted(() => {
  const s: Record<string, string> = {}
  return {
    mockElMessage: vi.fn(),
    mockLogOut: vi.fn(),
    mockRouterPush: vi.fn(),
    dataStore: s
  }
})

// Proxy-based localStorage: Object.keys() 只返回数据键
const ls = new Proxy(dataStore, {
  ownKeys() {
    return Object.keys(dataStore)
  },
  getOwnPropertyDescriptor() {
    return { enumerable: true, configurable: true }
  },
  get(_t, p) {
    if (p === 'getItem') return (k: string) => dataStore[k] ?? null
    if (p === 'setItem')
      return (k: string, v: string) => {
        dataStore[k] = v
      }
    if (p === 'removeItem')
      return (k: string) => {
        delete dataStore[k]
      }
    if (p === 'clear')
      return () => {
        for (const k of Object.keys(dataStore)) delete dataStore[k]
      }
    if (p === 'length') return Object.keys(dataStore).length
    if (p === 'key') return (i: number) => Object.keys(dataStore)[i] ?? null
    return undefined
  },
  set(_t, k: string, v: string) {
    dataStore[k] = v
    return true
  },
  deleteProperty(_t, k: string) {
    delete dataStore[k]
    return true
  },
  has(_t, k) {
    return k in dataStore
  }
})

vi.stubGlobal('localStorage', ls)

vi.mock('@/utils/element', () => ({ ElMessage: mockElMessage }))
vi.mock('@/router', () => ({ router: { push: mockRouterPush } }))
vi.mock('@/utils/logger', () => ({
  logger: { warn: vi.fn(), error: vi.fn(), info: vi.fn(), debug: vi.fn(), log: vi.fn() }
}))
vi.mock('@/store/modules/user', () => ({
  useUserStore: vi.fn(() => ({ logOut: mockLogOut }))
}))

// ── 动态导入（mock 生效后） ──
const { getSystemStorage, getSysVersion, validateStorageData, checkStorageCompatibility } =
  await import('@/utils/storage/storage')

// ── helpers ──
function cleanStore() {
  for (const k of Object.keys(dataStore)) delete dataStore[k]
  vi.clearAllMocks()
}

describe('utils/storage/storage', () => {
  beforeEach(() => {
    cleanStore()
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.stubGlobal('localStorage', ls)
  })

  // ═══════════════════════════════════════
  // getSysVersion
  // ═══════════════════════════════════════
  describe('getSysVersion', () => {
    it('VERSION_KEY 不存在 → 返回 null', () => {
      expect(getSysVersion()).toBeNull()
    })

    it('VERSION_KEY 存在 → 返回版本号', () => {
      dataStore['sys-version'] = '1.2.3'
      expect(getSysVersion()).toBe('1.2.3')
    })
  })

  // ═══════════════════════════════════════
  // getSystemStorage
  // ═══════════════════════════════════════
  describe('getSystemStorage', () => {
    it('无 legacy key → 返回 null', () => {
      expect(getSystemStorage()).toBeNull()
    })

    it('有 legacy key → 返回解析后的对象', () => {
      dataStore['sys-v1.0.0'] = JSON.stringify({ theme: 'dark', lang: 'zh' })
      const result = getSystemStorage()
      expect(result).toEqual({ theme: 'dark', lang: 'zh' })
    })

    it('legacy key 非 JSON → throws 但被外层 catch 转为 null（独立实例）', () => {
      // 独立创建的实例不会 catch 内部异常，而是直接 throw
      dataStore['sys-v1.0.0'] = 'not-json'
      expect(() => getSystemStorage()).toThrow()
    })
  })

  // ═══════════════════════════════════════
  // validateStorageData
  // ═══════════════════════════════════════
  describe('validateStorageData', () => {
    it('有当前版本存储 → 返回 true', () => {
      dataStore['sys-v1.0.0-user'] = '{}'
      expect(validateStorageData()).toBe(true)
    })

    it('有其他版本存储 → 返回 true', () => {
      dataStore['sys-v2.0.0-user'] = '{}'
      expect(validateStorageData()).toBe(true)
    })

    it('无版本存储但有旧 legacy 数据 → 返回 true', () => {
      dataStore['sys-v1.0.0'] = JSON.stringify({ user: '{}' })
      expect(validateStorageData()).toBe(true)
    })

    it('无任何存储且 requireAuth=false → 返回 true（首次访问）', () => {
      expect(validateStorageData(false)).toBe(true)
    })

    it('无任何存储且 requireAuth=true → 执行登出，返回 false', () => {
      const result = validateStorageData(true)
      expect(result).toBe(false)
      // performSystemLogout 用 setTimeout，需推进 timer
      vi.advanceTimersByTime(1000)
      // performSystemLogout 实际走 authEventBus.emit('auth:logout') + router.push
      // 不调用 useUserStore().logOut()，校验路由跳转即可
      expect(mockRouterPush).toHaveBeenCalledWith({ name: 'Login' })
    })

    it('localStorage 访问异常 requireAuth=false → 返回 true', () => {
      // 破坏 localStorage 使其在验证时抛出异常
      // Proxy 的 ownKeys 会 throw
      const broken = new Proxy({} as any, {
        ownKeys() {
          throw new Error('quota exceeded')
        },
        get() {
          throw new Error('quota exceeded')
        }
      })
      vi.stubGlobal('localStorage', broken)
      expect(validateStorageData(false)).toBe(true)
    })

    it('localStorage 访问异常 requireAuth=true → 调用 handleStorageError', () => {
      const broken = new Proxy({} as any, {
        ownKeys() {
          throw new Error('quota exceeded')
        },
        get() {
          throw new Error('quota exceeded')
        }
      })
      vi.stubGlobal('localStorage', broken)
      const result = validateStorageData(true)
      vi.advanceTimersByTime(1000)
      expect(result).toBe(false)
      expect(mockElMessage).toHaveBeenCalled()
    })
  })

  // ═══════════════════════════════════════
  // checkStorageCompatibility
  // ═══════════════════════════════════════
  describe('checkStorageCompatibility', () => {
    it('有当前版本存储 → 返回 true', () => {
      dataStore['sys-v1.0.0-user'] = '{}'
      expect(checkStorageCompatibility()).toBe(true)
    })

    it('存储为空 → 返回 true', () => {
      expect(checkStorageCompatibility()).toBe(true)
    })

    it('只有 legacy 数据且 requireAuth=true → 返回 true（validateStorageData 返回 true）', () => {
      dataStore['sys-v1.0.0'] = JSON.stringify({ theme: 'dark' })
      expect(checkStorageCompatibility(true)).toBe(true)
    })

    it('异常时 → 返回 false', () => {
      const broken = new Proxy({} as any, {
        ownKeys() {
          throw new Error('boom')
        },
        get() {
          throw new Error('boom')
        }
      })
      vi.stubGlobal('localStorage', broken)
      expect(checkStorageCompatibility()).toBe(false)
    })
  })
})
