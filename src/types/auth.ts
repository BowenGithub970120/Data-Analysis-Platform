/**
 * =============================================================================
 * 认证相关类型定义
 * =============================================================================
 */

import type { User, Session } from '@supabase/supabase-js'
import type { AppUser, LoginParams, RegisterParams } from './supabase'

export type { LoginParams, RegisterParams }

/**
 * 登录结果
 */
export interface LoginResult {
  success: boolean
  data?: {
    session: Session
    user: User
    userInfo: AppUser
  }
  error?: string
}

/**
 * 注册结果
 */
export interface RegisterResult {
  success: boolean
  data?: {
    user: User
    session: Session | null
  }
  error?: string
  message?: string
}
