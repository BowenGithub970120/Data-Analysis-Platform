/**
 * src/api/system 模块 API 测试
 *
 * 覆盖：system-manage-roles, monitor-dashboard, llm-settings,
 *      crawler-core, mooket-auth, code-generator, gateway, common,
 *      cattle-global-ddd, cattle-global-scripts, monitor,
 *      system-manage-permissions, system-manage-users, system-manage-menus
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *  - mock @/utils/http/auth-fetch 的 authFetch，返回 mock Response
 *  - mock @/utils/http/logs-client 的 logsGet / logsRequest（monitor.ts 用）
 *  - mock @/api/market/global-balance 的 getBalanceSheetStatus（cattle-global-scripts 用）
 *  - mock @/hooks 的 useSupabase（Supabase 相关模块用）
 *  - 验证请求构造（method + path + params + body）和响应处理
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock（必须用 vi.hoisted 提升）──
const {
  mockClient,
  mockAuthFetch,
  mockLogsGet,
  mockLogsRequest,
  mockGetBalanceSheetStatus,
  mockResponseHandle,
  buildUseSupabaseStub
} = vi.hoisted(() => ({
  mockClient: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
    delete: vi.fn(), // llm-settings 使用 api.delete（非 api.del）
    req: vi.fn()
  },
  mockAuthFetch: vi.fn(),
  mockLogsGet: vi.fn(),
  mockLogsRequest: vi.fn(),
  mockGetBalanceSheetStatus: vi.fn(),
  // Supabase useSupabase().responseHandle 的共享 mock（默认返回空，单测可覆盖）
  mockResponseHandle: vi.fn(async () => ({ data: [], error: null, total: 0 })),
  // 可控 supabase 桩工厂：@/hooks 与 @/composables 各调用一次（system-manage-permissions
  // 实际从 @/composables 导入 useSupabase，断言经由共享的 mockResponseHandle 控制）
  buildUseSupabaseStub: () => {
    const mockResult = { data: null, error: null, count: null }
    const chain: Record<string, unknown> = {
      select: vi.fn(() => chain),
      insert: vi.fn(() => chain),
      update: vi.fn(() => chain),
      delete: vi.fn(() => chain),
      upsert: vi.fn(() => chain),
      eq: vi.fn(() => chain),
      neq: vi.fn(() => chain),
      ilike: vi.fn(() => chain),
      like: vi.fn(() => chain),
      in: vi.fn(() => chain),
      filter: vi.fn(() => chain),
      order: vi.fn(() => chain),
      range: vi.fn(() => chain),
      single: vi.fn(() => Promise.resolve(mockResult)),
      maybeSingle: vi.fn(() => Promise.resolve(mockResult)),
      then: vi.fn((resolve: (v: unknown) => unknown) => Promise.resolve(mockResult).then(resolve))
    }
    const supabase = {
      from: vi.fn(() => chain),
      rpc: vi.fn(() => chain),
      functions: { invoke: vi.fn(() => Promise.resolve({ data: null, error: null })) }
    }
    return () => ({
      supabase,
      keysToSnakeDeep: vi.fn((obj: unknown) => obj),
      responseHandle: mockResponseHandle
    })
  }
}))

vi.mock('@/utils/http/api-base', () => ({
  createApi: vi.fn(() => mockClient),
  createRawApi: vi.fn(() => mockClient)
}))

// ── mock authFetch ─────────────────────────────────────────────────────────────
function makeResponse(body: unknown, init: { ok?: boolean; status?: number } = {}) {
  const ok = init.ok ?? true
  const status = init.status ?? 200
  return {
    ok,
    status,
    headers: {
      get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null)
    },
    json: async () => body,
    text: async () => (typeof body === 'string' ? body : JSON.stringify(body))
  } as unknown as Response
}

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

// ── mock logs-client ──────────────────────────────────────────────────────────
vi.mock('@/utils/http/logs-client', () => ({
  logsGet: mockLogsGet,
  logsRequest: mockLogsRequest
}))

// ── mock @/api/market/global-balance ──────────────────────────────────────────
vi.mock('@/api/market/global-balance', () => ({
  getBalanceSheetStatus: mockGetBalanceSheetStatus
}))

// ── mock @/hooks（useSupabase）──────────────────────────────────────────────────
vi.mock('@/hooks', () => ({
  useSupabase: buildUseSupabaseStub()
}))

// system-manage-permissions.ts 实际从 @/composables 导入 useSupabase（非 @/hooks），
// 挂同一受控桩（断言经由共享的 mockResponseHandle 控制）。
vi.mock('@/composables', () => ({
  useSupabase: buildUseSupabaseStub()
}))

// ── mock 其他依赖 ──────────────────────────────────────────────────────────────
vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), error: vi.fn(), warning: vi.fn() }
}))
vi.mock('@/utils/logger', () => ({
  logger: { error: vi.fn(), warn: vi.fn(), info: vi.fn() }
}))
vi.mock('@/utils/error', () => ({
  getErrorMessage: vi.fn((e: unknown) => (e as { message?: string })?.message || 'error')
}))
vi.mock('@/logic/authEventManager', () => ({
  authEventBus: { emit: vi.fn() }
}))
vi.mock('@/services/auth/auth-service', () => ({
  getAccessToken: vi.fn(),
  signUp: vi.fn(),
  getUser: vi.fn()
}))
vi.mock('@/router/modules', () => ({ routeModules: [] }))
vi.mock('@/config/modules/button-permissions', () => ({
  getUnifiedButtonPermissionRoleMap: vi.fn(() => new Map()),
  getAllUnifiedButtonPermissionKeys: vi.fn(() => [])
}))

// ── 导入被测模块 ──────────────────────────────────────────────────────────────

import {
  fetchAllPermissions,
  fetchPermissionsByMenu,
  type PermissionItem
} from '../system-manage-permissions'
import { deleteUser } from '../system-manage-users'
import { deleteMenu, getRoleButtonPermissions } from '../system-manage-menus'

// 导入 auth-service mock 以便设置返回值
import { signUp as authSignUp, getAccessToken } from '@/services/auth/auth-service'

describe('api/system 模块', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockClient.get.mockResolvedValue({})
    mockClient.post.mockResolvedValue({})
    mockClient.put.mockResolvedValue({})
    mockClient.del.mockResolvedValue(undefined)
    mockClient.delete.mockResolvedValue(undefined)
    mockClient.req.mockResolvedValue({})
    mockAuthFetch.mockResolvedValue(makeResponse({}))
    mockLogsGet.mockResolvedValue({ records: [], total: 0, current: 1, size: 20 })
    mockLogsRequest.mockResolvedValue({})
    mockGetBalanceSheetStatus.mockResolvedValue({})
    vi.mocked(authSignUp).mockResolvedValue({
      data: { user: { id: 'test-auth-id' } },
      error: null
    } as never)
    vi.mocked(getAccessToken).mockResolvedValue('test-token')
  })

  describe('system-manage-permissions', () => {
    it('fetchAllPermissions 在 Supabase 为空时回退到后端 IAM API', async () => {
      // Supabase attempts return empty (responseHandle mock returns { data: [] })
      // Falls through to iamReq. NOTE: system-manage-permissions uses createApi
      // ('/api/v1/iam'), whose req() auto-unwraps result.data via parseResponse —
      // so at runtime iamReq returns the array itself, NOT { data: [...] }.
      mockClient.req.mockResolvedValueOnce([
        {
          code: 'iam:role:add',
          name: 'Add Role',
          domain: 'iam',
          resource: 'role',
          action: 'add',
          method: 'POST',
          path: '/roles'
        }
      ])
      const result = await fetchAllPermissions()
      expect(mockClient.req).toHaveBeenCalledWith('/permissions/list')
      expect(result.data).toHaveLength(1)
      expect(result.data[0].code).toBe('iam:role:add')
    })

    it('fetchAllPermissions 所有数据源为空时返回空数组', async () => {
      mockClient.req.mockRejectedValueOnce(new Error('network'))
      const result = await fetchAllPermissions()
      expect(result.data).toEqual([])
    })

    it('fetchAllPermissions 在 Supabase iam_permissions 有值时直接返回，不回退 IAM', async () => {
      // Supabase 返回一条权限 → 数据源优先级 1 命中，应直接返回，
      // 且不应调用后端 IAM（/api/v1/iam/permissions/list）。
      const row: PermissionItem = {
        code: 'iam:role:add',
        name: 'Add Role',
        domain: 'iam',
        resource: 'role',
        action: 'add',
        method: 'POST',
        path: '/roles'
      }
      mockResponseHandle.mockResolvedValueOnce({
        data: [row],
        error: null,
        total: 1
      } as unknown as Awaited<ReturnType<typeof mockResponseHandle>>)
      const result = await fetchAllPermissions()
      expect(result.data).toHaveLength(1)
      expect(result.data[0].code).toBe('iam:role:add')
      // 关键断言：Supabase 有值时不回退到后端 IAM
      expect(mockClient.req).not.toHaveBeenCalledWith('/permissions/list')
    })

    it('fetchPermissionsByMenu 调用 Supabase like 查询', async () => {
      const result = await fetchPermissionsByMenu('/system/users')
      expect(result.data).toEqual([])
    })
  })

  // ── system-manage-users.ts (guard clauses) ────────────────────────────────
  describe('system-manage-users', () => {
    it('deleteUser 缺少 id 时抛错', async () => {
      await expect(deleteUser({ id: '' } as never)).rejects.toThrow('用户 ID 不能为空')
    })

    it('deleteUser 有 id 时调用 supabase.from delete', async () => {
      const result = await deleteUser({ id: 'u1', authUserId: 'a1' } as never)
      // supabase mock 返回 { error: null }，删除成功
      expect(result.data).toEqual({ id: 'u1' })
    })
  })

  // ── system-manage-menus.ts (guard clauses) ────────────────────────────────
  describe('system-manage-menus', () => {
    it('getRoleButtonPermissions 缺少 roleId 时返回空数组', async () => {
      const result = await getRoleButtonPermissions({ roleId: '' })
      expect(result.data).toEqual([])
    })

    it('getRoleButtonPermissions 有 roleId 时调用 Supabase 查询', async () => {
      const result = await getRoleButtonPermissions({ roleId: 'r1' })
      expect(result).toBeDefined()
    })

    it('deleteMenu 空数组时抛错', async () => {
      await expect(deleteMenu({ ids: [] })).rejects.toThrow('未找到要删除的菜单 ID')
    })

    it('deleteMenu 有 id 时调用 Supabase delete', async () => {
      const result = await deleteMenu({ ids: ['m1', 'm2'] })
      expect(result).toBeDefined()
    })
  })
})
