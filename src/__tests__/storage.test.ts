/**
 * Storage 完整测试
 * 覆盖: storage.ts (core), storage-config.ts (constants), notification-storage.ts,
 *       storage/index.ts (aggregation)
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ═══════════════════════════════════════
// Part 1: StorageConfig (constants & helpers)
// ═══════════════════════════════════════
import { StorageConfig } from '@/utils/storage/storage-config'

describe('StorageConfig — Constants', () => {
  it('should define CURRENT_VERSION', () => {
    expect(StorageConfig.CURRENT_VERSION).toBeTruthy()
    expect(typeof StorageConfig.CURRENT_VERSION).toBe('string')
  })

  it('should define STORAGE_PREFIX', () => {
    expect(StorageConfig.STORAGE_PREFIX).toBe('sys-v')
  })

  it('should define VERSION_KEY', () => {
    expect(StorageConfig.VERSION_KEY).toBe('sys-version')
  })

  it('should define THEME_KEY', () => {
    expect(StorageConfig.THEME_KEY).toBe('sys-theme')
  })

  it('should define SKIP_UPGRADE_VERSION', () => {
    expect(StorageConfig.SKIP_UPGRADE_VERSION).toBe('1.0.0')
  })
})

describe('StorageConfig — generateStorageKey', () => {
  it('should generate versioned key with default version', () => {
    const key = StorageConfig.generateStorageKey('user')
    expect(key).toMatch(/^sys-v/)
    expect(key).toContain('-user')
  })

  it('should generate key with explicit version', () => {
    const key = StorageConfig.generateStorageKey('setting', '2.0.0')
    expect(key).toBe('sys-v2.0.0-setting')
  })
})

describe('StorageConfig — generateLegacyKey', () => {
  it('should generate legacy key', () => {
    const key = StorageConfig.generateLegacyKey('1.0.0')
    expect(key).toBe('sys-v1.0.0')
  })

  it('should use current version by default', () => {
    const key = StorageConfig.generateLegacyKey()
    expect(key).toBe(`sys-v${StorageConfig.CURRENT_VERSION}`)
  })
})

describe('StorageConfig — createKeyPattern', () => {
  it('should match keys for a specific storeId', () => {
    const pattern = StorageConfig.createKeyPattern('user')
    expect(pattern.test('sys-v1.0.0-user')).toBe(true)
    expect(pattern.test('sys-v2.0.0-user')).toBe(true)
    expect(pattern.test('sys-v1.0.0-setting')).toBe(false)
    expect(pattern.test('random-key')).toBe(false)
  })

  it('should not match partial storeId matches', () => {
    const pattern = StorageConfig.createKeyPattern('user')
    expect(pattern.test('sys-v1.0.0-users')).toBe(false)
    expect(pattern.test('sys-v1.0.0-user-extra')).toBe(false)
  })
})

describe('StorageConfig — createCurrentVersionPattern', () => {
  it('should match keys with current version prefix', () => {
    const pattern = StorageConfig.createCurrentVersionPattern()
    const ver = StorageConfig.CURRENT_VERSION
    expect(pattern.test(`sys-v${ver}-user`)).toBe(true)
    expect(pattern.test(`sys-v${ver}-`)).toBe(true)
  })

  it('should not match keys with different version prefix', () => {
    const pattern = StorageConfig.createCurrentVersionPattern()
    expect(pattern.test('sys-v0.0.1-user')).toBe(false)
  })
})

describe('StorageConfig — createVersionPattern', () => {
  it('should match any versioned key', () => {
    const pattern = StorageConfig.createVersionPattern()
    expect(pattern.test('sys-v1.0.0-user')).toBe(true)
    expect(pattern.test('sys-v2.0.0-setting')).toBe(true)
    expect(pattern.test('sys-v0.0.1-anything')).toBe(true)
    expect(pattern.test('not-sys-key')).toBe(false)
  })
})

describe('StorageConfig — isCurrentVersionKey', () => {
  it('should return true for current version prefixed keys', () => {
    const ver = StorageConfig.CURRENT_VERSION
    expect(StorageConfig.isCurrentVersionKey(`sys-v${ver}-user`)).toBe(true)
  })

  it('should return false for other version prefixed keys', () => {
    expect(StorageConfig.isCurrentVersionKey('sys-v0.0.1-user')).toBe(false)
  })

  it('should return false for non-versioned keys', () => {
    expect(StorageConfig.isCurrentVersionKey('random')).toBe(false)
  })
})

describe('StorageConfig — isVersionedKey', () => {
  it('should return true for any versioned key', () => {
    expect(StorageConfig.isVersionedKey('sys-v1.0.0-user')).toBe(true)
    expect(StorageConfig.isVersionedKey('sys-v0.0.1-setting')).toBe(true)
  })

  it('should return false for non-versioned keys', () => {
    expect(StorageConfig.isVersionedKey('other-key')).toBe(false)
    expect(StorageConfig.isVersionedKey('')).toBe(false)
  })
})

describe('StorageConfig — extractVersionFromKey', () => {
  it('should extract version from valid key', () => {
    expect(StorageConfig.extractVersionFromKey('sys-v1.0.0-user')).toBe('1.0.0')
    expect(StorageConfig.extractVersionFromKey('sys-v2.1.0-setting')).toBe('2.1.0')
    expect(StorageConfig.extractVersionFromKey('sys-v0.0.1-anything')).toBe('0.0.1')
  })

  it('should return null for invalid keys', () => {
    expect(StorageConfig.extractVersionFromKey('not-a-key')).toBeNull()
    expect(StorageConfig.extractVersionFromKey('')).toBeNull()
  })
})

describe('StorageConfig — extractStoreIdFromKey', () => {
  it('should extract storeId from valid key', () => {
    expect(StorageConfig.extractStoreIdFromKey('sys-v1.0.0-user')).toBe('user')
    expect(StorageConfig.extractStoreIdFromKey('sys-v2.1.0-setting')).toBe('setting')
    expect(StorageConfig.extractStoreIdFromKey('sys-v1.0.0-with-dashes')).toBe('with-dashes')
  })

  it('should return null for keys without storeId', () => {
    expect(StorageConfig.extractStoreIdFromKey('sys-v1.0.0')).toBeNull()
    expect(StorageConfig.extractStoreIdFromKey('not-a-key')).toBeNull()
  })
})

// ═══════════════════════════════════════
// Part 2: Core storage.ts (getSysVersion, getSystemStorage, validateStorageData, checkStorageCompatibility)
// ═══════════════════════════════════════

const dataStore = vi.hoisted(() => {
  const s: Record<string, string> = {}
  return s
})

vi.mock('@/utils/element', () => ({ ElMessage: vi.fn() }))
vi.mock('@/router', () => ({ router: { push: vi.fn() } }))
vi.mock('@/utils/logger', () => ({
  logger: { warn: vi.fn(), error: vi.fn(), info: vi.fn(), debug: vi.fn(), log: vi.fn() }
}))
vi.mock('@/store/modules/user', () => ({
  useUserStore: vi.fn(() => ({ logOut: vi.fn() }))
}))
vi.mock('@/logic/authEventManager', () => ({
  authEventBus: { emit: vi.fn() }
}))

// Proxy-based localStorage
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

const { getSystemStorage, getSysVersion, validateStorageData, checkStorageCompatibility } =
  await import('@/utils/storage/storage')

function cleanStore() {
  for (const k of Object.keys(dataStore)) delete dataStore[k]
  vi.clearAllMocks()
}

describe('utils/storage — core functions', () => {
  beforeEach(() => {
    cleanStore()
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.stubGlobal('localStorage', ls)
  })

  // ── getSysVersion ──
  describe('getSysVersion', () => {
    it('VERSION_KEY 不存在 → 返回 null', () => {
      expect(getSysVersion()).toBeNull()
    })

    it('VERSION_KEY 存在 → 返回版本号', () => {
      dataStore['sys-version'] = '1.2.3'
      expect(getSysVersion()).toBe('1.2.3')
    })
  })

  // ── getSystemStorage ──
  describe('getSystemStorage', () => {
    it('无 legacy key → 返回 null', () => {
      expect(getSystemStorage()).toBeNull()
    })

    it('有 legacy key → 返回解析后的对象', () => {
      dataStore['sys-v1.0.0'] = JSON.stringify({ theme: 'dark', lang: 'zh' })
      const result = getSystemStorage()
      expect(result).toEqual({ theme: 'dark', lang: 'zh' })
    })

    it('legacy key 非 JSON → throws', () => {
      dataStore['sys-v1.0.0'] = 'not-json'
      expect(() => getSystemStorage()).toThrow()
    })

    it('should return parsed data from explicit version', () => {
      const testData = { foo: 'bar' }
      dataStore['sys-v2.0.0'] = JSON.stringify(testData)
      dataStore['sys-version'] = '2.0.0'
      const result = getSystemStorage()
      expect(result).toEqual(testData)
    })
  })

  // ── validateStorageData ──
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

    it('无任何存储且 requireAuth=true → 执行登出，返回 false', async () => {
      const { router } = await import('@/router')
      const result = validateStorageData(true)
      expect(result).toBe(false)
      vi.advanceTimersByTime(1000)
      expect(router.push).toHaveBeenCalledWith({ name: 'Login' })
    })

    it('localStorage 访问异常 requireAuth=false → 返回 true', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

    it('localStorage 访问异常 requireAuth=true → 返回 false', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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
    })
  })

  // ── checkStorageCompatibility ──
  describe('checkStorageCompatibility', () => {
    it('有当前版本存储 → 返回 true', () => {
      dataStore['sys-v1.0.0-user'] = '{}'
      expect(checkStorageCompatibility()).toBe(true)
    })

    it('存储为空 → 返回 true', () => {
      expect(checkStorageCompatibility()).toBe(true)
    })

    it('只有 legacy 数据且 requireAuth=true → 返回 true', () => {
      dataStore['sys-v1.0.0'] = JSON.stringify({ theme: 'dark' })
      expect(checkStorageCompatibility(true)).toBe(true)
    })

    it('异常时 → 返回 false', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

// ═══════════════════════════════════════
// Part 3: NotificationStorage (IndexedDB)
// ═══════════════════════════════════════

interface MockIDBRecord {
  [key: string]: unknown
}

const mockDB = vi.hoisted(() => {
  const store: Map<string, MockIDBRecord> = new Map()
  return { store }
})

function createMockRequest(result: unknown) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const req: any = { onsuccess: null, onerror: null, result, error: null }
  Promise.resolve().then(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const event = { target: req } as any
    if (req.onsuccess) req.onsuccess(event)
  })
  return req
}

function createMockIDB() {
  const objectStore = {
    get: vi.fn((id: string) => {
      const record = mockDB.store.get(id)
      return createMockRequest(record)
    }),
    add: vi.fn((item: MockIDBRecord) => {
      mockDB.store.set(item.id as string, item)
      return createMockRequest(item.id)
    }),
    put: vi.fn((item: MockIDBRecord) => {
      mockDB.store.set(item.id as string, item)
      return createMockRequest(undefined)
    }),
    delete: vi.fn((id: string) => {
      mockDB.store.delete(id)
      return createMockRequest(undefined)
    }),
    getAll: vi.fn((type?: string) => {
      let records = Array.from(mockDB.store.values())
      if (type) records = records.filter((r) => r.type === type)
      return createMockRequest(records)
    }),
    clear: vi.fn(() => {
      mockDB.store.clear()
      return createMockRequest(undefined)
    }),
    index: vi.fn((_name: string) => ({
      getAll: vi.fn((type?: string) => {
        let records = Array.from(mockDB.store.values())
        if (type) records = records.filter((r) => r.type === type)
        return createMockRequest(records)
      })
    }))
  }

  return {
    transaction: vi.fn((_storeNames: string[], _mode: string) => ({
      objectStore: (_name: string) => objectStore
    })),
    objectStoreNames: { contains: vi.fn(() => true) },
    createObjectStore: vi.fn((_name: string) => objectStore)
  }
}

const mockIndexedDB = {
  open: vi.fn(() => {
    const db = createMockIDB()
    const request = {
      onerror: null as ((ev: Event) => void) | null,
      onsuccess: null as ((ev: Event) => void) | null,
      onupgradeneeded: null as ((ev: Event) => void) | null,
      result: db,
      error: null
    }
    Promise.resolve().then(() => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const upgradeEvent = { target: { result: db } } as any
      if (request.onupgradeneeded) request.onupgradeneeded(upgradeEvent)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const successEvent = { target: { result: db } } as any
      if (request.onsuccess) request.onsuccess(successEvent)
    })
    return request
  })
}

vi.stubGlobal('indexedDB', mockIndexedDB)

const notificationModule = await import('@/utils/storage/notification-storage')
const storageIndex = await import('@/utils/storage/index')

describe('utils/storage — aggregation (index.ts)', () => {
  beforeEach(() => {
    for (const k of Object.keys(dataStore)) delete dataStore[k]
    mockDB.store.clear()
    vi.clearAllMocks()
  })

  it('导出 StorageConfig', () => {
    expect(storageIndex.StorageConfig).toBeDefined()
    expect(storageIndex.StorageConfig.CURRENT_VERSION).toBe('1.0.0')
    expect(storageIndex.StorageConfig.STORAGE_PREFIX).toBe('sys-v')
  })

  it('导出 StorageKeyManager', () => {
    expect(storageIndex.StorageKeyManager).toBeDefined()
  })

  it('导出 getSystemStorage', () => {
    expect(storageIndex.getSystemStorage).toBeDefined()
    expect(typeof storageIndex.getSystemStorage).toBe('function')
  })

  it('导出 getSysVersion', () => {
    expect(storageIndex.getSysVersion).toBeDefined()
    expect(typeof storageIndex.getSysVersion).toBe('function')
  })

  it('导出 validateStorageData', () => {
    expect(storageIndex.validateStorageData).toBeDefined()
    expect(typeof storageIndex.validateStorageData).toBe('function')
  })

  it('导出 checkStorageCompatibility', () => {
    expect(storageIndex.checkStorageCompatibility).toBeDefined()
    expect(typeof storageIndex.checkStorageCompatibility).toBe('function')
  })

  it('StorageConfig.generateStorageKey 生成正确键名', () => {
    const key = storageIndex.StorageConfig.generateStorageKey('user')
    expect(key).toBe('sys-v1.0.0-user')
  })

  it('StorageConfig.isVersionedKey 判断版本化键', () => {
    expect(storageIndex.StorageConfig.isVersionedKey('sys-v1.0.0-user')).toBe(true)
    expect(storageIndex.StorageConfig.isVersionedKey('other-key')).toBe(false)
  })

  it('StorageConfig.extractVersionFromKey 提取版本号', () => {
    const version = storageIndex.StorageConfig.extractVersionFromKey('sys-v2.0.0-user')
    expect(version).toBe('2.0.0')
  })

  it('StorageConfig.extractStoreIdFromKey 提取存储ID', () => {
    const storeId = storageIndex.StorageConfig.extractStoreIdFromKey('sys-v1.0.0-user')
    expect(storeId).toBe('user')
  })
})

describe('utils/storage — NotificationStorage', () => {
  beforeEach(() => {
    for (const k of Object.keys(dataStore)) delete dataStore[k]
    mockDB.store.clear()
    vi.clearAllMocks()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  const { notificationStorage } = notificationModule

  describe('add & getAll', () => {
    it('添加通知并获取', async () => {
      const id = await notificationStorage.add({
        title: '测试通知',
        content: '内容',
        time: '2024-01-01',
        type: 'notice'
      })
      expect(id).toMatch(/^notif_\d+_/)
      const all = await notificationStorage.getAll()
      expect(all).toHaveLength(1)
      expect(all[0].title).toBe('测试通知')
      expect(all[0].read).toBe(false)
      expect(all[0].id).toBe(id)
    })

    it('getAll 按类型过滤', async () => {
      await notificationStorage.add({ title: '通知1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '消息1', time: '2024-01-01', type: 'message' })
      await notificationStorage.add({ title: '通知2', time: '2024-01-01', type: 'notice' })

      const notices = await notificationStorage.getAll('notice')
      expect(notices).toHaveLength(2)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      notices.forEach((n: any) => expect(n.type).toBe('notice'))

      const messages = await notificationStorage.getAll('message')
      expect(messages).toHaveLength(1)
      expect(messages[0].title).toBe('消息1')
    })

    it('getAll 按创建时间倒序排序', async () => {
      let mockTime = 1000
      const realNow = Date.now
      vi.spyOn(Date, 'now').mockImplementation(() => mockTime++)

      const id1 = await notificationStorage.add({
        title: '第一条',
        time: '2024-01-01',
        type: 'notice'
      })
      const id2 = await notificationStorage.add({
        title: '第二条',
        time: '2024-01-01',
        type: 'notice'
      })

      Date.now = realNow

      const all = await notificationStorage.getAll()
      expect(all[0].id).toBe(id2)
      expect(all[1].id).toBe(id1)
    })
  })

  describe('markAsRead', () => {
    it('标记单条通知为已读', async () => {
      const id = await notificationStorage.add({
        title: '测试',
        time: '2024-01-01',
        type: 'notice'
      })
      await notificationStorage.markAsRead(id)
      const all = await notificationStorage.getAll()
      expect(all[0].read).toBe(true)
    })

    it('标记不存在的 id 不报错', async () => {
      await expect(notificationStorage.markAsRead('nonexistent')).resolves.toBeUndefined()
    })

    it('markAllAsRead 标记所有为已读', async () => {
      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '3', time: '2024-01-01', type: 'message' })
      await notificationStorage.markAllAsRead()
      const all = await notificationStorage.getAll()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(all.every((n: any) => n.read)).toBe(true)
    })

    it('markAllAsRead 按类型标记', async () => {
      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'message' })
      await notificationStorage.markAllAsRead('notice')
      const all = await notificationStorage.getAll()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const notices = all.filter((n: any) => n.type === 'notice')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const messages = all.filter((n: any) => n.type === 'message')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(notices.every((n: any) => n.read)).toBe(true)
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      expect(messages.every((n: any) => n.read)).toBe(false)
    })
  })

  describe('delete', () => {
    it('删除通知', async () => {
      const id = await notificationStorage.add({
        title: '待删除',
        time: '2024-01-01',
        type: 'notice'
      })
      await notificationStorage.delete(id)
      const all = await notificationStorage.getAll()
      expect(all).toHaveLength(0)
    })
  })

  describe('clear', () => {
    it('清空所有通知', async () => {
      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'message' })
      await notificationStorage.clear()
      const all = await notificationStorage.getAll()
      expect(all).toHaveLength(0)
    })

    it('按类型清空通知', async () => {
      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'message' })
      await notificationStorage.clear('notice')
      const all = await notificationStorage.getAll()
      expect(all).toHaveLength(1)
      expect(all[0].type).toBe('message')
    })
  })

  describe('getUnreadCount', () => {
    it('获取未读数量', async () => {
      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'notice' })
      const id3 = await notificationStorage.add({ title: '3', time: '2024-01-01', type: 'notice' })
      await notificationStorage.markAsRead(id3)
      const count = await notificationStorage.getUnreadCount()
      expect(count).toBe(2)
    })

    it('按类型获取未读数量', async () => {
      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'message' })
      await notificationStorage.add({ title: '3', time: '2024-01-01', type: 'message' })
      const noticeUnread = await notificationStorage.getUnreadCount('notice')
      expect(noticeUnread).toBe(1)
      const messageUnread = await notificationStorage.getUnreadCount('message')
      expect(messageUnread).toBe(2)
    })
  })

  describe('NotificationItem 类型导出', () => {
    it('导出 notificationStorage 实例', () => {
      expect(notificationModule.notificationStorage).toBeDefined()
    })
  })
})
