/**
 * src/api/beef 模块 API 测试
 *
 * 覆盖：beef-cattle, beef-crawler, beefo-data, article-sqlite
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *  - mock @/utils/http/auth-fetch 的 authFetch，返回 mock Response
 *  - mock 辅助工具（logger / getErrorMessage）
 *  - 验证请求构造（method + path + params + body）和响应处理
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock 客户端（必须用 vi.hoisted 提升，避免 vi.mock 工厂引用未初始化变量）──
const { mockClient, mockAuthFetch } = vi.hoisted(() => {
  const mockClient = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
    req: vi.fn()
  }
  const mockAuthFetch = vi.fn()
  return { mockClient, mockAuthFetch }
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
    blob: async () => new Blob([JSON.stringify(body)])
  } as unknown as Response
}

vi.mock('@/utils/http/auth-fetch', () => ({
  authFetch: mockAuthFetch
}))

// ── mock 辅助工具 ─────────────────────────────────────────────────────────────
vi.mock('@/utils/logger', () => ({
  logger: { error: vi.fn(), warn: vi.fn(), info: vi.fn(), debug: vi.fn() }
}))

vi.mock('@/utils/error', () => ({
  getErrorMessage: vi.fn((e: unknown) => (e instanceof Error ? e.message : String(e)))
}))

// ── 导入被测模块 ──────────────────────────────────────────────────────────────
import * as beefCattle from '../beef-cattle'

describe('beef-cattle.ts - 爬虫控制', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchCrawlerStatus', () => {
    it('调用 GET /article-crawler/status', async () => {
      const status = { running: true, message: 'ok' }
      mockAuthFetch.mockResolvedValueOnce(makeResponse(status))
      const result = await beefCattle.fetchCrawlerStatus()
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      const [url, opts] = mockAuthFetch.mock.calls[0]
      expect(url).toContain('/article-crawler/status')
      expect(opts).toMatchObject({ withAuth: false })
      expect(result).toEqual(status)
    })

    it('HTTP 错误时抛出异常', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Server Error' })
      )
      await expect(beefCattle.fetchCrawlerStatus()).rejects.toThrow('HTTP 500')
    })
  })

  describe('startCrawler', () => {
    it('调用 POST /article-crawler/crawl 并提取 msg', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ code: 200, data: { triggered: true, msg: '爬虫已启动' } })
      )
      const result = await beefCattle.startCrawler()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/article-crawler/crawl')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.message).toBe('爬虫已启动')
    })

    it('data.msg 缺失时使用默认消息', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.startCrawler()
      expect(result.message).toBe('已触发')
    })
  })

  describe('stopCrawler', () => {
    it('调用 POST /article-crawler/stop 并提取 msg', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ code: 200, data: { stopped: true, msg: '已停止' } })
      )
      const result = await beefCattle.stopCrawler()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/article-crawler/stop')
      expect(result.message).toBe('已停止')
    })

    it('data.msg 缺失时使用默认消息', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.stopCrawler()
      expect(result.message).toBe('已请求停止')
    })
  })

  describe('getCrawlProgress', () => {
    it('调用 GET /article-crawler/progress', async () => {
      const progress = { percent: 50 }
      mockAuthFetch.mockResolvedValueOnce(makeResponse(progress))
      const result = await beefCattle.getCrawlProgress()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/article-crawler/progress')
      expect(result).toEqual(progress)
    })
  })

  describe('getCrawlLogs', () => {
    it('默认 limit=10', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse([]))
      await beefCattle.getCrawlLogs()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('limit=10')
    })

    it('自定义 limit', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse([]))
      await beefCattle.getCrawlLogs(50)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('limit=50')
    })
  })

  describe('setCrawlerSchedule', () => {
    it('返回兼容消息（不调用 API）', async () => {
      const result = await beefCattle.setCrawlerSchedule('0 * * * *')
      expect(mockAuthFetch).not.toHaveBeenCalled()
      expect(result.message).toContain('系统设置')
    })
  })

  describe('getCrawlerSchedule', () => {
    it('返回空配置（不调用 API）', async () => {
      const result = await beefCattle.getCrawlerSchedule()
      expect(mockAuthFetch).not.toHaveBeenCalled()
      expect(result.cron).toBe('')
      expect(result.enabled).toBe(false)
    })
  })
})

describe('beef-cattle.ts - 微信相关', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchWechatAccounts', () => {
    it('调用 GET /wechat/accounts 并提取 data', async () => {
      const accounts = [{ id: 1, name: '公众号1' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: accounts }))
      const result = await beefCattle.fetchWechatAccounts()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/wechat/accounts')
      expect(result).toEqual(accounts)
    })

    it('data 为 null 时回退到 res 本身', async () => {
      const accounts = [{ id: 1, name: '公众号1' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse(accounts))
      const result = await beefCattle.fetchWechatAccounts()
      expect(result).toEqual(accounts)
    })
  })

  describe('getWechatConfig', () => {
    it('调用 GET /wechat/config', async () => {
      const config = { cookie: 'abc', token: 'xyz' }
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: config }))
      const result = await beefCattle.getWechatConfig()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/wechat/config')
      expect(result.data).toEqual(config)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.getWechatConfig()
      expect(result.code).toBe(-1)
    })
  })

  describe('saveWechatConfig', () => {
    it('调用 POST /wechat/config', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.saveWechatConfig('cookie', 'token')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/wechat/config')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.saveWechatConfig('cookie', 'token')
      expect(result.code).toBe(-1)
    })
  })

  describe('testWechatConfig', () => {
    it('调用 POST /wechat/test', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.testWechatConfig()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/wechat/test')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })
  })

  describe('addWechatAccount', () => {
    it('调用 POST /wechat/accounts', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { id: 1 } }))
      const result = await beefCattle.addWechatAccount('公众号', 'gh_123')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/wechat/accounts')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1 + msg', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.addWechatAccount('公众号', 'gh_123')
      expect(result.code).toBe(-1)
      expect(result.msg).toBeTruthy()
    })
  })

  describe('deleteWechatAccount', () => {
    it('调用 DELETE /wechat/accounts/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.deleteWechatAccount(1)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/wechat/accounts/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.deleteWechatAccount(1)
      expect(result.code).toBe(-1)
    })
  })

  describe('toggleWechatAccount', () => {
    it('调用 POST /wechat/accounts/:id/toggle', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.toggleWechatAccount(1, true)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/wechat/accounts/1/toggle')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.toggleWechatAccount(1, true)
      expect(result.code).toBe(-1)
    })
  })
})

describe('beef-cattle.ts - 过滤配置', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchFilterConfigs', () => {
    it('调用 GET /filter/groups 并提取 data', async () => {
      const configs = [{ id: 1, name: '组1', rules: [] }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: configs }))
      const result = await beefCattle.fetchFilterConfigs()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/groups')
      expect(result).toEqual(configs)
    })
  })

  describe('getFilterGroups', () => {
    it('调用 GET /filter/groups', async () => {
      const configs = [{ id: 1, name: '组1', rules: [] }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: configs }))
      const result = await beefCattle.getFilterGroups()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/groups')
      expect(result.code).toBe(200)
      expect(result.data).toEqual(configs)
    })

    it('异常时返回 code: -1 + 空数组', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.getFilterGroups()
      expect(result.code).toBe(-1)
      expect(result.data).toEqual([])
    })
  })

  describe('getFilterRules', () => {
    it('调用 GET /filter/spiders', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { configs: [] } }))
      const result = await beefCattle.getFilterRules()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/spiders')
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.getFilterRules()
      expect(result.code).toBe(-1)
    })
  })

  describe('createFilterGroup', () => {
    it('调用 POST /filter/groups', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { id: 1 } }))
      const result = await beefCattle.createFilterGroup({ name: '组1', rules: [] })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/groups')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.createFilterGroup({ name: '组1', rules: [] })
      expect(result.code).toBe(-1)
    })
  })

  describe('updateFilterGroup', () => {
    it('调用 PUT /filter/groups/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.updateFilterGroup(1, { name: 'updated' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/groups/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'PUT' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.updateFilterGroup(1, { name: 'updated' })
      expect(result.code).toBe(-1)
    })
  })

  describe('deleteFilterGroup', () => {
    it('调用 DELETE /filter/groups/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.deleteFilterGroup(1)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/groups/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.deleteFilterGroup(1)
      expect(result.code).toBe(-1)
    })
  })

  describe('updateSpiderFilterConfig', () => {
    it('调用 PUT /filter/spiders/:name', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.updateSpiderFilterConfig('spider1', { rules: [] })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/spiders/spider1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'PUT' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.updateSpiderFilterConfig('spider1', { rules: [] })
      expect(result.code).toBe(-1)
    })
  })

  describe('previewFilter', () => {
    it('调用 POST /filter/preview', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.previewFilter('标题', 'spider1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/preview')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.previewFilter('标题')
      expect(result.code).toBe(-1)
    })
  })

  describe('AI 分类器', () => {
    it('getAiClassifierStatus 调用 GET /filter/ai/status', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.getAiClassifierStatus()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/ai/status')
      expect(result.code).toBe(200)
    })

    it('saveAiConfig 调用 POST /filter/ai/config', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.saveAiConfig({ model: 'gpt' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/ai/config')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('testAiClassifier 调用 POST /filter/ai/test', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.testAiClassifier('标题')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/ai/test')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })
  })

  describe('saveFilterConfig', () => {
    it('调用 POST /filter/groups 并提取 data', async () => {
      const config = { name: '组1', rules: [] }
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { id: 1, ...config } }))
      const result = await beefCattle.saveFilterConfig(config)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/groups')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.id).toBe(1)
    })
  })

  describe('deleteFilterConfig', () => {
    it('调用 DELETE /filter/groups/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ message: '已删除' }))
      const result = await beefCattle.deleteFilterConfig(1)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/filter/groups/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
      expect(result.message).toBe('已删除')
    })

    it('HTTP 错误时抛出异常', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      await expect(beefCattle.deleteFilterConfig(1)).rejects.toThrow('HTTP 500')
    })
  })
})
