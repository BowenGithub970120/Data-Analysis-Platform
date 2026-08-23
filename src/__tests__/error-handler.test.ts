/**
 * error-handler.ts 测试
 * mock @/utils/logger 防止 debug/error 输出污染
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

const { mockLogger } = vi.hoisted(() => ({
  mockLogger: { debug: vi.fn(), error: vi.fn(), warn: vi.fn(), info: vi.fn() }
}))

vi.mock('@/utils/logger', () => ({
  logger: mockLogger
}))

import { AppError, ErrorHandler, handleErrors } from '@/utils/error-handler'

describe('utils/error-handler', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('AppError', () => {
    it('should create with message only', () => {
      const err = new AppError('test error')
      expect(err.message).toBe('test error')
      expect(err.name).toBe('AppError')
      expect(err.code).toBeUndefined()
      expect(err.statusCode).toBeUndefined()
    })

    it('should create with code and statusCode', () => {
      const err = new AppError('msg', 'E001', 400, { foo: 1 })
      expect(err.code).toBe('E001')
      expect(err.statusCode).toBe(400)
      expect(err.details).toEqual({ foo: 1 })
    })

    it('should be instanceof Error', () => {
      const err = new AppError('x')
      expect(err instanceof Error).toBe(true)
      expect(err instanceof AppError).toBe(true)
    })
  })

  describe('ErrorHandler.handle', () => {
    it('should return AppError as-is', () => {
      const original = new AppError('already', 'E', 1)
      const result = ErrorHandler.handle(original)
      expect(result).toBe(original)
    })

    it('should handle network error (Failed to fetch)', () => {
      const err = { message: 'Failed to fetch' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('网络连接失败，请检查网络设置')
      expect(result.code).toBe('NETWORK_ERROR')
      expect(result.statusCode).toBe(0)
    })

    it('should handle NetworkError', () => {
      const err = { message: 'NetworkError occurred' }
      const result = ErrorHandler.handle(err)
      expect(result.code).toBe('NETWORK_ERROR')
    })

    it('should handle 401 with Invalid API key', () => {
      const err = { status: 401, message: 'Invalid API key', hint: 'check API key' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('Supabase API Key 配置错误，请检查环境变量配置')
      expect(result.code).toBe('SUPABASE_API_KEY_ERROR')
      expect(result.statusCode).toBe(401)
    })

    it('should handle 401 with Invalid login credentials', () => {
      const err = { status: 401, message: 'Invalid login credentials' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('邮箱或密码错误，请检查后重试')
      expect(result.code).toBe('AUTH_CREDENTIALS_ERROR')
    })

    it('should handle 401 with Email not confirmed (falls into auth credentials)', () => {
      const err = { status: 401, message: 'Email not confirmed' }
      const result = ErrorHandler.handle(err)
      // Email not confirmed 和 Invalid login credentials 在同一个 if 块中，
      // 先匹配到 Invalid login credentials 的条件返回统一消息
      expect(result.code).toBe('AUTH_CREDENTIALS_ERROR')
    })

    it('should handle 401 with User not found', () => {
      const err = { status: 401, message: 'User not found' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('用户不存在，请先注册')
      expect(result.code).toBe('USER_NOT_FOUND')
    })

    it('should handle generic 401', () => {
      const err = { status: 401, message: 'unknown auth error' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('认证失败，请重新登录')
      expect(result.code).toBe('AUTH_ERROR')
    })

    it('should handle 403 permission denied', () => {
      const err = { status: 403, message: 'permission denied' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('没有权限执行此操作')
      expect(result.code).toBe('PERMISSION_ERROR')
    })

    it('should handle 403 not authorized message', () => {
      const err = { message: 'not authorized' }
      const result = ErrorHandler.handle(err)
      expect(result.code).toBe('PERMISSION_ERROR')
    })

    it('should handle AbortError (timeout)', () => {
      const err = { name: 'AbortError', message: 'aborted' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('请求超时，请重试')
      expect(result.code).toBe('TIMEOUT_ERROR')
    })

    it('should handle timeout message', () => {
      const err = { message: 'request timeout' }
      const result = ErrorHandler.handle(err)
      expect(result.code).toBe('TIMEOUT_ERROR')
    })

    it('should handle User already registered (email exists)', () => {
      const err = { message: 'User already registered' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('该邮箱已被注册')
      expect(result.code).toBe('EMAIL_EXISTS')
    })

    it('should handle unknown error with message', () => {
      const err = { message: 'something went wrong' }
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('something went wrong')
      expect(result.code).toBe('UNKNOWN_ERROR')
    })

    it('should handle error without message', () => {
      const err = {}
      const result = ErrorHandler.handle(err)
      expect(result.message).toBe('操作失败，请重试')
      expect(result.code).toBe('UNKNOWN_ERROR')
    })

    it('should call logger.debug with original error info', () => {
      const err = { message: 'test', status: 500, code: 'E', hint: 'h', details: 'd' }
      ErrorHandler.handle(err)
      expect(mockLogger.debug).toHaveBeenCalledWith(
        '原始错误信息',
        expect.objectContaining({ message: 'test', status: 500 })
      )
    })
  })

  describe('ErrorHandler.log', () => {
    it('should call handle and then logger.error', () => {
      const err = { message: 'test error' }
      ErrorHandler.log(err, 'TestContext')
      expect(mockLogger.error).toHaveBeenCalledWith(
        expect.stringContaining('[TestContext]'),
        'test error',
        'UNKNOWN_ERROR',
        expect.anything()
      )
    })

    it('should log without context', () => {
      const err = { message: 'no ctx' }
      ErrorHandler.log(err)
      expect(mockLogger.error).toHaveBeenCalledWith(
        '',
        'no ctx',
        'UNKNOWN_ERROR',
        expect.anything()
      )
    })
  })

  describe('handleErrors decorator', () => {
    it('should wrap method and catch errors', async () => {
      // 直接调用 handleErrors 函数而非通过装饰器语法（兼容无装饰器编译的环境）
      const descriptor = {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        value: async function (this: any) {
          throw new Error('decorator test')
        }
      } as PropertyDescriptor
      handleErrors({ constructor: { name: 'TestClass' } }, 'riskyMethod', descriptor)
      const wrapped = descriptor.value
      await expect(wrapped()).rejects.toBeInstanceOf(AppError)
    })

    it('should pass through successful calls', async () => {
      const descriptor = {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        value: async function (this: any) {
          return 42
        }
      } as PropertyDescriptor
      handleErrors({ constructor: { name: 'TestClass' } }, 'goodMethod', descriptor)
      const wrapped = descriptor.value
      await expect(wrapped()).resolves.toBe(42)
    })
  })
})
