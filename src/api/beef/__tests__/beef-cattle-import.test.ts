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

describe('beef-cattle.ts - 文章抓取', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchBeefArticles', () => {
    it('无参数调用 GET /beef/articles', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ code: 200, data: { items: [{ id: 1, title: 'test' }], total: 1 } })
      )
      const result = await beefCattle.fetchBeefArticles()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles')
      expect(result.list).toHaveLength(1)
      expect(result.total).toBe(1)
    })

    it('有参数时构造 query string', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ code: 200, data: { items: [], total: 0 } })
      )
      await beefCattle.fetchBeefArticles({
        page: 2,
        pageSize: 10,
        keyword: '牛',
        source: '微信',
        category: '市场',
        product_type: '牛肉',
        date_from: '2024-01-01',
        date_to: '2024-12-31'
      })
      const url = mockAuthFetch.mock.calls[0][0] as string
      expect(url).toContain('page=2')
      expect(url).toContain('page_size=10')
      expect(url).toContain('keyword=')
      expect(url).toContain('source=')
      expect(url).toContain('category=')
      expect(url).toContain('product_type=')
      expect(url).toContain('date_from=')
      expect(url).toContain('date_to=')
    })

    it('data 为 null 时返回空列表', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: null }))
      const result = await beefCattle.fetchBeefArticles()
      expect(result.list).toEqual([])
      expect(result.total).toBe(0)
    })
  })

  describe('deleteBeefArticle', () => {
    it('调用 DELETE /beef/articles/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ message: '已删除' }))
      const result = await beefCattle.deleteBeefArticle(1)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
      expect(result.message).toBe('已删除')
    })

    it('HTTP 错误时抛出异常', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      await expect(beefCattle.deleteBeefArticle(1)).rejects.toThrow('HTTP 500')
    })
  })

  describe('batchDeleteArticles', () => {
    it('调用 POST /beef/articles/batch-delete', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: { deleted: 3 } }))
      const result = await beefCattle.batchDeleteArticles([1, 2, 3])
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/batch-delete')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
      expect(result.data?.deleted).toBe(3)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.batchDeleteArticles([1, 2, 3])
      expect(result.code).toBe(-1)
    })
  })

  describe('getFilterOptions', () => {
    it('调用 GET /beef/articles/filter-options', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({
          code: 200,
          data: { source: ['微信'], category: ['市场'], product_type: ['牛肉'] }
        })
      )
      const result = await beefCattle.getFilterOptions()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/filter-options')
      expect(result.code).toBe(200)
      expect(result.data.source).toEqual(['微信'])
    })

    it('异常时返回 code: -1 + 空数组', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.getFilterOptions()
      expect(result.code).toBe(-1)
      expect(result.data.source).toEqual([])
      expect(result.data.category).toEqual([])
      expect(result.data.product_type).toEqual([])
    })
  })
})

describe('beef-cattle.ts - 海关监听（cifer-monitor）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('getMonitorEnterprises 调用 GET /cifer-monitor/enterprises', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: [] }))
    await beefCattle.getMonitorEnterprises()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/enterprises')
  })

  it('getMonitorStatus 调用 GET /cifer-monitor/status', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: {} }))
    await beefCattle.getMonitorStatus()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/status')
  })

  it('getMonitorScheduleConfig 调用 GET /cifer-monitor/schedule/config', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: {} }))
    await beefCattle.getMonitorScheduleConfig()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/schedule/config')
  })

  it('saveMonitorScheduleConfig 调用 POST /cifer-monitor/schedule/config', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.saveMonitorScheduleConfig({ enabled: true })
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/schedule/config')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('triggerMonitor 无参数调用 POST /cifer-monitor/crawl 空 body', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.triggerMonitor()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/crawl')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('triggerMonitor 有参数时传入 spider', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.triggerMonitor('spider1')
    expect(mockAuthFetch.mock.calls[0][1].body).toContain('spider')
    expect(mockAuthFetch.mock.calls[0][1].body).toContain('spider1')
  })

  it('cancelMonitor 调用 POST /cifer-monitor/cancel', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.cancelMonitor()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/cancel')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('getMonitorFilterOptions 调用 GET /cifer-monitor/filter-options', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: {} }))
    await beefCattle.getMonitorFilterOptions()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/filter-options')
  })

  it('deleteMonitorEnterprises 调用 POST /cifer-monitor/enterprises/batch-delete', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.deleteMonitorEnterprises([1, 2])
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/enterprises/batch-delete')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('clearMonitorChangeRecords 无参数调用 POST 空 body', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.clearMonitorChangeRecords()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/cifer-monitor/change-records/clear')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('clearMonitorChangeRecords 有参数时传入 source', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.clearMonitorChangeRecords('cifer')
    expect(mockAuthFetch.mock.calls[0][1].body).toContain('source')
    expect(mockAuthFetch.mock.calls[0][1].body).toContain('cifer')
  })
})

