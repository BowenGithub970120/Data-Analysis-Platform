/**
 * =============================================================================
 * 在线用户跟踪服务
 * 职责：跟踪用户在线状态、登录时间、最后活跃时间
 * 使用本地 SQLite 数据库存储
 *
 * 高风险修复（🟠）：新增指数退避重连机制
 * - 心跳失败后按 1s → 2s → 4s → 8s → 16s → 30s 间隔重试
 * - 监听 navigator.onLine 事件，网络恢复后立即同步用户状态
 * =============================================================================
 */

import { logger } from '@/utils/logger'
import { logsRequest } from '@/utils/http/logs-client'

export interface OnlineUserData {
  userId: string
  userEmail: string
  userName: string
  ipAddress: string
  userAgent: string
  sessionId: string
}

export class OnlineUserTracker {
  private heartbeatInterval: number | null = null
  private readonly HEARTBEAT_INTERVAL = 60000 // 60秒更新一次
  private currentUserData: OnlineUserData | null = null
  private currentSessionId: string | null = null

  // 重连相关状态
  private retryTimer: number | null = null
  private retryCount = 0
  private readonly MAX_RETRY_DELAY = 30000 // 最大重试间隔 30s
  private readonly BASE_RETRY_DELAY = 1000 // 初始重试间隔 1s
  private readonly MAX_RETRY_COUNT = 10 // 最大重试次数，防止无限重试
  private isOnlineListenerRegistered = false

  /**
   * 记录用户上线
   */
  async trackUserLogin(data: OnlineUserData): Promise<void> {
    if (!data.sessionId) {
      logger.warn('记录用户上线失败：sessionId 为空')
      return
    }
    this.currentUserData = data
    try {
      const now = new Date().toISOString()
      logger.debug('记录用户上线', { email: data.userEmail, sessionId: data.sessionId })

      await logsRequest('POST', '/online-users', {
        user_id: data.userId,
        user_email: data.userEmail,
        user_name: data.userName,
        ip_address: data.ipAddress,
        user_agent: data.userAgent,
        session_id: data.sessionId,
        status: 'online',
        login_time: now,
        last_active_time: now
      })
      logger.debug('用户上线记录成功')
    } catch (error) {
      logger.warn('记录用户上线异常', error)
    }
  }

  /**
   * 更新用户最后活跃时间
   * 失败时触发指数退避重试
   */
  async updateLastActiveTime(sessionId: string): Promise<void> {
    if (!sessionId) {
      logger.warn('更新活跃时间失败：sessionId 为空')
      return
    }
    try {
      const now = new Date().toISOString()
      const encodedSessionId = encodeURIComponent(sessionId)

      const requestBody: Record<string, unknown> = {
        status: 'online',
        last_active_time: now
      }

      if (this.currentUserData) {
        requestBody.user_id = this.currentUserData.userId
        requestBody.user_email = this.currentUserData.userEmail
        requestBody.user_name = this.currentUserData.userName
        requestBody.ip_address = this.currentUserData.ipAddress
        requestBody.user_agent = this.currentUserData.userAgent
      }

      await logsRequest('PUT', `/online-users/${encodedSessionId}`, requestBody)
      // 请求成功，重置重试计数
      this.retryCount = 0
      this._clearRetryTimer()
    } catch (error) {
      // 网络错误，触发指数退避重试
      logger.warn('更新最后活跃时间异常，将重试', error)
      this._scheduleRetry(sessionId)
    }
  }

  /**
   * 指数退避重试调度
   * 按 1s → 2s → 4s → 8s → 16s → 30s（上限）间隔重试
   */
  private _scheduleRetry(sessionId: string): void {
    if (this.retryCount >= this.MAX_RETRY_COUNT) {
      logger.warn(`心跳重连已达最大重试次数（${this.MAX_RETRY_COUNT}），停止重试`)
      return
    }

    this._clearRetryTimer()

    // 指数退避：delay = BASE * 2^retryCount，上限 MAX_RETRY_DELAY
    const delay = Math.min(
      this.BASE_RETRY_DELAY * Math.pow(2, this.retryCount),
      this.MAX_RETRY_DELAY
    )
    this.retryCount++

    logger.debug(`心跳重连调度，第 ${this.retryCount} 次重试，延迟 ${delay}ms`)

    this.retryTimer = window.setTimeout(async () => {
      if (this.currentSessionId === sessionId) {
        await this.updateLastActiveTime(sessionId)
      }
    }, delay)
  }

  /**
   * 清除重试定时器
   */
  private _clearRetryTimer(): void {
    if (this.retryTimer !== null) {
      clearTimeout(this.retryTimer)
      this.retryTimer = null
    }
  }

  /**
   * 注册网络恢复监听器
   * 网络重新连接后立即触发一次心跳，同步用户状态
   */
  private _registerOnlineListener(sessionId: string): void {
    if (this.isOnlineListenerRegistered) return

    const onOnline = () => {
      logger.debug('网络已恢复，立即同步用户状态')
      this.retryCount = 0
      this._clearRetryTimer()
      if (this.currentSessionId === sessionId) {
        this.updateLastActiveTime(sessionId)
      }
    }

    window.addEventListener('online', onOnline)
    this.isOnlineListenerRegistered = true

    // 保存清理函数，停止心跳时一并移除监听器
    this._onlineHandler = onOnline
  }

  private _onlineHandler: (() => void) | null = null

  /**
   * 记录用户下线
   */
  async trackUserLogout(sessionId: string): Promise<void> {
    if (!sessionId) {
      logger.warn('记录用户下线失败：sessionId 为空')
      return
    }
    try {
      logger.debug('记录用户下线', { sessionId })
      const encodedSessionId = encodeURIComponent(sessionId)

      await logsRequest('POST', `/online-users/${encodedSessionId}/offline`, {})
      logger.debug('用户下线记录成功')
    } catch (error) {
      logger.warn('记录用户下线异常', error)
    }
  }

  /**
   * 启动心跳检测（定期更新活跃时间）
   * 同时注册网络恢复监听，实现断线自动重连
   */
  startHeartbeat(sessionId: string): void {
    if (!sessionId) {
      logger.warn('启动心跳失败：sessionId 为空')
      return
    }
    this.stopHeartbeat()
    this.currentSessionId = sessionId
    this.retryCount = 0

    this.heartbeatInterval = window.setInterval(() => {
      this.updateLastActiveTime(sessionId)
    }, this.HEARTBEAT_INTERVAL)

    // 注册网络恢复监听器
    this._registerOnlineListener(sessionId)

    logger.debug('心跳检测已启动', { interval: this.HEARTBEAT_INTERVAL })
  }

  /**
   * 停止心跳检测
   */
  stopHeartbeat(): void {
    if (this.heartbeatInterval !== null) {
      clearInterval(this.heartbeatInterval)
      this.heartbeatInterval = null
    }

    this._clearRetryTimer()
    this.currentSessionId = null
    this.currentUserData = null
    this.retryCount = 0

    // 移除网络监听器
    if (this._onlineHandler) {
      window.removeEventListener('online', this._onlineHandler)
      this._onlineHandler = null
      this.isOnlineListenerRegistered = false
    }

    logger.debug('心跳检测已停止')
  }

  /**
   * 清理离线用户（超过指定时间未活跃）
   */
  async cleanupInactiveUsers(_inactiveMinutes: number = 30): Promise<void> {
    try {
      await logsRequest('DELETE', '/online-users/cleanup')
      logger.debug('离线用户清理完成')
    } catch (error) {
      logger.warn('清理离线用户异常', error)
    }
  }
}

// 导出单例
export const onlineUserTracker = new OnlineUserTracker()
