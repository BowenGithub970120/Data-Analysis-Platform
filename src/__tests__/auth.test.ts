/**
 * auth.ts 测试
 * mock @/hooks 以绕过 useSupabase() 顶层调用
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// mock @/hooks 在导入 auth 之前
vi.mock('@/hooks', () => ({
  useSupabase: () => ({ supabase: null })
}))

import { isNetworkError, getAuthErrorMessage } from '@/api/auth/auth'

describe('api/auth/auth', () => {
  describe('isNetworkError', () => {
    it('should return false for null/undefined', () => {
      expect(isNetworkError(null)).toBe(false)
      expect(isNetworkError(undefined)).toBe(false)
    })

    it('should return false for empty string', () => {
      expect(isNetworkError('')).toBe(false)
    })

    it('should return true for Failed to fetch', () => {
      expect(isNetworkError(new Error('Failed to fetch'))).toBe(true)
      expect(isNetworkError('Failed to fetch')).toBe(true)
    })

    it('should return true for NetworkError', () => {
      expect(isNetworkError(new Error('Some NetworkError here'))).toBe(true)
      expect(isNetworkError('NetworkError')).toBe(true)
    })

    it('should return true for ERR_CONNECTION_CLOSED', () => {
      expect(isNetworkError(new Error('ERR_CONNECTION_CLOSED'))).toBe(true)
    })

    it('should return true for ERR_NETWORK_CHANGED', () => {
      expect(isNetworkError(new Error('ERR_NETWORK_CHANGED'))).toBe(true)
    })

    it('should return true for signal is aborted', () => {
      expect(isNetworkError(new Error('The signal is aborted'))).toBe(true)
    })

    it('should return true for Supabase request timeout', () => {
      expect(isNetworkError(new Error('Supabase request timeout'))).toBe(true)
    })

    it('should return true for AbortError name', () => {
      const err = new Error('aborted')
      err.name = 'AbortError'
      expect(isNetworkError(err)).toBe(true)
    })

    it('should return true for TimeoutError name', () => {
      const err = new Error('timed out')
      err.name = 'TimeoutError'
      expect(isNetworkError(err)).toBe(true)
    })

    it('should return false for non-network errors', () => {
      expect(isNetworkError(new Error('Invalid login credentials'))).toBe(false)
      expect(isNetworkError(new Error('Some random error'))).toBe(false)
    })

    it('should handle string messages', () => {
      expect(isNetworkError('Failed to fetch')).toBe(true)
      expect(isNetworkError('just a string')).toBe(false)
    })
  })

  describe('getAuthErrorMessage', () => {
    it('should return network message for network errors', () => {
      const msg = getAuthErrorMessage(new Error('Failed to fetch'))
      expect(msg).toBe('网络连接失败，请检查网络后重试')
    })

    it('should map Invalid login credentials', () => {
      const msg = getAuthErrorMessage(new Error('Invalid login credentials'))
      expect(msg).toBe('邮箱或密码错误')
    })

    it('should map Email not confirmed', () => {
      const msg = getAuthErrorMessage(new Error('Email not confirmed'))
      expect(msg).toBe('邮箱尚未验证，请查收验证邮件')
    })

    it('should map Too many requests', () => {
      const msg = getAuthErrorMessage(new Error('Too many requests'))
      expect(msg).toBe('请求过于频繁，请稍后重试')
    })

    it('should map User not found', () => {
      const msg = getAuthErrorMessage(new Error('User not found'))
      expect(msg).toBe('用户不存在')
    })

    it('should map Password should be', () => {
      const msg = getAuthErrorMessage(new Error('Password should be at least 6 characters'))
      expect(msg).toBe('密码格式不符合要求')
    })

    it('should return original message for unknown Error', () => {
      const msg = getAuthErrorMessage(new Error('Something else'))
      expect(msg).toBe('Something else')
    })

    it('should return default message for non-Error', () => {
      const msg = getAuthErrorMessage('just a string')
      expect(msg).toBe('登录失败，请稍后重试')
    })

    it('should return default message for null', () => {
      const msg = getAuthErrorMessage(null)
      expect(msg).toBe('登录失败，请稍后重试')
    })
  })
})