describe('beef-cattle.ts - 输华肉类（meat-import）', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('getMeatMonitorEnterprises 调用 GET /meat-import/enterprises', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: [] }))
    await beefCattle.getMeatMonitorEnterprises()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/enterprises')
  })

  it('getMeatMonitorStatus 调用 GET /meat-import/status', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: {} }))
    await beefCattle.getMeatMonitorStatus()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/status')
  })

  it('triggerMeatMonitor 调用 POST /meat-import/crawl', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.triggerMeatMonitor()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/crawl')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('cancelMeatMonitor 调用 POST /meat-import/cancel', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.cancelMeatMonitor()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/cancel')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('getMeatMonitorFilterOptions 调用 GET /meat-import/filter-options', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: {} }))
    await beefCattle.getMeatMonitorFilterOptions()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/filter-options')
  })

  it('getMeatScheduleConfig 调用 GET /meat-import/schedule/config', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: {} }))
    await beefCattle.getMeatScheduleConfig()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/schedule/config')
  })

  it('saveMeatScheduleConfig 调用 POST /meat-import/schedule/config', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.saveMeatScheduleConfig({ enabled: true })
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/schedule/config')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('deleteMeatMonitorEnterprises 调用 POST /meat-import/enterprises/batch-delete', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.deleteMeatMonitorEnterprises([1, 2])
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/enterprises/batch-delete')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })

  it('clearMeatMonitorChangeRecords 调用 POST /meat-import/change-records/clear', async () => {
    mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
    await beefCattle.clearMeatMonitorChangeRecords()
    expect(mockAuthFetch.mock.calls[0][0]).toContain('/meat-import/change-records/clear')
    expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
  })
})

describe('beef-cattle.ts - 爬虫定时配置 & 翻译', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getSpiderSchedules', () => {
    it('调用 GET /article-crawler/schedule/spiders', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200, data: [{ name: 'spider1' }] }))
      const result = await beefCattle.getSpiderSchedules()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/article-crawler/schedule/spiders')
      expect(result.code).toBe(200)
      expect(result.data).toHaveLength(1)
    })

    it('异常时返回 code: -1 + 空数组', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.getSpiderSchedules()
      expect(result.code).toBe(-1)
      expect(result.data).toEqual([])
    })
  })

  describe('updateSpiderSchedule', () => {
    it('调用 POST /article-crawler/schedule/spiders/:name', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.updateSpiderSchedule('spider1', true, 6)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/article-crawler/schedule/spiders/spider1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.updateSpiderSchedule('spider1', true, 6)
      expect(result.code).toBe(-1)
    })
  })

  describe('initSpiderSchedules', () => {
    it('调用 POST /article-crawler/schedule/spiders/init', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.initSpiderSchedules(12)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/article-crawler/schedule/spiders/init')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('默认 defaultHours=6', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      await beefCattle.initSpiderSchedules()
      expect(mockAuthFetch.mock.calls[0][1].body).toContain('6')
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.initSpiderSchedules()
      expect(result.code).toBe(-1)
    })
  })

  describe('getTranslateStatus', () => {
    it('调用 GET /translate/status', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ code: 200, data: { configured: true, baidu: true, tencent: false } })
      )
      const result = await beefCattle.getTranslateStatus()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/translate/status')
      expect(result.code).toBe(200)
      expect(result.data?.configured).toBe(true)
    })

    it('异常时返回 code: -1 + 默认值', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.getTranslateStatus()
      expect(result.code).toBe(-1)
      expect(result.data?.configured).toBe(false)
    })
  })

  describe('getTranslateConfig', () => {
    it('调用 GET /translate/config', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({
          code: 200,
          data: {
            engine: 'baidu',
            baidu_app_id: 'app',
            baidu_secret: 'sec',
            tencent_secret_id: '',
            tencent_secret_key: ''
          }
        })
      )
      const result = await beefCattle.getTranslateConfig()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/translate/config')
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.getTranslateConfig()
      expect(result.code).toBe(-1)
    })
  })

  describe('saveTranslateConfig', () => {
    it('调用 POST /translate/config', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ code: 200 }))
      const result = await beefCattle.saveTranslateConfig({ engine: 'baidu' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/translate/config')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.code).toBe(200)
    })

    it('异常时返回 code: -1 + msg', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Error' })
      )
      const result = await beefCattle.saveTranslateConfig({ engine: 'baidu' })
      expect(result.code).toBe(-1)
      expect(result.msg).toBeTruthy()
    })
  })
})
