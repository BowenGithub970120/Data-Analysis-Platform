/**
 * 通知状态管理
 */
import { defineStore } from 'pinia'
import { notificationStorage, type NotificationItem } from '@/utils/storage/notification-storage'

interface NotificationState {
  /** 未读通知数量 */
  unreadNoticeCount: number
  /** 未读消息数量 */
  unreadMessageCount: number
  /** 未读待办数量 */
  unreadPendingCount: number
  /** 总未读数量 */
  totalUnreadCount: number
  /** 是否正在加载 */
  loading: boolean
}

export const useNotificationStore = defineStore('notification', {
  state: (): NotificationState => ({
    unreadNoticeCount: 0,
    unreadMessageCount: 0,
    unreadPendingCount: 0,
    totalUnreadCount: 0,
    loading: false
  }),

  getters: {
    /** 是否有未读消息 */
    hasUnread: (state): boolean => state.totalUnreadCount > 0
  },

  actions: {
    /**
     * 刷新未读数量
     */
    async refreshUnreadCount() {
      try {
        this.loading = true
        const [noticeCount, messageCount, pendingCount] = await Promise.all([
          notificationStorage.getUnreadCount('notice'),
          notificationStorage.getUnreadCount('message'),
          notificationStorage.getUnreadCount('pending')
        ])

        this.unreadNoticeCount = noticeCount
        this.unreadMessageCount = messageCount
        this.unreadPendingCount = pendingCount
        this.totalUnreadCount = noticeCount + messageCount + pendingCount
      } catch (error) {
        console.error('[NotificationStore] 刷新未读数量失败:', error)
      } finally {
        this.loading = false
      }
    },

    /**
     * 添加通知
     */
    async addNotification(notification: Omit<NotificationItem, 'id' | 'createdAt' | 'read'>) {
      try {
        await notificationStorage.add(notification)
        await this.refreshUnreadCount()
      } catch (error) {
        console.error('[NotificationStore] 添加通知失败:', error)
      }
    },

    /**
     * 标记为已读
     */
    async markAsRead(id: string) {
      try {
        await notificationStorage.markAsRead(id)
        await this.refreshUnreadCount()
      } catch (error) {
        console.error('[NotificationStore] 标记已读失败:', error)
      }
    },

    /**
     * 标记所有为已读
     */
    async markAllAsRead(type?: 'notice' | 'message' | 'pending') {
      try {
        await notificationStorage.markAllAsRead(type)
        await this.refreshUnreadCount()
      } catch (error) {
        console.error('[NotificationStore] 标记全部已读失败:', error)
      }
    },

    /**
     * 删除通知
     */
    async deleteNotification(id: string) {
      try {
        await notificationStorage.delete(id)
        await this.refreshUnreadCount()
      } catch (error) {
        console.error('[NotificationStore] 删除通知失败:', error)
      }
    },

    /**
     * 清空通知
     */
    async clearNotifications(type?: 'notice' | 'message' | 'pending') {
      try {
        await notificationStorage.clear(type)
        await this.refreshUnreadCount()
      } catch (error) {
        console.error('[NotificationStore] 清空通知失败:', error)
      }
    }
  }
})
