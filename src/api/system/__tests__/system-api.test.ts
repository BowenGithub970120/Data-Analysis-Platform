/**
 * src/api/system 模块 API 测试
 *
 * 覆盖：system-manage-roles, scheduler, monitor-dashboard, llm-settings,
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
  mockGetBalanceSheetStatus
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
  mockGetBalanceSheetStatus: vi.fn()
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
      get: (name: string) =>
        name.toLowerCase() === 'content-type' ? 'application/json' : null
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
      responseHandle: vi.fn(async () => ({ data: [], error: null, total: 0 }))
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
import { schedulerApi } from '../scheduler'
import { monitorDashboardApi } from '../monitor-dashboard'
import * as llmSettings from '../llm-settings'
import * as crawlerCore from '../crawler-core'
import * as mooketAuth from '../mooket-auth'
import * as codeGenerator from '../code-generator'
import { gatewayApi } from '../gateway'
import * as common from '../common'
import * as cgDdd from '../cattle-global-ddd'
import * as cgScripts from '../cattle-global-scripts'
import * as monitor from '../monitor'
import { fetchAllPermissions, fetchPermissionsByMenu } from '../system-manage-permissions'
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
          { id: 'r1', name: 'Role1', code: 'c1', description: '', isSystem: false, createdAt: '', updatedAt: '' },
          { id: 'r2', name: 'Role2', code: 'c2', description: '', isSystem: false, createdAt: '', updatedAt: '' }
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

  // ── scheduler.ts ──────────────────────────────────────────────────────────
  describe('scheduler', () => {
    it('fetchTasks 调用 GET /tasks', async () => {
      mockClient.req.mockResolvedValueOnce({ data: [], total: 0 })
      await schedulerApi.fetchTasks()
      expect(mockClient.req).toHaveBeenCalledWith('/tasks')
    })

    it('fetchTaskById 调用 GET /tasks/{id}', async () => {
      mockClient.req.mockResolvedValueOnce({ id: 't1' })
      await schedulerApi.fetchTaskById('t1')
      expect(mockClient.req).toHaveBeenCalledWith('/tasks/t1')
    })

    it('createTask 调用 POST /tasks', async () => {
      const payload = { name: 'task', func_name: 'fn', cron_expression: '*/5 * * * *' }
      mockClient.post.mockResolvedValueOnce({ id: 't1' })
      await schedulerApi.createTask(payload)
      expect(mockClient.post).toHaveBeenCalledWith('/tasks', payload)
    })

    it('updateTask 调用 POST /tasks/{id}', async () => {
      mockClient.post.mockResolvedValueOnce({ id: 't1' })
      await schedulerApi.updateTask('t1', { enabled: false })
      expect(mockClient.post).toHaveBeenCalledWith('/tasks/t1', { enabled: false })
    })

    it('deleteTask 调用 DELETE /tasks/{id}', async () => {
      mockClient.req.mockResolvedValueOnce({ deleted: true, id: 't1' })
      await schedulerApi.deleteTask('t1')
      expect(mockClient.req).toHaveBeenCalledWith('/tasks/t1', { method: 'DELETE' })
    })

    it('startTask 调用 POST /tasks/{id}/start', async () => {
      mockClient.post.mockResolvedValueOnce({ success: true, message: 'ok' })
      await schedulerApi.startTask('t1')
      expect(mockClient.post).toHaveBeenCalledWith('/tasks/t1/start')
    })

    it('stopTask 调用 POST /tasks/{id}/stop', async () => {
      await schedulerApi.stopTask('t1')
      expect(mockClient.post).toHaveBeenCalledWith('/tasks/t1/stop')
    })

    it('runTaskNow 调用 POST /tasks/{id}/run', async () => {
      await schedulerApi.runTaskNow('t1')
      expect(mockClient.post).toHaveBeenCalledWith('/tasks/t1/run')
    })

    it('fetchTaskLogs 拼接 query string', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await schedulerApi.fetchTaskLogs('t1', { limit: 50, offset: 10 })
      expect(mockClient.get).toHaveBeenCalledWith('/tasks/t1/logs?limit=50&offset=10')
    })

    it('fetchTaskLogs 无参数时不拼接 query', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await schedulerApi.fetchTaskLogs('t1')
      expect(mockClient.get).toHaveBeenCalledWith('/tasks/t1/logs')
    })

    it('fetchSchedulerStatus 调用 GET /status', async () => {
      mockClient.get.mockResolvedValueOnce({ status: 'running', task_count: 5 })
      await schedulerApi.fetchSchedulerStatus()
      expect(mockClient.get).toHaveBeenCalledWith('/status')
    })

    it('startScheduler 调用 POST /start', async () => {
      await schedulerApi.startScheduler()
      expect(mockClient.post).toHaveBeenCalledWith('/start')
    })

    it('fetchAvailableFunctions 调用 GET /functions', async () => {
      mockClient.get.mockResolvedValueOnce({ functions: [] })
      await schedulerApi.fetchAvailableFunctions()
      expect(mockClient.get).toHaveBeenCalledWith('/functions')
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
      expect(mockClient.delete).toHaveBeenCalledWith('/providers/p1')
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
      expect(mockClient.delete).toHaveBeenCalledWith('/prompts/1')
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
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ detail: 'Not found' }, { ok: false, status: 404 }))
      await expect(crawlerCore.getCrawlerConfig()).rejects.toThrow()
    })
  })

  // ── mooket-auth.ts ────────────────────────────────────────────────────────
  describe('mooket-auth', () => {
    it('getMooketAuthStatus 调用 GET /mooket/auth-status', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ has_auth: true, captured_at: '2024-01-01' }))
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
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, qrcode_image: 'img', uuid: 'u1' }))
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
      await codeGenerator.saveConfig({ table_name: 't1', class_name: 'T1', template_type: 'fastapi' })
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
  describe('gateway', () => {
    it('listHealth 调用 GET /api/v1/gateway/health', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: [], gateways: [] }))
      await gatewayApi.listHealth()
      expect(mockAuthFetch).toHaveBeenCalledWith('/api/v1/gateway/health', undefined)
    })

    it('connect 调用 POST /api/v1/gateway/connect', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { gateway_key: 'g1' } }))
      await gatewayApi.connect({ exchange_type: 'binance', credentials: { api_key: 'k' } })
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/gateway/connect',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('disconnect 对 gatewayKey 做 encodeURIComponent', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { gateway_key: 'g/key' } }))
      await gatewayApi.disconnect('g/key')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/gateway/g%2Fkey/disconnect',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('submitOrder 调用 POST /orders', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { order_id: 'o1' } }))
      await gatewayApi.submitOrder('g1', { symbol: 'BTC', price: 50000, volume: 1, side: 'buy' })
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/gateway/g1/orders',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('cancelOrder 调用 DELETE /orders/{id}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { cancelled: true } }))
      await gatewayApi.cancelOrder('g1', 123)
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/gateway/g1/orders/123',
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('submitStopLoss 调用 POST /stop-loss', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { condition_id: 'c1' } }))
      await gatewayApi.submitStopLoss('g1', { symbol: 'BTC', trigger_price: 40000, volume: 1 })
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/gateway/g1/stop-loss',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('getConditionOrders 带 symbol 拼接 query', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: [] }))
      await gatewayApi.getConditionOrders('g1', 'BTC')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/gateway/g1/condition-orders?symbol=BTC',
        undefined
      )
    })

    it('getRiskParams 调用 GET /risk-params', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { max_daily_loss: 1000 } }))
      await gatewayApi.getRiskParams('g1')
      expect(mockAuthFetch).toHaveBeenCalledWith('/api/v1/gateway/g1/risk-params', undefined)
    })

    it('updateRiskParams 调用 POST /risk-params', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { max_daily_loss: 2000 } }))
      await gatewayApi.updateRiskParams('g1', { max_daily_loss: 2000 })
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/gateway/g1/risk-params',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('503 状态码返回"引擎不可用"消息', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ detail: 'engine down' }, { ok: false, status: 503 })
      )
      await expect(gatewayApi.listHealth()).rejects.toThrow('服务端明确提示引擎不可用')
    })
  })

  // ── common.ts ─────────────────────────────────────────────────────────────
  describe('common', () => {
    it('uploadAttachment 调用 POST /api/v1/upload/avatar', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ url: 'http://img', path: 'p1' }))
      const file = new File(['content'], 'test.png', { type: 'image/png' })
      const result = await common.uploadAttachment(file)
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/upload/avatar',
        expect.objectContaining({ method: 'POST', withAuth: true })
      )
      expect(result).toMatchObject({ url: 'http://img', objectName: 'p1', originName: 'test.png' })
    })

    it('uploadAttachment 非 ok 时抛错', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ detail: 'too large' }, { ok: false, status: 413 })
      )
      const file = new File(['content'], 'test.png', { type: 'image/png' })
      await expect(common.uploadAttachment(file)).rejects.toThrow('too large')
    })

    it('deleteAttachment 从 URL 提取 objectName', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await common.deleteAttachment('http://example.com/storage/v1/object/public/attachments/img.png')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/upload/file?path=img.png',
        expect.objectContaining({ method: 'DELETE' })
      )
    })

    it('deleteAttachment 空字符串时不调用 authFetch', async () => {
      await common.deleteAttachment('')
      expect(mockAuthFetch).not.toHaveBeenCalled()
    })
  })

  // ── cattle-global-ddd.ts ──────────────────────────────────────────────────
  describe('cattle-global-ddd', () => {
    it('fetchCGDDDSources 调用 GET /sources', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, data: [] }))
      await cgDdd.fetchCGDDDSources()
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/cattle-global/sources',
        expect.objectContaining({ headers: { 'Content-Type': 'application/json' } })
      )
    })

    it('fetchCGDDDSourceStatus 对 sourceName 做 encodeURIComponent', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ source: 'eu', status: 'idle' }))
      await cgDdd.fetchCGDDDSourceStatus('eu/rope')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/cattle-global/sources/eu%2Frope',
        expect.any(Object)
      )
    })

    it('startCGDDDFetch 调用 POST /fetch/{source}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, status: 'started' }))
      await cgDdd.startCGDDDFetch('europe')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/cattle-global/fetch/europe',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('startCGDDDFetchAll 调用 POST /fetch-all', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ status: 'started', jobId: 'j1', totalSources: 5 })
      )
      await cgDdd.startCGDDDFetchAll(['europe', 'canada'])
      const body = JSON.parse((mockAuthFetch.mock.calls[0][1] as RequestInit).body as string)
      expect(body).toEqual({ sourceNames: ['europe', 'canada'] })
    })

    it('getFetchAllStatus 调用 GET /fetch-all/status/{jobId}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ status: 'running' }))
      await cgDdd.getFetchAllStatus('job1')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/cattle-global/fetch-all/status/job1',
        expect.any(Object)
      )
    })

    it('stopCGDDDFetch 调用 POST /stop/{source}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await cgDdd.stopCGDDDFetch('europe')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/cattle-global/stop/europe',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('isCGDDDMode 读取 Vite 环境变量', () => {
      expect(typeof cgDdd.isCGDDDMode()).toBe('boolean')
    })

    it('formatCrawlLogLine 格式化日志行', () => {
      const line = cgDdd.formatCrawlLogLine({
        status: 'success',
        tableName: 't1',
        rowsInserted: 10,
        startedAt: '2024-01-01',
        completedAt: null,
        errorMessage: null
      } as never)
      expect(line).toContain('SUCCESS')
      expect(line).toContain('t1')
      expect(line).toContain('10 rows')
    })
  })

  // ── cattle-global-scripts.ts ──────────────────────────────────────────────
  describe('cattle-global-scripts', () => {
    it('startCattleGlobalScript 聚合类调用 fetch-all', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ status: 'started', jobId: 'j1', totalSources: 10 })
      )
      const result = await cgScripts.startCattleGlobalScript('run_all')
      expect(result.success).toBe(true)
    })

    it('startCattleGlobalScript 单源调用 fetch/{source}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, status: 'started' }))
      const result = await cgScripts.startCattleGlobalScript('europe')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/cattle-global/fetch/europe',
        expect.objectContaining({ method: 'POST' })
      )
      expect(result.success).toBe(true)
    })

    it('startCattleGlobalScript 未知脚本抛错', async () => {
      await expect(cgScripts.startCattleGlobalScript('unknown_script')).rejects.toThrow(
        '未知脚本'
      )
    })

    it('stopCattleGlobalScript 聚合类返回无需停止', async () => {
      const result = await cgScripts.stopCattleGlobalScript('acquire_all')
      expect(result.success).toBe(true)
      expect(result.message).toContain('聚合')
    })

    it('stopCattleGlobalScript 单源调用 stop/{source}', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ success: true, message: 'ok' }))
      await cgScripts.stopCattleGlobalScript('europe')
      expect(mockAuthFetch).toHaveBeenCalledWith(
        '/api/v1/cattle-global/stop/europe',
        expect.objectContaining({ method: 'POST' })
      )
    })

    it('getCattleGlobalLogs 未知脚本抛错', async () => {
      await expect(cgScripts.getCattleGlobalLogs('unknown_script')).rejects.toThrow()
    })

    it('clearCattleGlobalLogs 未知脚本抛错', async () => {
      await expect(cgScripts.clearCattleGlobalLogs('unknown_script')).rejects.toThrow()
    })

    it('SCRIPT_KEY_TO_SOURCE 映射正确', () => {
      expect(cgScripts.SCRIPT_KEY_TO_SOURCE.europe).toBe('europe')
      expect(cgScripts.SCRIPT_KEY_TO_SOURCE.drought).toBe('climate')
      expect(cgScripts.SCRIPT_KEY_TO_SOURCE.nass).toBe('usa')
    })
  })

  // ── monitor.ts (logs-client based) ────────────────────────────────────────
  describe('monitor (logs)', () => {
    it('fetchOnlineUsers 调用 logsGet /online-users', async () => {
      mockLogsGet.mockResolvedValueOnce({ records: [{ id: 'u1' }], total: 1, current: 1, size: 20 })
      const result = await monitor.fetchOnlineUsers({ current: 1, size: 20 })
      expect(mockLogsGet).toHaveBeenCalledWith('/online-users', {
        current: 1,
        size: 20,
        user_email: undefined,
        status: undefined
      })
      expect(result.records).toHaveLength(1)
    })

    it('fetchOnlineUsers 异常时返回空记录', async () => {
      mockLogsGet.mockRejectedValueOnce(new Error('network'))
      const result = await monitor.fetchOnlineUsers()
      expect(result.records).toEqual([])
      expect(result.total).toBe(0)
    })

    it('forceOfflineUser 调用 logsRequest POST', async () => {
      mockLogsRequest.mockResolvedValueOnce({})
      const result = await monitor.forceOfflineUser('session1')
      expect(mockLogsRequest).toHaveBeenCalledWith('POST', '/online-users/session1/offline')
      expect(result.data).toBe(true)
    })

    it('forceOfflineUser 空 sessionId 返回错误', async () => {
      const result = await monitor.forceOfflineUser('')
      expect(result.error).toBeTruthy()
    })

    it('fetchOperationLogs 调用 logsGet /operation-logs', async () => {
      mockLogsGet.mockResolvedValueOnce({ records: [], total: 0, current: 1, size: 20 })
      await monitor.fetchOperationLogs({ module: 'user' })
      expect(mockLogsGet).toHaveBeenCalledWith('/operation-logs', expect.objectContaining({ module: 'user' }))
    })

    it('deleteOperationLog 调用 logsRequest DELETE', async () => {
      mockLogsRequest.mockResolvedValueOnce({})
      await monitor.deleteOperationLog('log1')
      expect(mockLogsRequest).toHaveBeenCalledWith('DELETE', '/operation-logs/log1')
    })

    it('clearOperationLogs 调用 logsRequest DELETE all', async () => {
      mockLogsRequest.mockResolvedValueOnce({})
      await monitor.clearOperationLogs()
      expect(mockLogsRequest).toHaveBeenCalledWith('DELETE', '/operation-logs')
    })

    it('fetchLoginLogs 调用 logsGet /login-logs', async () => {
      mockLogsGet.mockResolvedValueOnce({ records: [], total: 0, current: 1, size: 20 })
      await monitor.fetchLoginLogs({ userName: 'admin' })
      expect(mockLogsGet).toHaveBeenCalledWith('/login-logs', expect.objectContaining({ user_email: 'admin' }))
    })

    it('fetchSystemLogs 调用 logsGet /system-logs', async () => {
      mockLogsGet.mockResolvedValueOnce({ records: [], total: 0, current: 1, size: 20 })
      await monitor.fetchSystemLogs({ level: 'error' })
      expect(mockLogsGet).toHaveBeenCalledWith('/system-logs', expect.objectContaining({ log_level: 'error' }))
    })

    it('compactLogsDatabase 调用 logsRequest POST /logs/compact', async () => {
      mockLogsRequest.mockResolvedValueOnce({ success: true })
      const result = await monitor.compactLogsDatabase()
      expect(mockLogsRequest).toHaveBeenCalledWith('POST', '/logs/compact')
      expect(result.data).toEqual({ success: true })
    })
  })

  // ── monitor.ts (authFetch based) ──────────────────────────────────────────
  describe('monitor (server metrics)', () => {
    it('fetchServerMetrics 调用 authFetch /api/monitor/metrics', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({
          data: {
            cpu: { usage: 30, cores: 4 },
            memory: { total: 16, used: 8, free: 8, usage: 50 },
            disk: { total: 100, used: 50, free: 50, usage: 50 },
            uptime: 3600,
            load_average: [0.1, 0.2, 0.3]
          }
        })
      )
      const result = await monitor.fetchServerMetrics()
      expect(mockAuthFetch).toHaveBeenCalledWith('/api/monitor/metrics', expect.any(Object))
      expect(result.cpu.usage).toBe(30)
      expect(result.loadAverage).toEqual([0.1, 0.2, 0.3])
    })

    it('fetchServerMetrics 异常时返回降级数据', async () => {
      mockAuthFetch.mockRejectedValueOnce(new Error('network'))
      const result = await monitor.fetchServerMetrics()
      expect(result.cpu.usage).toBe(0)
      expect(result.memory.total).toBe(0)
    })

    it('fetchServerMetrics 非 ok 时返回降级数据', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}, { ok: false, status: 500 }))
      const result = await monitor.fetchServerMetrics()
      expect(result.cpu.usage).toBe(0)
    })
  })

  // ── system-manage-permissions.ts ──────────────────────────────────────────
  describe('system-manage-permissions', () => {
    it('fetchAllPermissions 在 Supabase 为空时回退到后端 IAM API', async () => {
      // Supabase attempts return empty (responseHandle mock returns { data: [] })
      // Falls through to iamReq
      mockClient.req.mockResolvedValueOnce({
        data: [{ code: 'iam:role:add', name: 'Add Role', domain: 'iam', resource: 'role', action: 'add', method: 'POST', path: '/roles' }]
      })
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
