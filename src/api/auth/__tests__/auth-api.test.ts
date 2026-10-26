/**
 * src/api/auth 模块 API 测试
 *
 * 覆盖：auth.ts, security.ts
 *
 * 策略：
 *  - mock @/hooks 的 useSupabase（返回 chainable supabase mock）
 *  - mock @/services/auth/auth-service 的所有 auth 函数
 *  - mock @/utils/http/logs-client 的 logsGet / logsRequest
 *  - mock @/config/app.config 的 appConfig
 *  - 验证请求构造、响应处理、错误映射和守卫逻辑
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock（必须用 vi.hoisted 提升）──
const {
  mockAuthSignIn,
  mockAuthSignUp,
  mockAuthGetUser,
  mockAuthSignOut,
  mockAuthRefreshSession,
  mockAuthResetPassword,
  mockAuthUpdateUser,
  mockGetAccessToken,
  mockLogsGet,
  mockLogsRequest,
  mockSupabaseResult,
  mockFunctionsInvoke,
  mockAuthGetSession,
  mockResponseHandle,
  useSupabaseShared
} = vi.hoisted(() => {
  const mockAuthSignIn = vi.fn()
  const mockAuthSignUp = vi.fn()
  const mockAuthGetUser = vi.fn()
  const mockAuthSignOut = vi.fn()
  const mockAuthRefreshSession = vi.fn()
  const mockAuthResetPassword = vi.fn()
  const mockAuthUpdateUser = vi.fn()
  const mockGetAccessToken = vi.fn()
  const mockLogsGet = vi.fn()
  const mockLogsRequest = vi.fn()

  // 测试可控的 Supabase 查询结果（单测注入 data/error，运行时结构未知 → any，ADR-003 动态边界）
  const mockSupabaseResult: {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    data: any
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    error: any
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    count: any
  } = { data: null, error: null, count: null }
  const mockFunctionsInvoke = vi.fn()
  const mockAuthGetSession = vi.fn()
  const mockResponseHandle = vi.fn()

  // 可控 supabase 桩：同时挂到 @/hooks 与 @/composables（auth.ts/security.ts 实际从
  // @/composables 导入 useSupabase，见 vitest.setup.ts 的循环依赖说明）。
  // 必须在 vi.hoisted 内构建（ES import 求值早于模块体，工厂运行时才不会 TDZ），
  // 且只构建一次并共享同一 supabase 实例，保证 from/functions 断言指向同一批 vi.fn。
  const chain: Record<string, unknown> = {
    select: vi.fn(() => chain),
    insert: vi.fn(() => chain),
    update: vi.fn(() => chain),
    upsert: vi.fn(() => chain),
    delete: vi.fn(() => chain),
    eq: vi.fn(() => chain),
    neq: vi.fn(() => chain),
    ilike: vi.fn(() => chain),
    like: vi.fn(() => chain),
    in: vi.fn(() => chain),
    filter: vi.fn(() => chain),
    order: vi.fn(() => chain),
    range: vi.fn(() => chain),
    single: vi.fn(() => Promise.resolve(mockSupabaseResult)),
    maybeSingle: vi.fn(() => Promise.resolve(mockSupabaseResult)),
    then: vi.fn((resolve: (v: unknown) => unknown) =>
      Promise.resolve(mockSupabaseResult).then(resolve)
    )
  }
  const supabase = {
    from: vi.fn(() => chain),
    rpc: vi.fn(() => chain),
    functions: { invoke: mockFunctionsInvoke },
    auth: { getSession: mockAuthGetSession }
  }
  const useSupabaseShared = () => ({
    supabase,
    keysToSnakeDeep: vi.fn((obj: unknown) => obj),
    responseHandle: mockResponseHandle
  })

  return {
    mockAuthSignIn,
    mockAuthSignUp,
    mockAuthGetUser,
    mockAuthSignOut,
    mockAuthRefreshSession,
    mockAuthResetPassword,
    mockAuthUpdateUser,
    mockGetAccessToken,
    mockLogsGet,
    mockLogsRequest,
    mockSupabaseResult,
    mockFunctionsInvoke,
    mockAuthGetSession,
    mockResponseHandle,
    useSupabaseShared
  }
})

// ── mock @/hooks ──────────────────────────────────────────────────────────────
vi.mock('@/hooks', () => ({
  useSupabase: useSupabaseShared
}))

// ── mock @/composables（与 @/hooks 同一受控桩实例）─────────────────────────────
vi.mock('@/composables', () => ({
  useSupabase: useSupabaseShared
}))

// ── mock auth-service ─────────────────────────────────────────────────────────
vi.mock('@/services/auth/auth-service', () => ({
  signInWithPassword: mockAuthSignIn,
  signUp: mockAuthSignUp,
  getUser: mockAuthGetUser,
  signOut: mockAuthSignOut,
  refreshSession: mockAuthRefreshSession,
  resetPasswordForEmail: mockAuthResetPassword,
  updateUser: mockAuthUpdateUser,
  getAccessToken: mockGetAccessToken
}))

// ── mock logs-client ──────────────────────────────────────────────────────────
vi.mock('@/utils/http/logs-client', () => ({
  logsGet: mockLogsGet,
  logsRequest: mockLogsRequest
}))

// ── mock app.config ───────────────────────────────────────────────────────────
vi.mock('@/config/app.config', () => ({
  appConfig: { isDev: false }
}))

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import {
  isNetworkError,
  getAuthErrorMessage,
  login,
  register,
  fetchGetUserInfo,
  logout,
  refreshSession,
  sendPasswordResetEmail,
  updateCurrentUserProfile,
  updatePassword,
  refreshUserButtonPermissions
} from '../auth'
import {
  fetchLoginLogsList,
  clearLoginLogs,
  addIPWhitelist,
  updateIPWhitelist,
  checkIpAccess,
  fetchPasswordPolicy,
  fetchIpWhitelistConfig
} from '../security'
import { appConfig } from '@/config/app.config'

describe('api/auth 模块', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    // 重置 supabase mock 返回值
    mockSupabaseResult.data = null
    mockSupabaseResult.error = null
    mockSupabaseResult.count = null
    // auth-service 默认返回
    mockAuthSignIn.mockResolvedValue({
      data: { user: { id: 'u1' }, session: { access_token: 't' } },
      error: null
    })
    mockAuthSignUp.mockResolvedValue({ data: { user: { id: 'u1' } }, error: null })
    mockAuthGetUser.mockResolvedValue({
      data: { user: { id: 'u1', email: 'test@test.com' } },
      error: null
    })
    mockAuthSignOut.mockResolvedValue({ error: null })
    mockAuthRefreshSession.mockResolvedValue({ data: { session: null }, error: null })
    mockAuthResetPassword.mockResolvedValue({ error: null })
    mockAuthUpdateUser.mockResolvedValue({ data: { user: { id: 'u1' } }, error: null })
    mockGetAccessToken.mockResolvedValue('test-token')
    // logs-client 默认返回
    mockLogsGet.mockResolvedValue({ records: [], total: 0, current: 1, size: 20 })
    mockLogsRequest.mockResolvedValue({})
    // supabase functions
    mockFunctionsInvoke.mockResolvedValue({ data: { allowed: true, ip: '1.2.3.4' }, error: null })
    mockAuthGetSession.mockResolvedValue({ data: { session: null }, error: null })
    // responseHandle 默认返回
    mockResponseHandle.mockResolvedValue({ data: null, error: null })
  })

  // ── 纯函数 ──────────────────────────────────────────────────────────────────
  describe('isNetworkError', () => {
    it('识别 "Failed to fetch" 为网络错误', () => {
      expect(isNetworkError(new Error('Failed to fetch'))).toBe(true)
    })

    it('识别 AbortError 为网络错误', () => {
      const err = new Error('aborted')
      err.name = 'AbortError'
      expect(isNetworkError(err)).toBe(true)
    })

    it('非网络错误返回 false', () => {
      expect(isNetworkError(new Error('Invalid login credentials'))).toBe(false)
    })

    it('null/undefined 返回 false', () => {
      expect(isNetworkError(null)).toBe(false)
      expect(isNetworkError(undefined)).toBe(false)
    })
  })

  describe('getAuthErrorMessage', () => {
    it('网络错误返回友好提示', () => {
      expect(getAuthErrorMessage(new Error('Failed to fetch'))).toBe(
        '网络连接失败，请检查网络后重试'
      )
    })

    it('Invalid login credentials 映射为中文', () => {
      expect(getAuthErrorMessage(new Error('Invalid login credentials'))).toBe('邮箱或密码错误')
    })

    it('Email not confirmed 映射为中文', () => {
      expect(getAuthErrorMessage(new Error('Email not confirmed'))).toBe(
        '邮箱尚未验证，请查收验证邮件'
      )
    })

    it('未知错误返回原始 message', () => {
      expect(getAuthErrorMessage(new Error('Some unknown error'))).toBe('Some unknown error')
    })

    it('非 Error 对象返回默认消息', () => {
      expect(getAuthErrorMessage('string error')).toBe('登录失败，请稍后重试')
    })
  })

  // ── auth.ts ─────────────────────────────────────────────────────────────────
  describe('auth.ts - login', () => {
    it('成功登录返回 data', async () => {
      const result = await login({ email: 'test@test.com', password: 'pass' })
      expect(mockAuthSignIn).toHaveBeenCalledWith({ email: 'test@test.com', password: 'pass' })
      expect(result.user).toEqual({ id: 'u1' })
    })

    it('authSignIn 返回 error 时抛出原始错误', async () => {
      mockAuthSignIn.mockResolvedValueOnce({
        data: null,
        error: new Error('Invalid login credentials')
      })
      await expect(login({ email: 't@t.com', password: 'p' })).rejects.toThrow(
        'Invalid login credentials'
      )
    })

    it('网络错误时抛出带 isNetworkError 标记的 Error', async () => {
      mockAuthSignIn.mockRejectedValueOnce(new Error('Failed to fetch'))
      try {
        await login({ email: 't@t.com', password: 'p' })
        expect.fail('should throw')
      } catch (err) {
        expect((err as Error).message).toBe('网络连接失败，请检查网络后重试')
        expect((err as { isNetworkError?: boolean }).isNetworkError).toBe(true)
      }
    })
  })

  describe('auth.ts - register', () => {
    it('成功注册返回 data', async () => {
      const result = await register({ email: 't@t.com', password: 'p', userName: 'Test' })
      expect(mockAuthSignUp).toHaveBeenCalledWith({
        email: 't@t.com',
        password: 'p',
        options: { data: { user_name: 'Test' } }
      })
      expect(result.user).toEqual({ id: 'u1' })
    })

    it('无 userName 时从 email 提取', async () => {
      await register({ email: 'john@doe.com', password: 'p' })
      const call = mockAuthSignUp.mock.calls[0][0]
      expect(call.options.data.user_name).toBe('john')
    })

    it('authSignUp 返回 error 时抛出', async () => {
      mockAuthSignUp.mockResolvedValueOnce({
        data: null,
        error: new Error('User already registered')
      })
      await expect(register({ email: 't@t.com', password: 'p' })).rejects.toThrow(
        'User already registered'
      )
    })
  })

  describe('auth.ts - fetchGetUserInfo', () => {
    it('用户未登录时返回 { data: null }', async () => {
      mockAuthGetUser.mockResolvedValueOnce({ data: { user: null }, error: null })
      const result = await fetchGetUserInfo()
      expect(result.data).toBeNull()
    })

    it('authGetUser 返回 error 时抛出', async () => {
      mockAuthGetUser.mockResolvedValueOnce({ data: {}, error: new Error('token expired') })
      await expect(fetchGetUserInfo()).rejects.toThrow('token expired')
    })

    it('成功时合并 auth user 和 app_users 数据', async () => {
      mockSupabaseResult.data = { user_name: 'TestUser', role_id: 'r1' }
      const result = await fetchGetUserInfo()
      expect(result.data).toMatchObject({
        id: 'u1',
        email: 'test@test.com',
        user_name: 'TestUser',
        auth_user_id: 'u1'
      })
    })
  })

  describe('auth.ts - logout', () => {
    it('调用 authSignOut', async () => {
      await logout()
      expect(mockAuthSignOut).toHaveBeenCalled()
    })

    it('authSignOut 返回 error 时抛出', async () => {
      mockAuthSignOut.mockResolvedValueOnce({ error: new Error('logout failed') })
      await expect(logout()).rejects.toThrow('logout failed')
    })
  })

  describe('auth.ts - refreshSession', () => {
    it('成功刷新返回 data', async () => {
      mockAuthRefreshSession.mockResolvedValueOnce({
        data: { session: { access_token: 'new' } },
        error: null
      })
      const result = await refreshSession()
      expect(result!.session).toEqual({ access_token: 'new' })
    })

    it('网络错误时静默返回 null', async () => {
      mockAuthRefreshSession.mockRejectedValueOnce(new Error('Failed to fetch'))
      const result = await refreshSession()
      expect(result).toBeNull()
    })

    it('非网络错误时抛出', async () => {
      mockAuthRefreshSession.mockResolvedValueOnce({
        data: null,
        error: new Error('invalid grant')
      })
      await expect(refreshSession()).rejects.toThrow('invalid grant')
    })
  })

  describe('auth.ts - sendPasswordResetEmail', () => {
    it('调用 authResetPassword', async () => {
      await sendPasswordResetEmail('test@test.com')
      expect(mockAuthResetPassword).toHaveBeenCalledWith('test@test.com', {
        redirectTo: expect.stringContaining('/auth/reset-password')
      })
    })

    it('返回 error 时抛出', async () => {
      mockAuthResetPassword.mockResolvedValueOnce({ error: new Error('rate limit') })
      await expect(sendPasswordResetEmail('t@t.com')).rejects.toThrow('rate limit')
    })
  })

  describe('auth.ts - updateCurrentUserProfile', () => {
    it('用户未登录时返回错误', async () => {
      mockAuthGetUser.mockResolvedValueOnce({ data: { user: null }, error: null })
      const result = await updateCurrentUserProfile({ userName: 'Test' })
      expect(result.error).toBeTruthy()
      expect(result.error?.message).toBe('用户未登录')
    })

    it('成功更新返回 { error: null }', async () => {
      mockSupabaseResult.error = null
      const result = await updateCurrentUserProfile({ userName: 'NewName', nickName: 'Nick' })
      expect(result.error).toBeNull()
    })

    it('supabase 返回 error 时返回错误', async () => {
      mockSupabaseResult.error = { message: 'RLS blocked' }
      const result = await updateCurrentUserProfile({ userName: 'NewName' })
      expect(result.error).toBeTruthy()
    })
  })

  describe('auth.ts - updatePassword', () => {
    it('调用 authUpdateUser', async () => {
      const result = await updatePassword('newPass123')
      expect(mockAuthUpdateUser).toHaveBeenCalledWith({ password: 'newPass123' })
      expect(result.user).toEqual({ id: 'u1' })
    })

    it('返回 error 时抛出', async () => {
      mockAuthUpdateUser.mockResolvedValueOnce({ data: null, error: new Error('weak password') })
      await expect(updatePassword('123')).rejects.toThrow('weak password')
    })
  })

  describe('auth.ts - refreshUserButtonPermissions', () => {
    it('未登录（无 session）时返回错误', async () => {
      mockAuthGetSession.mockResolvedValueOnce({ data: { session: null }, error: null })
      const result = await refreshUserButtonPermissions()
      expect(result.data).toBeNull()
      expect(result.error?.message).toContain('未登录')
    })

    it('有 session 时调用 fetch /api/v1/iam/auth/refresh-perms', async () => {
      mockAuthGetSession.mockResolvedValueOnce({
        data: { session: { access_token: 'token123' } },
        error: null
      })
      const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
        ok: true,
        json: async () => ({ success: true })
      } as Response)
      const result = await refreshUserButtonPermissions()
      expect(fetchSpy).toHaveBeenCalledWith(
        expect.stringContaining('/api/v1/iam/auth/refresh-perms'),
        expect.objectContaining({
          method: 'POST',
          headers: expect.objectContaining({
            Authorization: 'Bearer token123'
          })
        })
      )
      expect(result.data).toEqual({ success: true })
      fetchSpy.mockRestore()
    })

    it('fetch 返回非 ok 时返回错误', async () => {
      mockAuthGetSession.mockResolvedValueOnce({
        data: { session: { access_token: 't' } },
        error: null
      })
      const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce({
        ok: false,
        status: 403,
        text: async () => 'Forbidden'
      } as Response)
      const result = await refreshUserButtonPermissions()
      expect(result.error?.message).toContain('403')
      fetchSpy.mockRestore()
    })
  })

  // ── security.ts ─────────────────────────────────────────────────────────────
  describe('security.ts - fetchLoginLogsList', () => {
    it('调用 logsGet /login-logs', async () => {
      mockLogsGet.mockResolvedValueOnce({ records: [{ id: 'l1' }], total: 1, current: 1, size: 20 })
      const result = await fetchLoginLogsList({ user_email: 'admin@test.com' })
      expect(mockLogsGet).toHaveBeenCalledWith(
        '/login-logs',
        expect.objectContaining({
          user_email: 'admin@test.com'
        })
      )
      expect(result.records).toHaveLength(1)
    })

    it('异常时返回空记录', async () => {
      mockLogsGet.mockRejectedValueOnce(new Error('network'))
      const result = await fetchLoginLogsList()
      expect(result.records).toEqual([])
      expect(result.total).toBe(0)
    })
  })

  describe('security.ts - clearLoginLogs', () => {
    it('调用 logsRequest DELETE /login-logs', async () => {
      await clearLoginLogs()
      expect(mockLogsRequest).toHaveBeenCalledWith('DELETE', '/login-logs')
    })
  })

  describe('security.ts - addIPWhitelist', () => {
    it('调用 supabase.from insert', async () => {
      mockSupabaseResult.data = { id: 'ip1', ip_address: '1.2.3.4' }
      const result = await addIPWhitelist({ ip_address: '1.2.3.4', description: 'office' })
      expect(result).toMatchObject({ id: 'ip1', ip_address: '1.2.3.4' })
    })

    it('supabase 返回 error 时抛出', async () => {
      mockSupabaseResult.error = { message: 'duplicate' }
      await expect(addIPWhitelist({ ip_address: '1.2.3.4' })).rejects.toBeTruthy()
    })
  })

  describe('security.ts - updateIPWhitelist', () => {
    it('调用 supabase.from update', async () => {
      mockSupabaseResult.data = { id: 'ip1', ip_address: '5.6.7.8' }
      const result = await updateIPWhitelist('ip1', { ip_address: '5.6.7.8' })
      expect(result.ip_address).toBe('5.6.7.8')
    })
  })

  describe('security.ts - checkIpAccess', () => {
    it('开发环境直接返回 allowed', async () => {
      vi.mocked(appConfig).isDev = true
      const result = await checkIpAccess('1.2.3.4')
      expect(result.allowed).toBe(true)
      vi.mocked(appConfig).isDev = false
    })

    it('生产环境调用 supabase.functions.invoke', async () => {
      const result = await checkIpAccess('1.2.3.4')
      expect(mockGetAccessToken).toHaveBeenCalled()
      expect(mockFunctionsInvoke).toHaveBeenCalledWith(
        'check-ip-access',
        expect.objectContaining({ body: { ip: '1.2.3.4' } })
      )
      expect(result.allowed).toBe(true)
    })

    it('生产环境异常时 fail-closed 返回 false', async () => {
      mockFunctionsInvoke.mockResolvedValueOnce({ data: null, error: new Error('invoke failed') })
      const result = await checkIpAccess('1.2.3.4')
      expect(result.allowed).toBe(false)
    })
  })

  describe('security.ts - fetchPasswordPolicy', () => {
    it('supabase 无数据时返回默认策略', async () => {
      mockSupabaseResult.data = null
      mockSupabaseResult.error = null
      const result = await fetchPasswordPolicy()
      expect(result.minLength).toBe(6)
      expect(result.requireUppercase).toBe(false)
      expect(result.maxLoginAttempts).toBe(5)
    })

    it('supabase 有数据时返回配置策略', async () => {
      mockSupabaseResult.data = {
        config_value: {
          minLength: 12,
          requireUppercase: true,
          requireLowercase: true,
          requireNumber: true,
          requireSpecialChar: true,
          maxLoginAttempts: 3,
          lockoutDuration: 60
        }
      }
      mockSupabaseResult.error = null
      const result = await fetchPasswordPolicy()
      expect(result.minLength).toBe(12)
      expect(result.requireUppercase).toBe(true)
    })
  })

  describe('security.ts - fetchIpWhitelistConfig', () => {
    it('supabase 无数据时返回默认 { enabled: false }', async () => {
      mockSupabaseResult.data = null
      mockSupabaseResult.error = null
      const result = await fetchIpWhitelistConfig()
      expect(result.enabled).toBe(false)
    })

    it('supabase 有数据时返回配置', async () => {
      mockSupabaseResult.data = { config_value: { enabled: true } }
      mockSupabaseResult.error = null
      const result = await fetchIpWhitelistConfig()
      expect(result.enabled).toBe(true)
    })
  })
})
