/**
 * =============================================================================
 * 登录日志服务
 * 职责：记录所有登录尝试（成功、失败、被阻止）
 * 使用本地 SQLite 数据库存储
 * =============================================================================
 */

import { logger } from '@/utils/logger'
import { logsRequest } from '@/utils/http/logs-client'

export type LoginStatus = 'success' | 'failed' | 'blocked'

export interface LoginContext {
  email: string
  ipAddress: string
  userAgent: string
}

export interface LoginLogParams extends LoginContext {
  loginStatus: LoginStatus
  failReason?: string
}

export class LoginLogger {
  /**
   * 记录登录成功
   */
  async logSuccess(email: string, context: LoginContext): Promise<void> {
    await this.log({
      ...context,
      email,
      loginStatus: 'success'
    })
  }

  /**
   * 记录登录失败
   */
  async logFailure(email: string, context: LoginContext, reason: string): Promise<void> {
    await this.log({
      ...context,
      email,
      loginStatus: 'failed',
      failReason: reason
    })
  }

  /**
   * 记录登录被阻止
   */
  async logBlocked(email: string, context: LoginContext, reason: string): Promise<void> {
    await this.log({
      ...context,
      email,
      loginStatus: 'blocked',
      failReason: reason
    })
  }

  /**
   * 记录登录日志（核心方法）
   * ✅ 修复：改用 logsRequest 替代裸 fetch，自动携带 Authorization 头
   */
  private async log(params: LoginLogParams): Promise<void> {
    try {
      logger.debug('记录登录日志', {
        email: params.email,
        status: params.loginStatus,
        ip: params.ipAddress
      })

      await logsRequest('POST', '/api/login-logs', {
        user_email: params.email,
        ip_address: params.ipAddress,
        user_agent: params.userAgent,
        login_status: params.loginStatus,
        fail_reason: params.failReason || null,
        login_time: new Date().toISOString()
      })

      logger.debug('登录日志记录成功')
    } catch (error) {
      logger.warn('登录日志记录失败', error)
      // 不抛出错误，避免影响登录流程
    }
  }
}

// 导出单例
export const loginLogger = new LoginLogger()
