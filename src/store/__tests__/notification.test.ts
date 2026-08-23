/**
 * notification Store 行为测试
 *
 * 覆盖：初始 state、getters、所有 actions（mock IndexedDB 层）
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

// Mock notificationStorage
const mockAdd = vi.fn()
const mockGetAll = vi.fn()
const mockMarkAsRead = vi.fn()
const mockMarkAllAsRead = vi.fn()
const mockDelete = vi.fn()
const mockClear = vi.fn()
const mockGetUnreadCount = vi.fn()
const mockInit = vi.fn()

vi.mock('@/utils/storage/notification-storage', () => ({
  notificationStorage: {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    init: (...args: any[]) => mockInit(...args),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    add: (...args: any[]) => mockAdd(...args),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    getAll: (...args: any[]) => mockGetAll(...args),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    markAsRead: (...args: any[]) => mockMarkAsRead(...args),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    markAllAsRead: (...args: any[]) => mockMarkAllAsRead(...args),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    delete: (...args: any[]) => mockDelete(...args),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    clear: (...args: any[]) => mockClear(...args),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    getUnreadCount: (...args: any[]) => mockGetUnreadCount(...args)
  }
}))

import { useNotificationStore } from '@/store/modules/notification'

describe('useNotificationStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  describe('初始 state', () => {
    it('所有未读计数默认为 0', () => {
      const store = useNotificationStore()
      expect(store.unreadNoticeCount).toBe(0)
      expect(store.unreadMessageCount).toBe(0)
      expect(store.unreadPendingCount).toBe(0)
      expect(store.totalUnreadCount).toBe(0)
    })

    it('loading 默认为 false', () => {
      const store = useNotificationStore()
      expect(store.loading).toBe(false)
    })
  })

  describe('getters', () => {
    it('hasUnread: totalUnreadCount = 0 时应返回 false', () => {
      const store = useNotificationStore()
      expect(store.hasUnread).toBe(false)
    })

    it('hasUnread: totalUnreadCount > 0 时应返回 true', () => {
      const store = useNotificationStore()
      store.totalUnreadCount = 5
      expect(store.hasUnread).toBe(true)
    })
  })

  describe('refreshUnreadCount', () => {
    it('成功时应更新各未读计数', async () => {
      mockGetUnreadCount
        .mockResolvedValueOnce(3) // notice
        .mockResolvedValueOnce(2) // message
        .mockResolvedValueOnce(1) // pending

      const store = useNotificationStore()
      await store.refreshUnreadCount()

      expect(store.unreadNoticeCount).toBe(3)
      expect(store.unreadMessageCount).toBe(2)
      expect(store.unreadPendingCount).toBe(1)
      expect(store.totalUnreadCount).toBe(6)
      expect(store.loading).toBe(false)
    })

    it('应设置 loading 为 true 再 false', async () => {
      mockGetUnreadCount.mockResolvedValue(0)

      const store = useNotificationStore()
      const _loadingChanges: boolean[] = []

      // 捕获 loading 变化
      const promise = store.refreshUnreadCount()
      expect(store.loading).toBe(true)

      await promise
      expect(store.loading).toBe(false)
    })

    it('异常后 loading 应恢复为 false', async () => {
      mockGetUnreadCount.mockRejectedValue(new Error('DB error'))

      const store = useNotificationStore()
      await store.refreshUnreadCount()

      expect(store.loading).toBe(false)
      // 状态应保持原值
      expect(store.totalUnreadCount).toBe(0)
    })
  })

  describe('addNotification', () => {
    it('应调用 storage.add 并刷新未读计数', async () => {
      mockAdd.mockResolvedValue('notif_123')
      mockGetUnreadCount.mockResolvedValue(1)

      const store = useNotificationStore()
      const notification = { title: '新通知', time: '2026-01-01', type: 'notice' as const }

      await store.addNotification(notification)

      expect(mockAdd).toHaveBeenCalledWith(notification)
      expect(mockGetUnreadCount).toHaveBeenCalled()
    })
  })

  describe('markAsRead', () => {
    it('应调用 storage.markAsRead 并刷新', async () => {
      mockGetUnreadCount.mockResolvedValue(0)

      const store = useNotificationStore()
      await store.markAsRead('notif_1')

      expect(mockMarkAsRead).toHaveBeenCalledWith('notif_1')
      expect(mockGetUnreadCount).toHaveBeenCalled()
    })
  })

  describe('markAllAsRead', () => {
    it('应调用 storage.markAllAsRead 并刷新', async () => {
      mockGetUnreadCount.mockResolvedValue(0)

      const store = useNotificationStore()
      await store.markAllAsRead()

      expect(mockMarkAllAsRead).toHaveBeenCalledWith(undefined)
    })

    it('传入 type 参数时应透传', async () => {
      mockGetUnreadCount.mockResolvedValue(0)

      const store = useNotificationStore()
      await store.markAllAsRead('notice')

      expect(mockMarkAllAsRead).toHaveBeenCalledWith('notice')
    })
  })

  describe('deleteNotification', () => {
    it('应调用 storage.delete 并刷新', async () => {
      mockGetUnreadCount.mockResolvedValue(0)

      const store = useNotificationStore()
      await store.deleteNotification('notif_1')

      expect(mockDelete).toHaveBeenCalledWith('notif_1')
      expect(mockGetUnreadCount).toHaveBeenCalled()
    })
  })

  describe('clearNotifications', () => {
    it('应调用 storage.clear 并刷新', async () => {
      mockGetUnreadCount.mockResolvedValue(0)

      const store = useNotificationStore()
      await store.clearNotifications()

      expect(mockClear).toHaveBeenCalledWith(undefined)
    })

    it('传入 type 参数时应透传', async () => {
      mockGetUnreadCount.mockResolvedValue(0)

      const store = useNotificationStore()
      await store.clearNotifications('message')

      expect(mockClear).toHaveBeenCalledWith('message')
    })
  })
})
