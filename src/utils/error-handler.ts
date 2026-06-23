/**
 * =============================================================================
 * 统一错误处理
 * =============================================================================
 */

import { logger } from './logger'

/**
 * 应用错误类
 */
export class AppError extends Error {
  constructor(
    message: string,
    public code?: string,
    public statusCode?: number,
    public details?: unknown
  ) {
    super(message)
    this.name = 'AppError'
  }
}

/** 从 unknown error 中安全读取属性 */
function getErrProp<T>(error: unknown, key: string): T | undefined {
  if (error && typeof error === 'object') {
    return (error as Record<string, unknown>)[key] as T | undefined
  }
  return undefined
}

/**
 * 错误处理器
 */
export class ErrorHandler {
  /**
   * 处理错误，转换为 AppError
   */
  static handle(error: unknown): AppError {
    // 如果已经是 AppError，直接返回
    if (error instanceof AppError) {
      return error
    }

    const rawMessage = getErrProp<string>(error, 'message')
    // String(error) 只在 error 为 string/number 时有意义；
    // 对 object（如 {}），String({}) = "[object Object]" 是无意义的用户信息，应走 fallback
    const stringFallback =
      typeof error === 'string' || typeof error === 'number' ? String(error) : undefined
    const message = rawMessage || stringFallback
    const status = getErrProp<number>(error, 'status')
    const statusCode = getErrProp<number>(error, 'statusCode')
    const code = getErrProp<string>(error, 'code')
    const hint = getErrProp<string>(error, 'hint')
    const name = getErrProp<string>(error, 'name')

    // 记录原始错误以便调试
    logger.debug('原始错误信息', {
      message,
      status,
      code,
      hint,
      details: getErrProp(error, 'details')
    })

    // 网络错误
    if (message?.includes('Failed to fetch') || message?.includes('NetworkError')) {
      return new AppError('网络连接失败，请检查网络设置', 'NETWORK_ERROR', 0, error)
    }

    // Supabase 认证错误 - 详细处理
    if (status === 401 || statusCode === 401) {
      // API Key 错误
      if (message?.includes('Invalid API key') || hint?.includes('API key')) {
        return new AppError(
          'Supabase API Key 配置错误，请检查环境变量配置',
          'SUPABASE_API_KEY_ERROR',
          401,
          error
        )
      }

      // 登录凭证错误
      if (
        message?.includes('Invalid login credentials') ||
        message?.includes('Email not confirmed')
      ) {
        return new AppError('邮箱或密码错误，请检查后重试', 'AUTH_CREDENTIALS_ERROR', 401, error)
      }

      // 用户不存在
      if (message?.includes('User not found')) {
        return new AppError('用户不存在，请先注册', 'USER_NOT_FOUND', 401, error)
      }

      // 通用认证错误
      return new AppError('认证失败，请重新登录', 'AUTH_ERROR', 401, error)
    }

    // 权限错误
    if (
      status === 403 ||
      message?.includes('permission denied') ||
      message?.includes('not authorized')
    ) {
      return new AppError('没有权限执行此操作', 'PERMISSION_ERROR', 403, error)
    }

    // 超时错误
    if (name === 'AbortError' || message?.includes('timeout')) {
      return new AppError('请求超时，请重试', 'TIMEOUT_ERROR', 408, error)
    }

    // Email 已存在
    if (message?.includes('User already registered')) {
      return new AppError('该邮箱已被注册', 'EMAIL_EXISTS', 400, error)
    }

    // 默认错误
    return new AppError(message || '操作失败，请重试', 'UNKNOWN_ERROR', 500, error)
  }

  /**
   * 记录错误
   */
  static log(error: unknown, context?: string): void {
    const appError = this.handle(error)
    logger.error(context ? `[${context}]` : '', appError.message, appError.code, appError.details)
  }
}

/**
 * 错误处理装饰器
 */
export function handleErrors(target: unknown, propertyKey: string, descriptor: PropertyDescriptor) {
  const originalMethod = descriptor.value

  descriptor.value = async function (this: unknown, ...args: unknown[]) {
    try {
      return await originalMethod.apply(this, args)
    } catch (error) {
      const appError = ErrorHandler.handle(error)
      ErrorHandler.log(
        appError,
        `${(target as Record<string, unknown>).constructor.name}.${propertyKey}`
      )
      throw appError
    }
  }

  return descriptor
}
