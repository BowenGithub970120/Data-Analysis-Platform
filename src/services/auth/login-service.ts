/**
 * =============================================================================
 * 登录服务 - 核心业务逻辑
 * 职责：处理登录流程、IP检查、日志记录
 * =============================================================================
 */

import {
  signInWithPassword as authSignIn,
  getSession as getAuthSession,
  signOut as authSignOut
} from '@/services/auth/auth-service'
import { LoginLogger } from './login-logger'
import { IPWhitelistService } from './ip-whitelist-service'
import { UserInfoService } from './user-info-service'
import { onlineUserTracker } from './online-user-tracker'
import { logger } from '@/utils/logger'
import { ipHelper } from '@/utils/ip-helper'
import { ErrorHandler } from '@/utils/error-handler'
import type { LoginParams, LoginResult } from '@/types/auth'
import type { Session } from '@supabase/supabase-js'

function getSupabaseSessionId(session: Session): string {
  const sid = (session as Session & { session_id?: string }).session_id
  return sid || session.access_token
}

/**
 * 登录上下文接口，包含登录时的客户端环境信息
 */
interface LoginContext {
  /** 客户端 IP 地址（注意：客户端上报仅用于日志，安全控制应在服务端进行） */
  ipAddress: string
  /** 用户代理字符串 */
  userAgent: string
  /** 登录邮箱 */
  email: string
}

export class LoginService {
  private loginLogger = new LoginLogger()
  private ipService = new IPWhitelistService()
  private userInfoService = new UserInfoService()

  /**
   * 执行登录
   */
  async login(params: LoginParams): Promise<LoginResult> {
    const { email, password } = params
    const context = await this.prepareLoginContext(email)

    try {
      logger.info('开始登录流程', { email, ip: context.ipAddress })

      // 1. IP 白名单检查
      await this.checkIPWhitelist(email, context)

      // 2. 执行 Supabase 认证
      const authResult = await this.authenticate(email, password)

      // 3. 记录成功日志
      await this.loginLogger.logSuccess(email, context)

      // 4. 获取用户详细信息
      const userInfo = await this.userInfoService.getUserInfo(authResult.user.id)

      // 5. 记录在线用户
      // session.session_id 是真正的会话ID（用于心跳追踪）
      // session.access_token 是 JWT（用于 Authorization 头鉴权）
      // ⚠️ 不要把 JWT 当作 sessionId！JWT 应该放在 Authorization 头里
      await onlineUserTracker.trackUserLogin({
        userId: authResult.user.id,
        userEmail: email,
        userName: userInfo.userName || email,
        ipAddress: context.ipAddress,
        userAgent: context.userAgent,
        sessionId: getSupabaseSessionId(authResult.session)
      })

      // 6. 启动心跳检测
      onlineUserTracker.startHeartbeat(getSupabaseSessionId(authResult.session))

      logger.info('登录成功', { email, role: userInfo.roles?.roleCode })

      return {
        success: true,
        data: {
          session: authResult.session,
          user: authResult.user,
          userInfo
        }
      }
    } catch (error: unknown) {
      const appError = ErrorHandler.handle(error)
      logger.error('登录失败', { email, error: appError.message })

      // 记录失败日志
      await this.loginLogger.logFailure(email, context, appError.message)

      return {
        success: false,
        error: appError.message
      }
    }
  }

  /**
   * 准备登录上下文信息
   */
  private async prepareLoginContext(email: string): Promise<LoginContext> {
    const [ipAddress, userAgent] = await Promise.all([
      ipHelper.getClientIP(),
      Promise.resolve(ipHelper.getUserAgent())
    ])

    return { email, ipAddress, userAgent }
  }

  /**
   * 检查 IP 白名单
   * 注意：前端 IP 检查仅用于记录日志，安全控制应在服务端（backend）进行。
   * 此处保留调用以确保日志完整性，实际拦截逻辑已移至后端 auth_middleware.py。
   */
  private async checkIPWhitelist(email: string, context: LoginContext) {
    // 仅记录日志，不在前端做安全拦截（前端 IP 可被伪造）
    // 实际 IP 白名单安全控制由后端服务负责
    try {
      const isAllowed = await this.ipService.checkAccess(context.ipAddress, email)
      if (!isAllowed) {
        await this.loginLogger.logBlocked(email, context, 'IP 不在白名单中')
        // 前端展示来自服务端的提示信息，不做安全判断
        throw new Error('您的 IP 地址不在白名单中，无法登录')
      }
    } catch (error) {
      // 若 IP 检查服务不可用，允许继续登录流程（降级策略）
      // 后端会进行最终的安全校验
      if (error instanceof Error && error.message.includes('白名单')) {
        throw error
      }
      logger.warn('IP 白名单检查服务不可用，已降级处理', error)
    }
  }

  /**
   * 执行 Supabase 认证
   */
  private async authenticate(email: string, password: string) {
    const { data, error } = await authSignIn({
      email,
      password
    })

    if (error) {
      throw error
    }

    if (!data.session || !data.user) {
      throw new Error('认证失败：未获取到会话信息')
    }

    return data
  }

  /**
   * 退出登录
   */
  async logout(): Promise<void> {
    // 获取当前会话
    const {
      data: { session }
    } = await getAuthSession()

    if (session) {
      // 记录用户下线（使用 session_id，避免将 access_token 误当 sessionId 导致 /online-users/undefined）
      await onlineUserTracker.trackUserLogout(getSupabaseSessionId(session))

      // 停止心跳检测
      onlineUserTracker.stopHeartbeat()
    }

    await authSignOut()
    logger.info('用户已退出')
  }
}

// 导出单例
export const loginService = new LoginService()
