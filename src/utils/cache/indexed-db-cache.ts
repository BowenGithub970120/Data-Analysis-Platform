/**
 * IndexedDB 缓存工具
 * 用于前端数据缓存，减少 API 请求
 *
 * 功能：
 * 1. 数据缓存和读取
 * 2. 自动过期管理
 * 3. 缓存统计
 * 4. LRU 淘汰策略
 */

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
interface CacheItem<T = any> {
  key: string
  value: T
  timestamp: number
  expireTime: number
  accessCount: number
  lastAccess: number
}

interface CacheStats {
  totalItems: number
  hitCount: number
  missCount: number
  hitRate: number
  totalSize: number
}

class IndexedDBCache {
  private dbName = 'app-cache'
  private storeName = 'cache-store'
  private version = 1
  private db: IDBDatabase | null = null
  private maxItems = 500 // 最大缓存条目数
  private defaultTTL = 3600000 // 默认1小时（毫秒）

  // 统计信息
  private hitCount = 0
  private missCount = 0

  /**
   * 初始化数据库
   */
  async init(): Promise<void> {
    if (this.db) return

    return new Promise((resolve, reject) => {
      const request = indexedDB.open(this.dbName, this.version)

      request.onerror = () => reject(request.error)
      request.onsuccess = () => {
        this.db = request.result
        resolve()
      }

      request.onupgradeneeded = (event) => {
        const db = (event.target as IDBOpenDBRequest).result

        // 删除旧的 store（如果存在）
        if (db.objectStoreNames.contains(this.storeName)) {
          db.deleteObjectStore(this.storeName)
        }

        // 创建新的 store
        const objectStore = db.createObjectStore(this.storeName, { keyPath: 'key' })
        objectStore.createIndex('timestamp', 'timestamp', { unique: false })
        objectStore.createIndex('expireTime', 'expireTime', { unique: false })
        objectStore.createIndex('accessCount', 'accessCount', { unique: false })
        objectStore.createIndex('lastAccess', 'lastAccess', { unique: false })
      }
    })
  }

  /**
   * 获取缓存
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  async get<T = any>(key: string): Promise<T | null> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.get(key)

      request.onsuccess = () => {
        const item = request.result as CacheItem<T> | undefined

        if (!item) {
          this.missCount++
          resolve(null)
          return
        }

        // 检查是否过期
        const now = Date.now()
        if (now > item.expireTime) {
          // 过期，删除并返回 null
          objectStore.delete(key)
          this.missCount++
          resolve(null)
          return
        }

        // 更新访问统计
        item.accessCount++
        item.lastAccess = now
        objectStore.put(item)

        this.hitCount++
        resolve(item.value)
      }

      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 设置缓存
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  async set<T = any>(key: string, value: T, ttl?: number): Promise<void> {
    if (!this.db) await this.init()

    // 检查缓存大小，如果超过限制则清理
    await this.evictIfNeeded()

    const now = Date.now()
    const item: CacheItem<T> = {
      key,
      value,
      timestamp: now,
      expireTime: now + (ttl || this.defaultTTL),
      accessCount: 1,
      lastAccess: now
    }

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.put(item)

      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 删除缓存
   */
  async delete(key: string): Promise<void> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.delete(key)

      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 清空所有缓存
   */
  async clear(): Promise<void> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.clear()

      request.onsuccess = () => {
        this.hitCount = 0
        this.missCount = 0
        resolve()
      }
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 清理过期缓存
   */
  async clearExpired(): Promise<number> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.openCursor()

      let deletedCount = 0
      const now = Date.now()

      request.onsuccess = (event) => {
        const cursor = (event.target as IDBRequest).result as IDBCursorWithValue | null

        if (cursor) {
          const item = cursor.value as CacheItem

          if (now > item.expireTime) {
            cursor.delete()
            deletedCount++
          }

          cursor.continue()
        } else {
          resolve(deletedCount)
        }
      }

      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 如果缓存超过限制，使用 LRU 策略淘汰
   */
  private async evictIfNeeded(): Promise<void> {
    const count = await this.count()

    if (count < this.maxItems) return

    // 获取所有项并按访问时间排序
    const items = await this.getAllItems()
    items.sort((a, b) => {
      // 优先淘汰访问次数少且最久未访问的
      // 将毫秒时间戳除以 1e10 归一化，使其与 accessCount 量级相当，再合并打分
      // score 越小 → 越应被淘汰
      const scoreA = a.accessCount * 0.7 + (a.lastAccess / 1e10) * 0.3
      const scoreB = b.accessCount * 0.7 + (b.lastAccess / 1e10) * 0.3
      return scoreA - scoreB
    })

    // 删除最少使用的 10%
    const toDelete = Math.ceil(this.maxItems * 0.1)
    const deletePromises = items.slice(0, toDelete).map((item) => this.delete(item.key))

    await Promise.all(deletePromises)
  }

  /**
   * 获取所有缓存项
   */
  private async getAllItems(): Promise<CacheItem[]> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readonly')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.getAll()

      request.onsuccess = () => resolve(request.result as CacheItem[])
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 获取缓存数量
   */
  async count(): Promise<number> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readonly')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.count()

      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 获取缓存统计
   */
  async getStats(): Promise<CacheStats> {
    const totalItems = await this.count()
    const totalRequests = this.hitCount + this.missCount
    const hitRate = totalRequests > 0 ? (this.hitCount / totalRequests) * 100 : 0

    // 估算总大小（粗略计算）
    const items = await this.getAllItems()
    const totalSize = items.reduce((sum, item) => {
      return sum + JSON.stringify(item.value).length
    }, 0)

    return {
      totalItems,
      hitCount: this.hitCount,
      missCount: this.missCount,
      hitRate: Math.round(hitRate * 100) / 100,
      totalSize
    }
  }

  /**
   * 缓存装饰器
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  cached<T = any>(key: string, ttl?: number) {
    return async (fetchFn: () => Promise<T>): Promise<T> => {
      // 尝试从缓存获取
      const cached = await this.get<T>(key)
      if (cached !== null) {
        return cached
      }

      // 缓存未命中，执行函数
      const result = await fetchFn()

      // 存入缓存
      await this.set(key, result, ttl)

      return result
    }
  }
}

// 导出单例
export const indexedDBCache = new IndexedDBCache()

// 定期清理过期缓存（每10分钟）
setInterval(
  () => {
    indexedDBCache.clearExpired()
  },
  10 * 60 * 1000
)
