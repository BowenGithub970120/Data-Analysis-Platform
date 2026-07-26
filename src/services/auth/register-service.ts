/**
 * =============================================================================
 * 注册服务
 * 职责：处理用户注册
 * =============================================================================
 */

import { signUp } from '@/services/auth/auth-service'
import { logger } from '@/utils/logger'
import { ErrorHandler } from '@/utils/error-handler'
import type { RegisterParams, RegisterResult } from '@/types/auth'

export class RegisterService {
  /**
   * 用户注册
   */
  async register(params: RegisterParams): Promise<RegisterResult> {
    try {
      logger.info('开始注册', { email: params.email })

      const { data, error } = await signUp({
        email: params.email,
        password: params.password,
        options: {
          data: {
            user_name: params.userName || params.email.split('@')[0],
            nick_name: params.nickName || params.email.split('@')[0]
          }
        }
      })

      if (error) {
        throw error
      }

      if (!data.user) {
        throw new Error('注册失败：未获取到用户信息')
      }

      logger.info('注册成功', { email: params.email, userId: data.user.id })

      return {
        success: true,
        data: {
          user: data.user,
          session: data.session
        },
        message: '注册成功，请前往登录'
      }
    } catch (error: unknown) {
      const appError = ErrorHandler.handle(error)
      logger.error('注册失败', { email: params.email, error: appError.message })

      return {
        success: false,
        error: appError.message
      }
    }
  }

  /**
   * 验证邮箱格式
   */
  validateEmail(email: string): boolean {
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
    return emailRegex.test(email)
  }

  /**
   * 验证密码强度
   */
  validatePassword(password: string): { valid: boolean; message?: string } {
    if (password.length < 6) {
      return { valid: false, message: '密码长度至少为 6 位' }
    }

    if (password.length > 72) {
      return { valid: false, message: '密码长度不能超过 72 位' }
    }

    return { valid: true }
  }
}

// 导出单例
export const registerService = new RegisterService()
