/**
 * src/api/other 模块 API 测试
 *
 * 覆盖：ai-chat, data-center, realtime, alerts
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *  - mock @/utils/http/auth-fetch 的 authFetch，返回 mock Response
 *  - mock @/hooks 的 useSupabase，返回 mock supabase + responseHandle
 *  - mock @/services/auth/auth-service 的 getAccessToken
 *  - mock @/config/supabase.config
 *  - mock 全局 fetch（用于 SSE 流式请求）
 *  - 验证请求构造（method + path + params + body）和响应处理
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock 客户端（必须用 vi.hoisted 提升，避免 vi.mock 工厂引用未初始化变量）──
const {
  mockClient,
  mockAuthFetch,
  mockSupabase,
  mockResponseHandle,
  mockGetAccessToken,
  mockFetch
} = vi.hoisted(() => {
  const mockClient = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
    req: vi.fn()
  }
  const mockAuthFetch = vi.fn()

  // 使用 Proxy 实现 self-referencing 链式 mock，避免深层嵌套括号
  function createChainableMock(): Record<string, unknown> {
    const target: Record<string, unknown> = {
      // 终端方法返回 Promise
      single: vi.fn(() => Promise.resolve({ data: null, error: null })),
      maybeSingle: vi.fn(() => Promise.resolve({ data: null, error: null })),
      limit: vi.fn(() => Promise.resolve({ data: [], error: null })),
      order: vi.fn(() => Promise.resolve({ data: [], error: null, count: 0 }))
    }
    const proxy = new Proxy(target, {
      get(obj, prop: string) {
        if (prop in obj) return obj[prop]
        // 任何未知属性都返回 chainable mock（递归）
        obj[prop] = vi.fn(() => proxy)
        return obj[prop]
      }
    })
    return proxy
  }

  const mockFrom = vi.fn(() => createChainableMock())

  const mockSupabase = {
    from: mockFrom,
    functions: {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
      invoke: vi.fn((): Promise<any> => Promise.resolve({ data: null, error: null }))
    },
    auth: {
      getSession: vi.fn(() => Promise.resolve({ data: { session: null } }))
    }
  }
  const mockResponseHandle = vi.fn((fn: () => Promise<unknown>) => fn())
  const mockGetAccessToken = vi.fn(() => Promise.resolve('mock-token' as string | null))
  const mockFetch = vi.fn()
  return {
    mockClient,
    mockAuthFetch,
    mockSupabase,
    mockResponseHandle,
    mockGetAccessToken,
    mockFetch
  }
})

vi.mock('@/utils/http/api-base', () => ({
  createApi: vi.fn(() => mockClient),
  createRawApi: vi.fn(() => mockClient)
}))

// ── mock authFetch ─────────────────────────────────────────────────────────────
function makeResponse(
  body: unknown,
  init: { ok?: boolean; status?: number; statusText?: string } = {}
) {
  const ok = init.ok ?? true
  const status = init.status ?? 200
  const statusText = init.statusText ?? 'OK'
  return {
    ok,
    status,
    statusText,
    headers: {
      get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null)
    },
    json: async () => body,
    text: async () => (typeof body === 'string' ? body : JSON.stringify(body)),
    blob: async () => new Blob([JSON.stringify(body)]),
    body: new ReadableStream({
      start(controller) {
        controller.close()
      }
    })
  } as unknown as Response
}

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

vi.mock('@/hooks', () => ({
  useSupabase: () => ({ supabase: mockSupabase, responseHandle: mockResponseHandle })
}))

vi.mock('@/services/auth/auth-service', () => ({
  getAccessToken: mockGetAccessToken
}))

vi.mock('@/config/supabase.config', () => ({
  SUPABASE_CONFIG: { url: 'https://test.supabase.co', anonKey: 'test-anon-key' }
}))

// mock 全局 fetch（用于 ai-chat.ts 的 SSE 流式请求）
vi.stubGlobal('fetch', mockFetch)

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import * as aiChat from '../ai-chat'
import * as alertsApiModule from '../alerts'
import type { AlertRuleCreate } from '../alerts'
import * as dataCenter from '../data-center'
import * as realtime from '../realtime'

// ═══════════════════════════════════════════════════════════════════════════════
// ai-chat.ts
// ═══════════════════════════════════════════════════════════════════════════════

describe('ai-chat.ts', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchAllUnifiedModels', () => {
    it('调用 GET /all-models (llmApi)', async () => {
      const data = {
        providers: [
          {
            providerName: 'Ollama',
            providerSlug: 'ollama',
            providerType: 'ollama',
            models: ['llama3'],
            defaultModel: 'llama3'
          }
        ],
        models: [
          {
            name: 'llama3',
            providerSlug: 'ollama',
            providerName: 'Ollama',
            providerType: 'ollama',
            label: 'llama3'
          }
        ]
      }
      mockClient.get.mockResolvedValueOnce(data)
      const result = await aiChat.fetchAllUnifiedModels()
      expect(mockClient.get).toHaveBeenCalledWith('/all-models')
      expect(result.providers).toHaveLength(1)
      expect(result.models).toHaveLength(1)
    })
  })

  describe('sendUnifiedChat', () => {
    it('调用 POST /chat (llmApi)', async () => {
      const chatResponse = { content: 'hello' }
      mockClient.post.mockResolvedValueOnce(chatResponse)
      const result = await aiChat.sendUnifiedChat({
        messages: [{ role: 'user', content: 'hi' }],
        model: 'llama3',
        providerSlug: 'ollama'
      })
      expect(mockClient.post).toHaveBeenCalledWith(
        '/chat',
        expect.objectContaining({
          messages: [{ role: 'user', content: 'hi' }],
          model: 'llama3',
          stream: false,
          provider_slug: 'ollama'
        })
      )
      expect(result.content).toBe('hello')
    })
  })

  describe('sendUnifiedChatStream', () => {
    it('调用全局 fetch 并返回 body stream', async () => {
      const mockStream = new ReadableStream({
        start(c) {
          c.close()
        }
      })
      mockFetch.mockResolvedValueOnce({ ok: true, status: 200, body: mockStream })
      const result = await aiChat.sendUnifiedChatStream({
        messages: [{ role: 'user', content: 'hi' }],
        providerSlug: 'ollama'
      })
      expect(mockFetch).toHaveBeenCalledTimes(1)
      expect(mockFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      const body = JSON.parse(mockFetch.mock.calls[0][1].body)
      expect(body.stream).toBe(true)
      expect(body.provider_slug).toBe('ollama')
      expect(result).toBe(mockStream)
    })

    it('HTTP 错误时抛出异常', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false, status: 500 })
      await expect(
        aiChat.sendUnifiedChatStream({ messages: [{ role: 'user', content: 'hi' }] })
      ).rejects.toThrow('AI Chat error: 500')
    })
  })

  describe('fetchOllamaModels', () => {
    it('调用 GET /models 并提取 models 数组', async () => {
      const models = [{ name: 'llama3', size: 4096, modifiedAt: '2024-01-01' }]
      mockClient.get.mockResolvedValueOnce({ models })
      const result = await aiChat.fetchOllamaModels()
      expect(mockClient.get).toHaveBeenCalledWith('/models')
      expect(result).toEqual(models)
    })

    it('models 缺失时返回空数组', async () => {
      mockClient.get.mockResolvedValueOnce({})
      const result = await aiChat.fetchOllamaModels()
      expect(result).toEqual([])
    })
  })

  describe('fetchOpenAIModels', () => {
    it('调用 GET /openai/models 并提取 models 数组', async () => {
      const models = [{ name: 'gpt-4', owned_by: 'openai', max_tokens: 8192 }]
      mockClient.get.mockResolvedValueOnce({ models })
      const result = await aiChat.fetchOpenAIModels()
      expect(mockClient.get).toHaveBeenCalledWith('/openai/models')
      expect(result).toEqual(models)
    })
  })

  describe('fetchAllModels', () => {
    it('调用 GET /models/all', async () => {
      const data = { ollama: [], openai: [] }
      mockClient.get.mockResolvedValueOnce(data)
      const result = await aiChat.fetchAllModels()
      expect(mockClient.get).toHaveBeenCalledWith('/models/all')
      expect(result).toEqual(data)
    })
  })

  describe('sendChatMessage', () => {
    it('有 providerSlug 时委托给 sendUnifiedChat', async () => {
      mockClient.post.mockResolvedValueOnce({ content: 'reply' })
      const result = await aiChat.sendChatMessage({
        messages: [{ role: 'user', content: 'hi' }],
        providerSlug: 'ollama'
      })
      expect(mockClient.post).toHaveBeenCalledWith('/chat', expect.any(Object))
      expect(result.content).toBe('reply')
    })

    it('无 providerSlug、provider=ollama 时走 /chat', async () => {
      mockClient.post.mockResolvedValueOnce({ content: 'reply' })
      await aiChat.sendChatMessage({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'ollama'
      })
      expect(mockClient.post).toHaveBeenCalledWith('/chat', expect.any(Object))
    })

    it('provider=openai 时走 /openai/chat', async () => {
      mockClient.post.mockResolvedValueOnce({ content: 'reply' })
      await aiChat.sendChatMessage({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'openai'
      })
      expect(mockClient.post).toHaveBeenCalledWith('/openai/chat', expect.any(Object))
    })

    it('enableRag + ollama 时走 /chat/rag', async () => {
      mockClient.post.mockResolvedValueOnce({ content: 'reply' })
      await aiChat.sendChatMessage({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'ollama',
        enableRag: true
      })
      expect(mockClient.post).toHaveBeenCalledWith('/chat/rag', expect.any(Object))
    })

    it('enableSearch + ollama 时走 /chat/search', async () => {
      mockClient.post.mockResolvedValueOnce({ content: 'reply' })
      await aiChat.sendChatMessage({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'ollama',
        enableSearch: true
      })
      expect(mockClient.post).toHaveBeenCalledWith('/chat/search', expect.any(Object))
    })

    it('enableSearch + openai 时走 /openai/chat', async () => {
      mockClient.post.mockResolvedValueOnce({ content: 'reply' })
      await aiChat.sendChatMessage({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'openai',
        enableSearch: true
      })
      expect(mockClient.post).toHaveBeenCalledWith('/openai/chat', expect.any(Object))
    })
  })

  describe('sendChatMessageStream', () => {
    it('有 providerSlug 时委托给 sendUnifiedChatStream', async () => {
      const mockStream = new ReadableStream({
        start(c) {
          c.close()
        }
      })
      mockFetch.mockResolvedValueOnce({ ok: true, status: 200, body: mockStream })
      const result = await aiChat.sendChatMessageStream({
        messages: [{ role: 'user', content: 'hi' }],
        providerSlug: 'ollama'
      })
      expect(mockFetch).toHaveBeenCalledTimes(1)
      expect(result).toBe(mockStream)
    })

    it('无 providerSlug、provider=ollama 时调用 fetch SSE', async () => {
      const mockStream = new ReadableStream({
        start(c) {
          c.close()
        }
      })
      mockFetch.mockResolvedValueOnce({ ok: true, status: 200, body: mockStream })
      const result = await aiChat.sendChatMessageStream({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'ollama'
      })
      expect(mockFetch).toHaveBeenCalledTimes(1)
      const url = mockFetch.mock.calls[0][0] as string
      expect(url).toContain('/api/v1/ollama/chat/stream')
      expect(result).toBe(mockStream)
    })

    it('无 providerSlug、provider=openai 时走 /openai/chat/stream', async () => {
      const mockStream = new ReadableStream({
        start(c) {
          c.close()
        }
      })
      mockFetch.mockResolvedValueOnce({ ok: true, status: 200, body: mockStream })
      await aiChat.sendChatMessageStream({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'openai'
      })
      const url = mockFetch.mock.calls[0][0] as string
      expect(url).toContain('/openai/chat/stream')
    })

    it('enableRag + ollama 时走 /chat/rag/stream', async () => {
      const mockStream = new ReadableStream({
        start(c) {
          c.close()
        }
      })
      mockFetch.mockResolvedValueOnce({ ok: true, status: 200, body: mockStream })
      await aiChat.sendChatMessageStream({
        messages: [{ role: 'user', content: 'hi' }],
        provider: 'ollama',
        enableRag: true
      })
      const url = mockFetch.mock.calls[0][0] as string
      expect(url).toContain('/chat/rag/stream')
    })

    it('HTTP 错误时抛出异常', async () => {
      mockFetch.mockResolvedValueOnce({ ok: false, status: 503 })
      await expect(
        aiChat.sendChatMessageStream({ messages: [{ role: 'user', content: 'hi' }] })
      ).rejects.toThrow('AI Chat error: 503')
    })
  })

  describe('模型内存管理', () => {
    it('preloadModel 调用 POST /model/preload', async () => {
      mockClient.post.mockResolvedValueOnce({ status: 'ok', model: 'llama3' })
      const result = await aiChat.preloadModel('llama3')
      expect(mockClient.post).toHaveBeenCalledWith('/model/preload', { model: 'llama3' })
      expect(result.status).toBe('ok')
    })

    it('unloadModel 调用 POST /model/unload', async () => {
      mockClient.post.mockResolvedValueOnce({ status: 'ok', model: 'llama3' })
      const result = await aiChat.unloadModel('llama3')
      expect(mockClient.post).toHaveBeenCalledWith('/model/unload', { model: 'llama3' })
      expect(result.status).toBe('ok')
    })
  })

  it('sendAIMessage 是 sendChatMessage 的别名', () => {
    expect(aiChat.sendAIMessage).toBe(aiChat.sendChatMessage)
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// alerts.ts
// ═══════════════════════════════════════════════════════════════════════════════

describe('alerts.ts', () => {
  const { alertsApi } = alertsApiModule

  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('listRules', () => {
    it('调用 GET /rules', async () => {
      const rules = [{ id: '1', name: 'rule1' }]
      mockClient.req.mockResolvedValueOnce(rules)
      const result = await alertsApi.listRules()
      expect(mockClient.req).toHaveBeenCalledWith('/rules')
      expect(result).toEqual(rules)
    })
  })

  describe('createRule', () => {
    it('调用 POST /rules', async () => {
      const body: AlertRuleCreate = {
        name: 'rule1',
        metric: 'price',
        operator: '>',
        threshold: 100,
        frequency: 'realtime',
        channels: ['email'],
        enabled: true
      }
      mockClient.req.mockResolvedValueOnce({ id: '1', ...body })
      await alertsApi.createRule(body)
      expect(mockClient.req).toHaveBeenCalledWith('/rules', { method: 'POST', body })
    })
  })

  describe('updateRule', () => {
    it('调用 PUT /rules/:id', async () => {
      const body = { name: 'updated' }
      mockClient.req.mockResolvedValueOnce({ id: '1', name: 'updated' })
      await alertsApi.updateRule('1', body)
      expect(mockClient.req).toHaveBeenCalledWith('/rules/1', { method: 'PUT', body })
    })
  })

  describe('deleteRule', () => {
    it('调用 DELETE /rules/:id', async () => {
      mockClient.req.mockResolvedValueOnce({ deleted_id: '1' })
      const result = await alertsApi.deleteRule('1')
      expect(mockClient.req).toHaveBeenCalledWith('/rules/1', { method: 'DELETE' })
      expect(result.deleted_id).toBe('1')
    })
  })

  describe('toggleRule', () => {
    it('调用 PATCH /rules/:id/toggle', async () => {
      mockClient.req.mockResolvedValueOnce({ ok: true, id: '1', enabled: false })
      const result = await alertsApi.toggleRule('1')
      expect(mockClient.req).toHaveBeenCalledWith('/rules/1/toggle', { method: 'PATCH' })
      expect(result.enabled).toBe(false)
    })
  })

  describe('testRule', () => {
    it('调用 POST /rules/:id/test', async () => {
      mockClient.req.mockResolvedValueOnce({
        ok: true,
        triggered: true,
        current_value: 150,
        message: 'triggered'
      })
      const result = await alertsApi.testRule('1', 150)
      expect(mockClient.req).toHaveBeenCalledWith('/rules/1/test', {
        method: 'POST',
        body: { current_value: 150 }
      })
      expect(result.triggered).toBe(true)
    })
  })

  describe('getHistory', () => {
    it('默认 limit=100 offset=0', async () => {
      mockClient.req.mockResolvedValueOnce([])
      await alertsApi.getHistory()
      expect(mockClient.req).toHaveBeenCalledWith('/history?limit=100&offset=0')
    })

    it('自定义 limit/offset', async () => {
      mockClient.req.mockResolvedValueOnce([])
      await alertsApi.getHistory(50, 10)
      expect(mockClient.req).toHaveBeenCalledWith('/history?limit=50&offset=10')
    })
  })

  describe('clearHistory', () => {
    it('调用 DELETE /history', async () => {
      mockClient.req.mockResolvedValueOnce({ ok: true, message: 'cleared' })
      const result = await alertsApi.clearHistory()
      expect(mockClient.req).toHaveBeenCalledWith('/history', { method: 'DELETE' })
      expect(result.ok).toBe(true)
    })
  })

  describe('getSupportedMetrics', () => {
    it('调用 GET /metrics/supported', async () => {
      const metrics = [{ key: 'price', label: '价格', unit: 'CNY' }]
      mockClient.req.mockResolvedValueOnce(metrics)
      const result = await alertsApi.getSupportedMetrics()
      expect(mockClient.req).toHaveBeenCalledWith('/metrics/supported')
      expect(result).toEqual(metrics)
    })
  })

  describe('getChannelSettings', () => {
    it('调用 GET /channel-settings', async () => {
      const settings = { id: 1, smtp_host: 'smtp.test.com', smtp_port: 587 }
      mockClient.req.mockResolvedValueOnce(settings)
      const result = await alertsApi.getChannelSettings()
      expect(mockClient.req).toHaveBeenCalledWith('/channel-settings')
      expect(result.smtp_host).toBe('smtp.test.com')
    })
  })

  describe('updateChannelSettings', () => {
    it('调用 PUT /channel-settings', async () => {
      const body = { smtp_host: 'new.smtp.com' }
      mockClient.req.mockResolvedValueOnce({ id: 1, smtp_host: 'new.smtp.com' })
      await alertsApi.updateChannelSettings(body)
      expect(mockClient.req).toHaveBeenCalledWith('/channel-settings', { method: 'PUT', body })
    })
  })

  describe('testChannel', () => {
    it('调用 POST /channel-settings/test', async () => {
      mockClient.req.mockResolvedValueOnce({ ok: true, channel: 'email', results: [] })
      const result = await alertsApi.testChannel('email')
      expect(mockClient.req).toHaveBeenCalledWith('/channel-settings/test', {
        method: 'POST',
        body: { channel: 'email' }
      })
      expect(result.channel).toBe('email')
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// realtime.ts
// ═══════════════════════════════════════════════════════════════════════════════

describe('realtime.ts', () => {
  const { realtimeApi } = realtime

  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('subscribe', () => {
    it('调用 POST /realtime/ticks/subscribe', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ status: 'ok', message: 'subscribed' }))
      const result = await realtimeApi.subscribe('broker1', ['BTC', 'ETH'])
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/realtime/ticks/subscribe')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      const body = JSON.parse(mockAuthFetch.mock.calls[0][1].body)
      expect(body.broker_id).toBe('broker1')
      expect(body.symbols).toEqual(['BTC', 'ETH'])
      expect(result.status).toBe('ok')
    })
  })

  describe('unsubscribe', () => {
    it('调用 POST /realtime/ticks/unsubscribe', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ status: 'ok' }))
      const result = await realtimeApi.unsubscribe('broker1', ['BTC'])
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/realtime/ticks/unsubscribe')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      const body = JSON.parse(mockAuthFetch.mock.calls[0][1].body)
      expect(body.broker_id).toBe('broker1')
      expect(body.symbols).toEqual(['BTC'])
      expect(result.status).toBe('ok')
    })
  })

  describe('getTicks', () => {
    it('无参数时调用 GET /realtime/ticks', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ ticks: {} }))
      await realtimeApi.getTicks()
      const url = mockAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('/realtime/ticks')
      expect(url).not.toContain('?')
    })

    it('有 brokerId + symbol 时构造 query', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ tick: { symbol: 'BTC', price: 50000 } }))
      await realtimeApi.getTicks({ brokerId: 'b1', symbol: 'BTC' })
      const url = mockAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('broker_id=b1')
      expect(url).toContain('symbol=BTC')
    })
  })

  describe('getBatchTicks', () => {
    it('调用 GET /realtime/ticks/batch 并传入 broker_id + symbols', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ ticks: [{ symbol: 'BTC' }] }))
      const result = await realtimeApi.getBatchTicks('b1', ['BTC', 'ETH'])
      const url = mockAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('/realtime/ticks/batch')
      expect(url).toContain('broker_id=b1')
      expect(url).toContain('symbols=')
      expect(result.ticks).toHaveLength(1)
    })
  })

  describe('getHistorical', () => {
    it('构造 query 并返回历史K线', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({
          code: 200,
          data: {
            symbol: 'BTC',
            frequency: '1d',
            start_date: '2024-01-01',
            end_date: '2024-06-01',
            ticks: []
          },
          total: 0
        })
      )
      const result = await realtimeApi.getHistorical({
        symbol: 'BTC',
        startDate: '2024-01-01',
        endDate: '2024-06-01'
      })
      const url = mockAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('/realtime/ticks/historical')
      expect(url).toContain('symbol=BTC')
      expect(url).toContain('start_date=2024-01-01')
      expect(url).toContain('end_date=2024-06-01')
      expect(url).toContain('frequency=1d')
      expect(result.code).toBe(200)
    })

    it('有 brokerId 时传入 broker_id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: null, total: 0 }))
      await realtimeApi.getHistorical({
        symbol: 'BTC',
        startDate: '2024-01-01',
        endDate: '2024-06-01',
        brokerId: 'b1'
      })
      const url = mockAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('broker_id=b1')
    })

    it('自定义 frequency', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: null, total: 0 }))
      await realtimeApi.getHistorical({
        symbol: 'BTC',
        startDate: '2024-01-01',
        endDate: '2024-06-01',
        frequency: '1h'
      })
      const url = mockAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('frequency=1h')
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// data-center.ts
// ═══════════════════════════════════════════════════════════════════════════════

describe('data-center.ts - 字典类型', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchGetDictTypeList', () => {
    it('无参数调用 GET /types', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenter.fetchGetDictTypeList()
      expect(mockClient.get).toHaveBeenCalledWith('/types', {})
    })

    it('有筛选参数时构造 query', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenter.fetchGetDictTypeList({ name: '类型1', code: 'type1', status: '1' })
      expect(mockClient.get).toHaveBeenCalledWith('/types', {
        name: '类型1',
        code: 'type1',
        status: '1'
      })
    })
  })

  describe('addDictType', () => {
    it('调用 POST /types', async () => {
      mockClient.post.mockResolvedValueOnce({ id: '1' })
      await dataCenter.addDictType({ name: '类型1', code: 'type1' })
      expect(mockClient.post).toHaveBeenCalledWith('/types', { name: '类型1', code: 'type1' })
    })
  })

  describe('editDictType', () => {
    it('调用 PUT /types/:id', async () => {
      mockClient.put.mockResolvedValueOnce({ id: '1' })
      await dataCenter.editDictType('1', { name: 'updated' })
      expect(mockClient.put).toHaveBeenCalledWith('/types/1', { name: 'updated' })
    })
  })

  describe('deleteDictType', () => {
    it('调用 DELETE /types/:id', async () => {
      mockClient.del.mockResolvedValueOnce({})
      await dataCenter.deleteDictType('1')
      expect(mockClient.del).toHaveBeenCalledWith('/types/1')
    })
  })
})

describe('data-center.ts - 字典项', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchGetDictList', () => {
    it('有 typeId + status 时构造 query', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenter.fetchGetDictList({ typeId: '1', status: '1' })
      expect(mockClient.get).toHaveBeenCalledWith('/items', { type_id: '1', status: '1' })
    })
  })

  describe('fetchGetDictListByTypeId', () => {
    it('调用 GET /items?type_id=:id', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenter.fetchGetDictListByTypeId('1')
      expect(mockClient.get).toHaveBeenCalledWith('/items', { type_id: '1' })
    })
  })

  describe('addDict', () => {
    it('调用 POST /items', async () => {
      mockClient.post.mockResolvedValueOnce({ id: '1' })
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      await dataCenter.addDict({ label: '项1', value: 'val1', typeId: '1' } as any)
      expect(mockClient.post).toHaveBeenCalledWith('/items', {
        label: '项1',
        value: 'val1',
        typeId: '1'
      })
    })
  })

  describe('editDict', () => {
    it('调用 PUT /items/:id', async () => {
      mockClient.put.mockResolvedValueOnce({ id: '1' })
      await dataCenter.editDict('1', { label: 'updated' })
      expect(mockClient.put).toHaveBeenCalledWith('/items/1', { label: 'updated' })
    })
  })

  describe('deleteDict', () => {
    it('调用 DELETE /items/:id', async () => {
      mockClient.del.mockResolvedValueOnce({})
      await dataCenter.deleteDict('1')
      expect(mockClient.del).toHaveBeenCalledWith('/items/1')
    })
  })

  describe('deleteDictBatch', () => {
    it('调用 DELETE /items/batch', async () => {
      mockClient.req.mockResolvedValueOnce({})
      await dataCenter.deleteDictBatch(['1', '2'])
      expect(mockClient.req).toHaveBeenCalledWith('/items/batch', {
        method: 'DELETE',
        body: { ids: ['1', '2'] }
      })
    })
  })
})

describe('data-center.ts - SQL 控制台', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('executeSql', () => {
    it('调用 supabase.functions.invoke execute-sql', async () => {
      mockGetAccessToken.mockResolvedValueOnce('token-123')
      mockSupabase.functions.invoke.mockResolvedValueOnce({
        data: { columns: [], rows: [] },
        error: null
      })
      const result = await dataCenter.executeSql({ query: 'SELECT 1' })
      expect(mockGetAccessToken).toHaveBeenCalled()
      expect(mockSupabase.functions.invoke).toHaveBeenCalledWith(
        'execute-sql',
        expect.objectContaining({
          body: { query: 'SELECT 1' },
          headers: { Authorization: 'Bearer token-123' }
        })
      )
      expect(result.data).toEqual({ columns: [], rows: [] })
      expect(result.error).toBeNull()
    })

    it('token 为 null 时使用 anonKey', async () => {
      mockGetAccessToken.mockResolvedValueOnce(null)
      mockSupabase.functions.invoke.mockResolvedValueOnce({ data: null, error: null })
      await dataCenter.executeSql({ query: 'SELECT 1' })
      expect(mockSupabase.functions.invoke).toHaveBeenCalledWith(
        'execute-sql',
        expect.objectContaining({
          body: { query: 'SELECT 1' },
          headers: { Authorization: expect.stringContaining('Bearer ') }
        })
      )
    })

    it('异常时返回 data: null + error', async () => {
      mockSupabase.functions.invoke.mockRejectedValueOnce(new Error('invoke failed'))
      const result = await dataCenter.executeSql({ query: 'SELECT 1' })
      expect(result.data).toBeNull()
      expect(result.error).toBeDefined()
    })
  })

  describe('fetchDatabaseMetadata', () => {
    it('返回 fallback metadata', async () => {
      const result = await dataCenter.fetchDatabaseMetadata()
      expect(result).not.toBeNull()
      expect(result?.schemas).toEqual(['public'])
      expect(result?.tables).toEqual([])
    })
  })
})

describe('data-center.ts - 基础数据', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchBaseData', () => {
    it('无 dataKey 时抛出异常', async () => {
      await expect(dataCenter.fetchBaseData({})).rejects.toThrow('dataKey is required')
    })

    it('有 dataKey 时调用 GET /:dataKey', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenter.fetchBaseData({ dataKey: 'payment-banks' })
      expect(mockClient.get).toHaveBeenCalledWith('/payment-banks', {})
    })

    it('有分页参数时构造 query', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenter.fetchBaseData({ dataKey: 'countries', current: 2, size: 10, search: '牛' })
      expect(mockClient.get).toHaveBeenCalledWith('/countries', {
        current: '2',
        size: '10',
        search: '牛'
      })
    })

    it('payment_banks 别名映射为 payment-banks', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await dataCenter.fetchBaseData({ dataKey: 'payment_banks' })
      expect(mockClient.get).toHaveBeenCalledWith('/payment-banks', {})
    })
  })

  describe('saveBaseData', () => {
    it('调用 POST /save-item', async () => {
      mockClient.post.mockResolvedValueOnce({ id: '1' })
      await dataCenter.saveBaseData({ dataKey: 'countries', dataValue: '巴西' })
      expect(mockClient.post).toHaveBeenCalledWith('/save-item', {
        dataKey: 'countries',
        dataValue: '巴西'
      })
    })
  })
})

describe('data-center.ts - 附件管理', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchAttachmentList', () => {
    it('调用 responseHandle 并返回数据', async () => {
      mockResponseHandle.mockResolvedValueOnce([{ id: '1', originName: 'file.pdf' }])
      const result = await dataCenter.fetchAttachmentList({ originName: 'file' })
      expect(mockResponseHandle).toHaveBeenCalled()
      expect(result).toHaveLength(1)
    })
  })

  describe('deleteAttachment', () => {
    it('调用 responseHandle 删除', async () => {
      mockResponseHandle.mockResolvedValueOnce({ data: null, error: null, count: 1 })
      await dataCenter.deleteAttachment('1')
      expect(mockResponseHandle).toHaveBeenCalled()
    })
  })
})

describe('data-center.ts - 资源管理', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchGetResourceList', () => {
    it('调用 responseHandle 并返回数据', async () => {
      mockResponseHandle.mockResolvedValueOnce([{ id: '1', name: 'resource' }])
      const result = await dataCenter.fetchGetResourceList({ name: 'res' })
      expect(mockResponseHandle).toHaveBeenCalled()
      expect(result).toHaveLength(1)
    })
  })

  describe('deleteResource', () => {
    it('调用 responseHandle 删除', async () => {
      mockResponseHandle.mockResolvedValueOnce({ data: null, error: null, count: 1 })
      await dataCenter.deleteResource('1')
      expect(mockResponseHandle).toHaveBeenCalled()
    })
  })
})
