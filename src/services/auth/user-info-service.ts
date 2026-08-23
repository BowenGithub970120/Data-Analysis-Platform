/**
 * =============================================================================
 * 用户信息服务
 * 职责：获取和管理用户信息
 * =============================================================================
 */

import { supabase } from '@/plugins/supabase'
import {
  getSession as getAuthSession,
  updateUser as authUpdateUser
} from '@/services/auth/auth-service'
import { logger } from '@/utils/logger'
import { ErrorHandler } from '@/utils/error-handler'
import { toSnakeCase } from '@/utils/string'
import type { AppUser } from '@/types/supabase'
import { fetchGetUserInfo } from '@/api/auth'

export class UserInfoService {
  /**
   * 根据 auth_user_id 获取用户信息
   */
  async getUserInfo(authUserId: string): Promise<AppUser> {
    try {
      logger.debug('获取用户信息', { authUserId })

      const { data, error } = await supabase
        .from('app_users')
        .select('*, roles:role_id(role_code, role_name, role_type)')
        .eq('auth_user_id', authUserId)
        .single()

      if (error) {
        throw error
      }

      if (!data) {
        throw new Error('用户信息不存在')
      }

      logger.debug('用户信息获取成功')
      return data as unknown as AppUser
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('获取用户信息失败', { authUserId, error: appError.message })
      throw appError
    }
  }

  /**
   * 获取当前登录用户信息
   */
  async getCurrentUserInfo(): Promise<AppUser | null> {
    try {
      const { data } = await fetchGetUserInfo()
      return (data as unknown as AppUser) || null
    } catch (error) {
      logger.error('获取当前用户信息失败', error)
      return null
    }
  }

  /**
   * 更新当前用户资料
   */
  async updateProfile(params: {
    userName?: string
    nickName?: string
    userPhone?: string
    userGender?: string
    avatar?: string
    oldAvatar?: string
    tags?: string[]
    address?: string
    des?: string
  }): Promise<AppUser> {
    try {
      const {
        data: { session }
      } = await getAuthSession()

      if (!session?.user?.id) {
        throw new Error('未登录')
      }

      // 如果更换了头像，删除旧头像
      if (params.avatar && params.oldAvatar && params.avatar !== params.oldAvatar) {
        try {
          const { deleteAttachment } = await import('@/api/system/common')
          await deleteAttachment(params.oldAvatar)
          logger.info('旧头像已删除', { oldAvatar: params.oldAvatar })
        } catch (error) {
          logger.warn('删除旧头像失败', error)
          // 不影响主流程
        }
      }

      // 允许更新的字段（移除 user_email，邮箱不允许修改）
      const allowedFields = [
        'user_name',
        'nick_name',
        'user_phone',
        'user_gender',
        'avatar',
        'tags',
        'address',
        'des'
      ]
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const updateData: Record<string, any> = {
        updated_at: new Date().toISOString()
      }

      Object.entries(params).forEach(([key, value]) => {
        const snakeKey = toSnakeCase(key)
        if (allowedFields.includes(snakeKey) && value !== undefined) {
          updateData[snakeKey] = value
        }
      })

      const { data, error } = await supabase
        .from('app_users')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .update(updateData as any)
        .eq('auth_user_id', session.user.id)
        .select('*, roles:role_id(role_code, role_name, role_type)')
        .single()

      if (error) {
        throw error
      }

      logger.info('用户资料已更新')
      return data as unknown as AppUser
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('更新用户资料失败', appError.message)
      throw appError
    }
  }

  /**
   * 修改密码
   */
  async updatePassword(newPassword: string): Promise<void> {
    try {
      const { error } = await authUpdateUser({
        password: newPassword
      })

      if (error) {
        throw error
      }

      logger.info('密码已更新')
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      logger.error('修改密码失败', appError.message)
      throw appError
    }
  }
}

// 导出单例
export const userInfoService = new UserInfoService()
