/**
 * utils/sys/upgrade.ts 完整测试
 * Proxy-based localStorage + vue ref intercept + StorageConfig getter mock
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── vi.hoisted: shared mutable state ──
const { mockElNotification, mockLogOut, dataStore, upgLogList, sc } = vi.hoisted(() => {
  const s: Record<string, string> = {}
  return {
    mockElNotification: vi.fn(),
    mockLogOut: vi.fn(),
    dataStore: s,
    upgLogList: { value: [] as any[] },
    sc: {
      CURRENT_VERSION: '1.0.0',
      SKIP_UPGRADE_VERSION: '0.0.0'
    }
  }
})

// ── Proxy-based localStorage ──
const ls = new Proxy(dataStore, {
  ownKeys() {
    return Object.keys(dataStore)
  },
  getOwnPropertyDescriptor(_t, p) {
    if (p in dataStore) return { enumerable: true, configurable: true }
    return undefined
  },
  get(_t, p: string | symbol) {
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
    if (typeof p === 'string' && p in dataStore) return dataStore[p]
    return undefined
  },
  set(_t, p: string, v: string) {
    dataStore[p] = v
    return true
  },
  deleteProperty(_t, p: string) {
    delete dataStore[p]
    return true
  },
  has(_t, p: string | symbol) {
    if (
      p === 'getItem' ||
      p === 'setItem' ||
      p === 'removeItem' ||
      p === 'clear' ||
      p === 'length' ||
      p === 'key'
    )
      return true
    return p in dataStore
  }
})

vi.stubGlobal('localStorage', ls)

// ── vue: intercept ref([]) to capture upgradeLogList ──
vi.mock('vue', async (importOriginal) => {
  const actual = await importOriginal<typeof import('vue')>()
  return {
    ...actual,
    ref: (val: unknown) => {
      if (Array.isArray(val)) {
        upgLogList.value = val
        return upgLogList
      }
      return actual.ref(val)
    }
  }
})

vi.mock('@/utils/element', () => ({ ElNotification: mockElNotification }))

vi.mock('@/store/modules/user', () => ({
  useUserStore: () => ({ logOut: mockLogOut })
}))

// ── StorageConfig: getters read from sc ──
vi.mock('@/utils/storage/storage-config', () => {
  const cfg = {
    VERSION_KEY: '__app_version__',
    UPGRADE_DELAY: 30,
    get CURRENT_VERSION() {
      return sc.CURRENT_VERSION
    },
    get SKIP_UPGRADE_VERSION() {
      return sc.SKIP_UPGRADE_VERSION
    },
    generateStorageKey: (storeId: string, version?: string) =>
      `sys-v${version ?? sc.CURRENT_VERSION}-${storeId}`,
    generateLegacyKey: (version?: string) => `sys-v${version ?? sc.CURRENT_VERSION}`,
    isVersionedKey: (key: string) => key.startsWith('sys-v'),
    isCurrentVersionKey: (key: string) => key.startsWith(`sys-v${sc.CURRENT_VERSION}`),
    createKeyPattern: (storeId: string) => new RegExp(`^sys-v[^-]+-${storeId}$`),
    createCurrentVersionPattern: () => new RegExp(`^sys-v${sc.CURRENT_VERSION}-`),
    createVersionPattern: () => new RegExp('^sys-v'),
    extractVersionFromKey: (key: string) => {
      const m = key.match(/^sys-v([^-]+)/)
      return m ? m[1] : null
    },
    extractStoreIdFromKey: (key: string) => {
      const m = key.match(/^sys-v[^-]+-(.+)$/)
      return m ? m[1] : null
    }
  }
  return { StorageConfig: cfg }
})

// ── console spies ──
const mockConsoleInfo = vi.spyOn(console, 'info').mockImplementation(() => {})
const mockConsoleWarn = vi.spyOn(console, 'warn').mockImplementation(() => {})
const mockConsoleError = vi.spyOn(console, 'error').mockImplementation(() => {})
const mockConsoleDebug = vi.spyOn(console, 'debug').mockImplementation(() => {})

import { systemUpgrade } from '@/utils/sys/upgrade'

// ── helpers ──
function reset() {
  for (const k of Object.keys(dataStore)) delete dataStore[k]
  upgLogList.value = []
  sc.CURRENT_VERSION = '1.0.0'
  sc.SKIP_UPGRADE_VERSION = '0.0.0'
  mockLogOut.mockImplementation(() => {})
  mockElNotification.mockImplementation(() => {})
  vi.clearAllMocks()
}

describe('utils/sys/upgrade', () => {
  beforeEach(() => {
    reset()
    vi.useRealTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  // ═══════════════════════════════════════════
  // shouldSkipUpgrade
  // ═══════════════════════════════════════════
  describe('shouldSkipUpgrade', () => {
    it('CURRENT === SKIP -> skip, no localStorage write', async () => {
      sc.CURRENT_VERSION = '0.0.0'
      sc.SKIP_UPGRADE_VERSION = '0.0.0'
      await systemUpgrade()
      expect(mockElNotification).not.toHaveBeenCalled()
      expect(dataStore['__app_version__']).toBeUndefined()
    })

    it('CURRENT !== SKIP -> not skip', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      sc.SKIP_UPGRADE_VERSION = '0.0.0'
      await systemUpgrade()
      expect(dataStore['__app_version__']).toBe('2.0.0')
    })
  })

  // ═══════════════════════════════════════════
  // processUpgrade - first visit
  // ═══════════════════════════════════════════
  describe('processUpgrade - first visit', () => {
    it('no stored version -> set current version', async () => {
      sc.CURRENT_VERSION = '1.2.3'
      await systemUpgrade()
      expect(dataStore['__app_version__']).toBe('1.2.3')
      expect(mockElNotification).not.toHaveBeenCalled()
    })
  })

  // ═══════════════════════════════════════════
  // processUpgrade - same version
  // ═══════════════════════════════════════════
  describe('processUpgrade - same version', () => {
    it('stored === current -> no action', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '2.0.0'
      await systemUpgrade()
      expect(mockElNotification).not.toHaveBeenCalled()
    })
  })

  // ═══════════════════════════════════════════
  // processUpgrade - no legacy data
  // ═══════════════════════════════════════════
  describe('processUpgrade - no legacy data', () => {
    it('no legacy keys -> update version + info log', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      await systemUpgrade()
      expect(dataStore['__app_version__']).toBe('2.0.0')
      expect(mockElNotification).not.toHaveBeenCalled()
      expect(mockConsoleInfo).toHaveBeenCalledWith('[Upgrade] 无旧数据，已更新版本号')
    })
  })

  // ═══════════════════════════════════════════
  // processUpgrade - has legacy + empty upgradeLogList
  // ═══════════════════════════════════════════
  describe('processUpgrade - has legacy, empty logs', () => {
    it('has legacy but logs empty -> executeUpgrade warn + return', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old_user_data'

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(mockConsoleWarn).toHaveBeenCalledWith('[Upgrade] 升级日志列表为空')
      expect(mockElNotification).not.toHaveBeenCalled()
      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // processUpgrade - full upgrade (no relogin)
  // ═══════════════════════════════════════════
  describe('processUpgrade - full upgrade (no relogin)', () => {
    it('notification + version update + cleanup + info log', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old_user'
      dataStore['sys-v0.9.0-setting'] = 'old_setting'

      upgLogList.value = [
        {
          version: '2.0.0',
          title: '<h3>Update Title</h3>',
          date: '2025-06-01',
          requireReLogin: false
        }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(mockElNotification).toHaveBeenCalledTimes(1)
      const n = mockElNotification.mock.calls[0][0]
      expect(n.title).toBe('系统升级公告')
      expect(n.type).toBe('success')
      expect(n.duration).toBe(0)
      expect(n.dangerouslyUseHTMLString).toBe(true)
      expect(n.message).toContain('2.0.0')
      expect(n.message).toContain('<h3>Update Title</h3>')
      expect(n.message).not.toContain('请重新登录')

      expect(dataStore['__app_version__']).toBe('2.0.0')
      expect(dataStore['sys-v0.9.0-user']).toBeUndefined()
      expect(dataStore['sys-v0.9.0-setting']).toBeUndefined()
      expect(mockLogOut).not.toHaveBeenCalled()
      expect(mockConsoleInfo).toHaveBeenCalledWith('[Upgrade] 升级完成: 1.0.0 → 2.0.0')
      expect(mockConsoleInfo).toHaveBeenCalledWith('[Upgrade] 已清理旧存储: sys-v0.9.0-user')
      expect(mockConsoleInfo).toHaveBeenCalledWith('[Upgrade] 已清理旧存储: sys-v0.9.0-setting')

      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // processUpgrade - full upgrade (require relogin)
  // ═══════════════════════════════════════════
  describe('processUpgrade - full upgrade (require relogin)', () => {
    it('requireReLogin=true -> has relogin hint + logout', async () => {
      sc.CURRENT_VERSION = '3.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      upgLogList.value = [
        {
          version: '3.0.0',
          title: '<h3>Major Update</h3>',
          date: '2025-12-01',
          requireReLogin: true
        }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      const n = mockElNotification.mock.calls[0][0]
      expect(n.message).toContain('请重新登录后继续使用')
      expect(dataStore['__app_version__']).toBe('3.0.0')
      expect(dataStore['sys-v0.9.0-user']).toBeUndefined()
      expect(mockLogOut).toHaveBeenCalledTimes(1)
      expect(mockConsoleInfo).toHaveBeenCalledWith('[Upgrade] 已执行升级后登出')

      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // shouldRequireReLogin - version range
  // ═══════════════════════════════════════════
  describe('shouldRequireReLogin - version range', () => {
    it('item.version > stored && <= current && requireReLogin -> true', async () => {
      sc.CURRENT_VERSION = '3.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      upgLogList.value = [
        { version: '4.0.0', title: 'future', date: '2026', requireReLogin: true },
        { version: '2.0.0', title: '<p>middle</p>', date: '2025', requireReLogin: true },
        { version: '0.5.0', title: 'old', date: '2024', requireReLogin: true }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(mockLogOut).toHaveBeenCalled()
      expect(mockElNotification).toHaveBeenCalled()
      vi.useRealTimers()
    })

    it('requireReLogin=false -> no logout', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      upgLogList.value = [
        { version: '2.0.0', title: '<p>normal</p>', date: '2025', requireReLogin: false }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(mockElNotification).toHaveBeenCalled()
      expect(mockLogOut).not.toHaveBeenCalled()
      vi.useRealTimers()
    })

    it('normalizeVersion strips v prefix', async () => {
      sc.CURRENT_VERSION = 'v3.0.0'
      dataStore['__app_version__'] = 'v1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      upgLogList.value = [
        { version: 'v2.0.0', title: '<p>v-prefix</p>', date: '2025', requireReLogin: true }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(mockLogOut).toHaveBeenCalled()
      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // findLegacyStorage
  // ═══════════════════════════════════════════
  describe('findLegacyStorage', () => {
    it('oldSysKey: legacy key without dash', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0'] = 'old_single'

      upgLogList.value = [{ version: '2.0.0', title: '<p>cleanup</p>', date: '2025' }]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(dataStore['sys-v0.9.0']).toBeUndefined()
      expect(mockConsoleInfo).toHaveBeenCalledWith('[Upgrade] 已清理旧存储: sys-v0.9.0')
      vi.useRealTimers()
    })

    it('oldVersionKeys: keys with dash', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v2.0.0-user'] = 'current_data'
      dataStore['sys-v0.9.0-user'] = 'old_user'
      dataStore['sys-v0.9.0-setting'] = 'old_setting'

      upgLogList.value = [{ version: '2.0.0', title: '<p>cleanup</p>', date: '2025' }]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(dataStore['sys-v0.9.0-user']).toBeUndefined()
      expect(dataStore['sys-v0.9.0-setting']).toBeUndefined()
      expect(dataStore['sys-v2.0.0-user']).toBe('current_data')
      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // buildUpgradeMessage
  // ═══════════════════════════════════════════
  describe('buildUpgradeMessage', () => {
    it('no requireReLogin -> no relogin hint', async () => {
      sc.CURRENT_VERSION = '2.5.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      upgLogList.value = [
        { version: '2.0.0', title: '<h4>Custom</h4>', date: '2025', requireReLogin: false }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      const msg: string = mockElNotification.mock.calls[0][0].message
      expect(msg).toContain('2.5.0')
      expect(msg).toContain('<h4>Custom</h4>')
      expect(msg).not.toContain('请重新登录')
      vi.useRealTimers()
    })

    it('requireReLogin=true -> has relogin hint', async () => {
      sc.CURRENT_VERSION = '3.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      upgLogList.value = [
        { version: '2.0.0', title: '<p>relogin</p>', date: '2025', requireReLogin: true }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      const msg: string = mockElNotification.mock.calls[0][0].message
      expect(msg).toContain('请重新登录后继续使用')
      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // performLogout - exception handling
  // ═══════════════════════════════════════════
  describe('performLogout - exception handling', () => {
    it('logOut throws -> catch, no crash', async () => {
      sc.CURRENT_VERSION = '3.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      mockLogOut.mockImplementation(() => {
        throw new Error('logout boom')
      })

      upgLogList.value = [
        { version: '2.0.0', title: '<p>err</p>', date: '2025', requireReLogin: true }
      ]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(mockConsoleError).toHaveBeenCalledWith('[Upgrade] 升级后登出失败:', expect.any(Error))
      expect(mockElNotification).toHaveBeenCalled()
      expect(dataStore['__app_version__']).toBe('3.0.0')
      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // executeUpgrade - exception handling
  // ═══════════════════════════════════════════
  describe('executeUpgrade - exception handling', () => {
    it('ElNotification throws -> catch log', async () => {
      sc.CURRENT_VERSION = '3.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      mockElNotification.mockImplementation(() => {
        throw new Error('notif boom')
      })

      upgLogList.value = [{ version: '2.0.0', title: '<p>err</p>', date: '2025' }]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(mockConsoleError).toHaveBeenCalledWith(
        '[Upgrade] 系统升级处理失败:',
        expect.any(Error)
      )
      vi.useRealTimers()
    })
  })

  // ═══════════════════════════════════════════
  // edge cases
  // ═══════════════════════════════════════════
  describe('edge cases', () => {
    it('only oldSysKey no oldVersionKeys -> cleanup', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0'] = 'legacy_single'

      upgLogList.value = [{ version: '2.0.0', title: '<p>cleanup</p>', date: '2025' }]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(dataStore['sys-v0.9.0']).toBeUndefined()
      expect(dataStore['__app_version__']).toBe('2.0.0')
      vi.useRealTimers()
    })

    it('only oldVersionKeys no oldSysKey -> cleanup', async () => {
      sc.CURRENT_VERSION = '2.0.0'
      dataStore['__app_version__'] = '1.0.0'
      dataStore['sys-v0.9.0-user'] = 'old'

      upgLogList.value = [{ version: '2.0.0', title: '<p>cleanup</p>', date: '2025' }]

      vi.useFakeTimers()
      await systemUpgrade()
      vi.advanceTimersByTime(30)

      expect(dataStore['sys-v0.9.0-user']).toBeUndefined()
      vi.useRealTimers()
    })
  })
})
