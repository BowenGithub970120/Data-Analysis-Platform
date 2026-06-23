/**
 * 通知本地存储服务
 * 使用 IndexedDB 存储通知数据
 */

interface NotificationItem {
  id: string
  title: string
  content?: string
  time: string
  type: 'notice' | 'message' | 'pending'
  subType?: 'email' | 'message' | 'collection' | 'user' | 'notice'
  avatar?: string
  read: boolean
  createdAt: number
}

class NotificationStorage {
  private dbName = 'art-notifications'
  private storeName = 'notifications'
  private version = 1
  private db: IDBDatabase | null = null

  /**
   * 初始化数据库
   */
  async init(): Promise<void> {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(this.dbName, this.version)

      request.onerror = () => reject(request.error)
      request.onsuccess = () => {
        this.db = request.result
        resolve()
      }

      request.onupgradeneeded = (event) => {
        const db = (event.target as IDBOpenDBRequest).result
        if (!db.objectStoreNames.contains(this.storeName)) {
          const objectStore = db.createObjectStore(this.storeName, { keyPath: 'id' })
          objectStore.createIndex('type', 'type', { unique: false })
          objectStore.createIndex('read', 'read', { unique: false })
          objectStore.createIndex('createdAt', 'createdAt', { unique: false })
        }
      }
    })
  }

  /**
   * 添加通知
   */
  async add(notification: Omit<NotificationItem, 'id' | 'createdAt' | 'read'>): Promise<string> {
    if (!this.db) await this.init()

    const id = `notif_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
    const item: NotificationItem = {
      ...notification,
      id,
      read: false,
      createdAt: Date.now()
    }

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.add(item)

      request.onsuccess = () => resolve(id)
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 获取所有通知
   */
  async getAll(type?: 'notice' | 'message' | 'pending'): Promise<NotificationItem[]> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readonly')
      const objectStore = transaction.objectStore(this.storeName)

      let request: IDBRequest

      if (type) {
        const index = objectStore.index('type')
        request = index.getAll(type)
      } else {
        request = objectStore.getAll()
      }

      request.onsuccess = () => {
        const items = request.result as NotificationItem[]
        // 按创建时间倒序排序
        items.sort((a, b) => b.createdAt - a.createdAt)
        resolve(items)
      }
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 标记为已读
   */
  async markAsRead(id: string): Promise<void> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const getRequest = objectStore.get(id)

      getRequest.onsuccess = () => {
        const item = getRequest.result as NotificationItem
        if (item) {
          item.read = true
          const updateRequest = objectStore.put(item)
          updateRequest.onsuccess = () => resolve()
          updateRequest.onerror = () => reject(updateRequest.error)
        } else {
          resolve()
        }
      }
      getRequest.onerror = () => reject(getRequest.error)
    })
  }

  /**
   * 标记所有为已读
   */
  async markAllAsRead(type?: 'notice' | 'message' | 'pending'): Promise<void> {
    if (!this.db) await this.init()

    const items = await this.getAll(type)
    const promises = items.map((item) => this.markAsRead(item.id))
    await Promise.all(promises)
  }

  /**
   * 删除通知
   */
  async delete(id: string): Promise<void> {
    if (!this.db) await this.init()

    return new Promise((resolve, reject) => {
      const transaction = this.db!.transaction([this.storeName], 'readwrite')
      const objectStore = transaction.objectStore(this.storeName)
      const request = objectStore.delete(id)

      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  }

  /**
   * 清空所有通知
   */
  async clear(type?: 'notice' | 'message' | 'pending'): Promise<void> {
    if (!this.db) await this.init()

    if (type) {
      const items = await this.getAll(type)
      const promises = items.map((item) => this.delete(item.id))
      await Promise.all(promises)
    } else {
      return new Promise((resolve, reject) => {
        const transaction = this.db!.transaction([this.storeName], 'readwrite')
        const objectStore = transaction.objectStore(this.storeName)
        const request = objectStore.clear()

        request.onsuccess = () => resolve()
        request.onerror = () => reject(request.error)
      })
    }
  }

  /**
   * 获取未读数量
   */
  async getUnreadCount(type?: 'notice' | 'message' | 'pending'): Promise<number> {
    const items = await this.getAll(type)
    return items.filter((item) => !item.read).length
  }
}

// 导出单例
export const notificationStorage = new NotificationStorage()
export type { NotificationItem }
