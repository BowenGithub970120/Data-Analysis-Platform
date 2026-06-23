/**
 * utils/storage/index.ts 和 utils/storage/notification-storage.ts 测试
 * mock @/utils/logger, localStorage (Proxy), IndexedDB
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── vi.hoisted ──
const dataStore = vi.hoisted(() => {
  const s: Record<string, string> = {}
  return s
})

// ── mock logger ──
vi.mock('@/utils/logger', () => ({
  logger: {
    log: vi.fn(),
    warn: vi.fn(),
    error: vi.fn(),
    info: vi.fn(),
    debug: vi.fn()
  }
}))

// ── mock @/utils/element (storage.ts 依赖) ──
vi.mock('@/utils/element', () => ({
  ElMessage: vi.fn()
}))

// ── mock @/router (storage.ts 依赖) ──
vi.mock('@/router', () => ({
  router: { push: vi.fn() }
}))

// ── mock @/logic/authEventManager (storage.ts 依赖) ──
vi.mock('@/logic/authEventManager', () => ({
  authEventBus: { emit: vi.fn() }
}))

// ── Proxy-based localStorage ──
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

// ── mock IndexedDB (fake-indexeddb pattern) ──
interface MockIDBRecord {
  [key: string]: unknown
}

const mockDB = vi.hoisted(() => {
  const store: Map<string, MockIDBRecord> = new Map()
  return { store }
})

/** 创建一个 mock IDBRequest，其 onsuccess/onerror 会在微任务中自动触发 */
function createMockRequest(result: unknown) {
  const req: any = {
    onsuccess: null,
    onerror: null,
    result,
    error: null
  }
  Promise.resolve().then(() => {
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
      if (type) {
        records = records.filter((r) => r.type === type)
      }
      return createMockRequest(records)
    }),
    clear: vi.fn(() => {
      mockDB.store.clear()
      return createMockRequest(undefined)
    }),
    index: vi.fn((_name: string) => {
      return {
        getAll: vi.fn((type?: string) => {
          let records = Array.from(mockDB.store.values())
          if (type) {
            records = records.filter((r) => r.type === type)
          }
          return createMockRequest(records)
        })
      }
    })
  }

  const db = {
    transaction: vi.fn((_storeNames: string[], _mode: string) => {
      return { objectStore: (_name: string) => objectStore }
    }),
    objectStoreNames: {
      contains: vi.fn(() => true)
    },
    createObjectStore: vi.fn((_name: string) => {
      return objectStore
    })
  }
  return db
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
    // 同步触发 onupgradeneeded 和 onsuccess（Promise.resolve 会在下一个微任务执行）
    // event.target.result 指向 db
    Promise.resolve().then(() => {
      const upgradeEvent = { target: { result: db } } as any
      if (request.onupgradeneeded) request.onupgradeneeded(upgradeEvent)
      const successEvent = { target: { result: db } } as any
      if (request.onsuccess) request.onsuccess(successEvent)
    })
    return request
  })
}

vi.stubGlobal('indexedDB', mockIndexedDB)

// ── 动态导入 ──
const storageIndex = await import('@/utils/storage/index')
const notificationModule = await import('@/utils/storage/notification-storage')

// ── helpers ──
function cleanStore() {
  for (const k of Object.keys(dataStore)) delete dataStore[k]
  mockDB.store.clear()
  vi.clearAllMocks()
}

describe('utils/storage/index.ts - 聚合导出', () => {
  beforeEach(() => {
    cleanStore()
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

describe('utils/storage/notification-storage.ts - NotificationStorage', () => {
  beforeEach(() => {
    cleanStore()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  describe('add & getAll', () => {
    it('添加通知并获取', async () => {
      const { notificationStorage } = notificationModule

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
      const { notificationStorage } = notificationModule

      await notificationStorage.add({
        title: '通知1',
        time: '2024-01-01',
        type: 'notice'
      })
      await notificationStorage.add({
        title: '消息1',
        time: '2024-01-01',
        type: 'message'
      })
      await notificationStorage.add({
        title: '通知2',
        time: '2024-01-01',
        type: 'notice'
      })

      const notices = await notificationStorage.getAll('notice')
      expect(notices).toHaveLength(2)
      notices.forEach((n: any) => expect(n.type).toBe('notice'))

      const messages = await notificationStorage.getAll('message')
      expect(messages).toHaveLength(1)
      expect(messages[0].title).toBe('消息1')
    })

    it('getAll 按创建时间倒序排序', async () => {
      const { notificationStorage } = notificationModule

      // mock Date.now 返回递增值确保时间戳不同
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
      const { notificationStorage } = notificationModule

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
      const { notificationStorage } = notificationModule

      await expect(notificationStorage.markAsRead('nonexistent')).resolves.toBeUndefined()
    })

    it('markAllAsRead 标记所有为已读', async () => {
      const { notificationStorage } = notificationModule

      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '3', time: '2024-01-01', type: 'message' })

      await notificationStorage.markAllAsRead()

      const all = await notificationStorage.getAll()
      expect(all.every((n: any) => n.read)).toBe(true)
    })

    it('markAllAsRead 按类型标记', async () => {
      const { notificationStorage } = notificationModule

      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'message' })

      await notificationStorage.markAllAsRead('notice')

      const all = await notificationStorage.getAll()
      const notices = all.filter((n: any) => n.type === 'notice')
      const messages = all.filter((n: any) => n.type === 'message')
      expect(notices.every((n: any) => n.read)).toBe(true)
      expect(messages.every((n: any) => n.read)).toBe(false)
    })
  })

  describe('delete', () => {
    it('删除通知', async () => {
      const { notificationStorage } = notificationModule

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
      const { notificationStorage } = notificationModule

      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'message' })

      await notificationStorage.clear()

      const all = await notificationStorage.getAll()
      expect(all).toHaveLength(0)
    })

    it('按类型清空通知', async () => {
      const { notificationStorage } = notificationModule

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
      const { notificationStorage } = notificationModule

      await notificationStorage.add({ title: '1', time: '2024-01-01', type: 'notice' })
      await notificationStorage.add({ title: '2', time: '2024-01-01', type: 'notice' })
      const id3 = await notificationStorage.add({ title: '3', time: '2024-01-01', type: 'notice' })

      await notificationStorage.markAsRead(id3)

      const count = await notificationStorage.getUnreadCount()
      expect(count).toBe(2)
    })

    it('按类型获取未读数量', async () => {
      const { notificationStorage } = notificationModule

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
    it('导出 NotificationItem 类型', () => {
      // 类型导出在运行时无法直接检查，验证 notificationStorage 实例可用即可
      expect(notificationModule.notificationStorage).toBeDefined()
    })
  })
})
