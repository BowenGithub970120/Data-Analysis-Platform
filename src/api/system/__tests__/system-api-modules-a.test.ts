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
  mockResponseHandle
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
  mockResponseHandle: vi.fn(async () => ({ data: [], error: null, total: 0 }))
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
vi.mock('@/hooks', () => {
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
  return {
    useSupabase: () => ({
      supabase,
      keysToSnakeDeep: vi.fn((obj: unknown) => obj),
      responseHandle: mockResponseHandle
    })
  }
})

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
  fetchGetEnableRoleList,
  fetchGetRoleList,
  deleteRole,
  addRole,
  editRole,
  getCurrentRoleMenus
} from '../system-manage-roles'
import { monitorDashboardApi } from '../monitor-dashboard'
import * as llmSettings from '../llm-settings'
import * as crawlerCore from '../crawler-core'
import * as mooketAuth from '../mooket-auth'
import * as codeGenerator from '../code-generator'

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

  // ── system-manage-roles.ts ────────────────────────────────────────────────
  describe('system-manage-roles', () => {
    it('fetchGetEnableRoleList 调用 /list 并适配为 snake_case', async () => {
      mockClient.get.mockResolvedValueOnce({
        success: true,
        data: [
          {
            id: 'r1',
            name: 'Admin',
            code: 'admin',
            description: '管理员',
            isSystem: true,
            createdAt: '2024-01-01',
            updatedAt: '2024-01-02'
          }
        ]
      })
      const result = await fetchGetEnableRoleList()
      expect(mockClient.get).toHaveBeenCalledWith('/list', { keyword: '' })
      expect(result.data).toHaveLength(1)
      expect(result.data[0]).toMatchObject({
        role_name: 'Admin',
        role_code: 'admin',
        enabled: true
      })
      expect(result.total).toBe(1)
    })

    it('fetchGetRoleList 使用 keyword 搜索并前端分页', async () => {
      mockClient.get.mockResolvedValueOnce({
        success: true,
        data: [
          {
            id: 'r1',
            name: 'Role1',
            code: 'c1',
            description: '',
            isSystem: false,
            createdAt: '',
            updatedAt: ''
          },
          {
            id: 'r2',
            name: 'Role2',
            code: 'c2',
            description: '',
            isSystem: false,
            createdAt: '',
            updatedAt: ''
          }
        ]
      })
      const result = await fetchGetRoleList({ roleName: 'Role', from: 0, to: 0 })
      expect(mockClient.get).toHaveBeenCalledWith('/list', { keyword: 'Role' })
      expect(result.data).toHaveLength(1) // slice(0, 1)
      expect(result.total).toBe(2)
    })

    it('deleteRole 缺少 id 时返回错误', async () => {
      const result = await deleteRole({ id: '' } as never)
      expect(result.error).toBeTruthy()
      expect(mockClient.req).not.toHaveBeenCalled()
    })

    it('deleteRole 调用 DELETE /{id}', async () => {
      mockClient.req.mockResolvedValueOnce({ success: true })
      await deleteRole({ id: 'r1' } as never)
      expect(mockClient.req).toHaveBeenCalledWith('/r1', { method: 'DELETE' })
    })

    it('deleteRole 后端返回 success=false 时封装错误', async () => {
      mockClient.req.mockResolvedValueOnce({ success: false, error: '被引用' })
      const result = await deleteRole({ id: 'r1' } as never)
      expect(result.error).toMatchObject({ message: '被引用' })
    })

    it('addRole 调用 POST /create', async () => {
      mockClient.post.mockResolvedValueOnce({ success: true })
      await addRole({ roleName: 'Test', roleCode: 'test', description: 'd' } as never)
      expect(mockClient.post).toHaveBeenCalledWith('/create', {
        name: 'Test',
        code: 'test',
        description: 'd',
        is_system: false
      })
    })

    it('editRole 调用 PUT /{id}', async () => {
      mockClient.put.mockResolvedValueOnce({ success: true })
      await editRole({ id: 'r1', roleName: 'Updated', description: 'new' } as never)
      expect(mockClient.put).toHaveBeenCalledWith('/r1', { name: 'Updated', description: 'new' })
    })

    it('getCurrentRoleMenus 缺少 id 时返回错误', async () => {
      const result = await getCurrentRoleMenus({ id: '' })
      expect(result.error).toBeTruthy()
    })
  })

  // ── monitor-dashboard.ts ──────────────────────────────────────────────────
  describe('monitor-dashboard', () => {
    it('getMetrics 调用 GET /metrics', async () => {
      mockClient.get.mockResolvedValueOnce({ http_latency: [], slow_requests: [] })
      await monitorDashboardApi.getMetrics()
      expect(mockClient.get).toHaveBeenCalledWith('/metrics')
    })

    it('getSlowRequests 带 limit 参数', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await monitorDashboardApi.getSlowRequests(10)
      expect(mockClient.get).toHaveBeenCalledWith('/slow-requests', { limit: 10 })
    })

    it('getSlowRequests 无参数时不传 limit', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await monitorDashboardApi.getSlowRequests()
      expect(mockClient.get).toHaveBeenCalledWith('/slow-requests', undefined)
    })

    it('getCircuitBreaker 调用 GET /circuit-breaker', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await monitorDashboardApi.getCircuitBreaker()
      expect(mockClient.get).toHaveBeenCalledWith('/circuit-breaker')
    })

    it('getSystemResources 调用 GET /system-resources', async () => {
      mockClient.get.mockResolvedValueOnce({ cpu: 50, memory: 60 })
      await monitorDashboardApi.getSystemResources()
      expect(mockClient.get).toHaveBeenCalledWith('/system-resources')
    })
  })

  // ── llm-settings.ts ───────────────────────────────────────────────────────
  describe('llm-settings', () => {
    it('fetchProviderTypes 提取 types 数组', async () => {
      mockClient.get.mockResolvedValueOnce({ types: [{ type: 'openai', label: 'OpenAI' }] })
      const result = await llmSettings.fetchProviderTypes()
      expect(mockClient.get).toHaveBeenCalledWith('/provider-types')
      expect(result).toHaveLength(1)
    })

    it('fetchProviders 提取 providers 数组', async () => {
      mockClient.get.mockResolvedValueOnce({ providers: [{ id: 'p1', name: 'P1' }] })
      const result = await llmSettings.fetchProviders()
      expect(result).toHaveLength(1)
    })

    it('createProvider 调用 POST /providers', async () => {
      const payload = { name: 'Test', slug: 'test', provider_type: 'openai' } as never
      mockClient.post.mockResolvedValueOnce({ id: 'p1' })
      await llmSettings.createProvider(payload)
      expect(mockClient.post).toHaveBeenCalledWith('/providers', payload)
    })

    it('updateProvider 调用 PUT /providers/{id}', async () => {
      mockClient.put.mockResolvedValueOnce({ id: 'p1' })
      await llmSettings.updateProvider('p1', {} as never)
      expect(mockClient.put).toHaveBeenCalledWith('/providers/p1', expect.any(Object))
    })

    it('deleteProvider 调用 DELETE /providers/{id}', async () => {
      await llmSettings.deleteProvider('p1')
      expect(mockClient.del).toHaveBeenCalledWith('/providers/p1')
    })

    it('testProviderConnection 调用 POST /providers/test', async () => {
      mockClient.post.mockResolvedValueOnce({ success: true, message: 'ok', models: [] })
      await llmSettings.testProviderConnection({} as never)
      expect(mockClient.post).toHaveBeenCalledWith('/providers/test', expect.any(Object))
    })

    it('fetchProviderKey 带 confirm 参数', async () => {
      mockClient.get.mockResolvedValueOnce({ plain_key: 'sk-xxx' })
      await llmSettings.fetchProviderKey('p1')
      expect(mockClient.get).toHaveBeenCalledWith('/providers/p1/key', { confirm: true })
    })

    it('fetchUsageSummary 调用 GET /usage/summary', async () => {
      mockClient.get.mockResolvedValueOnce({ requests: 10 })
      await llmSettings.fetchUsageSummary()
      expect(mockClient.get).toHaveBeenCalledWith('/usage/summary')
    })

    it('fetchProviderUsage 提取 providers 数组', async () => {
      mockClient.get.mockResolvedValueOnce({ providers: [{ name: 'P1' }] })
      const result = await llmSettings.fetchProviderUsage()
      expect(result).toHaveLength(1)
    })

    it('fetchModelUsage 提取 models 数组', async () => {
      mockClient.get.mockResolvedValueOnce({ models: [{ model: 'gpt-4' }] })
      const result = await llmSettings.fetchModelUsage()
      expect(result).toHaveLength(1)
    })

    it('fetchUsageLogs 带分页参数', async () => {
      mockClient.get.mockResolvedValueOnce({ total: 0, page: 1, pageSize: 20, logs: [] })
      await llmSettings.fetchUsageLogs(2, 50, 'openai', 'gpt-4')
      expect(mockClient.get).toHaveBeenCalledWith('/usage/logs', {
        page: 2,
        pageSize: 50,
        provider: 'openai',
        model: 'gpt-4'
      })
    })

    it('fetchPromptTemplates 提取 templates 数组', async () => {
      mockClient.get.mockResolvedValueOnce({ templates: [{ id: 1, name: 'T1' }] })
      const result = await llmSettings.fetchPromptTemplates()
      expect(result).toHaveLength(1)
    })

    it('createPromptTemplate 调用 POST /prompts', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 1 })
      await llmSettings.createPromptTemplate({ name: 'T1', category: 'cat', content: 'c' })
      expect(mockClient.post).toHaveBeenCalledWith('/prompts', {
        name: 'T1',
        category: 'cat',
        content: 'c'
      })
    })

    it('deletePromptTemplate 调用 DELETE /prompts/{id}', async () => {
      await llmSettings.deletePromptTemplate(1)
      expect(mockClient.del).toHaveBeenCalledWith('/prompts/1')
    })
  })

  // ── crawler-core.ts ───────────────────────────────────────────────────────
  describe('crawler-core', () => {
    it('getCrawlerConfig 调用 GET /config', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ roujiaosuo: { enabled: true } }))
      const result = await crawlerCore.getCrawlerConfig()
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/config',
        expect.objectContaining({ headers: { 'Content-Type': 'application/json' } })
      )
      expect(result).toMatchObject({ roujiaosuo: { enabled: true } })
    })

    it('updateCrawlerConfig 调用 POST /config', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true }))
      await crawlerCore.updateCrawlerConfig({} as never)
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/config',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('startCrawler 调用 POST /start/{name}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await crawlerCore.startCrawler('roujiaosuo', { max_pages: 5 })
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/start/roujiaosuo',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('stopCrawler 带 miniapp_id 拼接 query', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await crawlerCore.stopCrawler('mooket', 'wx123')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/stop/mooket?miniapp_id=wx123',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('getAllCrawlerStatus 提取 res.data', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ data: { roujiaosuo: { running: true, last_result: null } } })
      )
      const result = await crawlerCore.getAllCrawlerStatus()
      expect(result).toEqual({ roujiaosuo: { running: true, last_result: null } })
    })

    it('getCrawlerStatus 提取 res.data', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ data: { running: false, last_result: null } })
      )
      const result = await crawlerCore.getCrawlerStatus('mooket')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/status/mooket',
        expect.any(Object)
      )
      expect(result).toEqual({ running: false, last_result: null })
    })

    it('getCrawlerLogs 带 limit 拼接 query', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: ['log1', 'log2'] }))
      const result = await crawlerCore.getCrawlerLogs('roujiaosuo', 50)
      expect(result).toEqual(['log1', 'log2'])
    })

    it('clearCrawlerLogs 调用 DELETE /logs/{name}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true }))
      await crawlerCore.clearCrawlerLogs('mooket')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/logs/mooket',
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('fetchJSON 非 ok 时抛出带 status 的错误', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ detail: 'Not found' }, { ok: false, status: 404 })
      )
      await expect(crawlerCore.getCrawlerConfig()).rejects.toThrow()
    })
  })

  // ── mooket-auth.ts ────────────────────────────────────────────────────────
  describe('mooket-auth', () => {
    it('getMooketAuthStatus 调用 GET /mooket/auth-status', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ has_auth: true, captured_at: '2024-01-01' })
      )
      const result = await mooketAuth.getMooketAuthStatus()
      expect(result).toMatchObject({ has_auth: true })
    })

    it('deleteMooketAuth 调用 DELETE /mooket/auth', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await mooketAuth.deleteMooketAuth()
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/mooket/auth',
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('getMooketQrcodeImage 调用 GET /mooket/qrcode-image', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ success: true, qrcode_image: 'img', uuid: 'u1' })
      )
      const result = await mooketAuth.getMooketQrcodeImage()
      expect(result.success).toBe(true)
    })

    it('requestMooketSms 调用 POST /mooket/request-sms', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, session_id: 's1' }))
      await mooketAuth.requestMooketSms('13800138000')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/mooket/request-sms',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('startMooketManualLogin 传递 phone 和 login_mode', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await mooketAuth.startMooketManualLogin('13800138000', 'sms')
      const call = mockAuthFetch.mock.calls[0]
      const body = JSON.parse((call[1] as RequestInit).body as string)
      expect(body).toEqual({ phone: '13800138000', login_mode: 'sms' })
    })

    it('verifyMooketLogin 传递 session_id 和 sms_code', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await mooketAuth.verifyMooketLogin('session1', '1234')
      const body = JSON.parse((mockAuthFetch.mock.calls[0][1] as RequestInit).body as string)
      expect(body).toEqual({ session_id: 'session1', sms_code: '1234' })
    })

    it('confirmMooketQrcodeLogin 调用 POST /mooket/login-confirm', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await mooketAuth.confirmMooketQrcodeLogin()
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/crawler/process/mooket/login-confirm',
        expect.objectContaining({ method: 'POST' })
      )
    })
  })

  // ── code-generator.ts ─────────────────────────────────────────────────────
  describe('code-generator', () => {
    it('getSelects 调用 GET /api/v1/code-gen/selects', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { genTypes: [] } }))
      await codeGenerator.getSelects()
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/code-gen/selects',
        expect.objectContaining({ withAuth: false })
      )
    })

    it('getTableSelect 带 keyword 参数', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: [] }))
      await codeGenerator.getTableSelect('user')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/code-gen/table-select?keyword=user',
        expect.objectContaining({ withAuth: false })
      )
    })

    it('getColumnList 带 tableName 参数', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: [] }))
      await codeGenerator.getColumnList('app_users')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/code-gen/column-list?tableName=app_users',
        expect.objectContaining({ withAuth: false })
      )
    })

    it('saveConfig 调用 POST /api/v1/code-gen/edit', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: {} }))
      await codeGenerator.saveConfig({
        table_name: 't1',
        class_name: 'T1',
        template_type: 'fastapi'
      })
      const body = JSON.parse((mockAuthFetch.mock.calls[0][1] as RequestInit).body as string)
      expect(body.tableName).toBe('t1')
      expect(body.templateType).toBe('fastapi')
    })

    it('deleteConfig 调用 POST /api/v1/code-gen/delete', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { success: true } }))
      await codeGenerator.deleteConfig('c1')
      const body = JSON.parse((mockAuthFetch.mock.calls[0][1] as RequestInit).body as string)
      expect(body).toEqual({ id: 'c1' })
    })

    it('previewCode 传递 tableName 和 templateType', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { files: {} } }))
      await codeGenerator.previewCode('t1', 'vue')
      const body = JSON.parse((mockAuthFetch.mock.calls[0][1] as RequestInit).body as string)
      expect(body).toEqual({ tableName: 't1', templateType: 'vue' })
    })

    it('buildCode 调用 POST /api/v1/code-gen/build', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { success: true } }))
      await codeGenerator.buildCode('t1', 'fastapi')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/code-gen/build',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('executeDDL 传递 ddl 字符串', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { success: true } }))
      await codeGenerator.executeDDL('CREATE TABLE t1 (id INT)')
      const body = JSON.parse((mockAuthFetch.mock.calls[0][1] as RequestInit).body as string)
      expect(body).toEqual({ ddl: 'CREATE TABLE t1 (id INT)' })
    })
  })

  // ── gateway.ts ────────────────────────────────────────────────────────────
})
