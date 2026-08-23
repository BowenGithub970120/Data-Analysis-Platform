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
import * as beefCrawler from '../beef-crawler'
import * as beefoData from '../beefo-data'
import * as articleSqlite from '../article-sqlite'

// ═══════════════════════════════════════════════════════════════════════════════
// beef-crawler.ts
// ═══════════════════════════════════════════════════════════════════════════════

describe('beef-crawler.ts', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchArticleStats', () => {
    it('调用 GET /stats', async () => {
      const stats = { total: 100, today_new: 5, source_count: 3 }
      mockClient.get.mockResolvedValueOnce(stats)
      const result = await beefCrawler.fetchArticleStats()
      expect(mockClient.get).toHaveBeenCalledWith('/stats')
      expect(result).toEqual(stats)
    })
  })

  describe('fetchCrawlerStatus', () => {
    it('调用 GET /status', async () => {
      const status = { running: true, state: 'crawling' }
      mockClient.get.mockResolvedValueOnce(status)
      const result = await beefCrawler.fetchCrawlerStatus()
      expect(mockClient.get).toHaveBeenCalledWith('/status')
      expect(result).toEqual(status)
    })
  })

  describe('fetchCrawlerProgress', () => {
    it('调用 GET /progress', async () => {
      const progress = { percent: 50 }
      mockClient.get.mockResolvedValueOnce(progress)
      await beefCrawler.fetchCrawlerProgress()
      expect(mockClient.get).toHaveBeenCalledWith('/progress')
    })
  })

  describe('fetchCrawlerLogs', () => {
    it('默认 limit=50 调用 GET /logs', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await beefCrawler.fetchCrawlerLogs()
      expect(mockClient.get).toHaveBeenCalledWith('/logs', { limit: '50' })
    })

    it('自定义 limit 传入 query', async () => {
      mockClient.get.mockResolvedValueOnce([])
      await beefCrawler.fetchCrawlerLogs(100)
      expect(mockClient.get).toHaveBeenCalledWith('/logs', { limit: '100' })
    })
  })

  describe('fetchSchedulerConfig', () => {
    it('调用 GET /schedule/config', async () => {
      mockClient.get.mockResolvedValueOnce({ enabled: true })
      await beefCrawler.fetchSchedulerConfig()
      expect(mockClient.get).toHaveBeenCalledWith('/schedule/config')
    })
  })

  describe('saveSchedulerConfig', () => {
    it('调用 POST /schedule/config', async () => {
      const config = { enabled: true, cron: '0 * * * *' }
      mockClient.post.mockResolvedValueOnce({ ok: true })
      await beefCrawler.saveSchedulerConfig(config)
      expect(mockClient.post).toHaveBeenCalledWith('/schedule/config', config)
    })
  })

  describe('triggerCrawl', () => {
    it('无参数时 POST 空 body', async () => {
      mockClient.post.mockResolvedValueOnce({ triggered: true })
      await beefCrawler.triggerCrawl()
      expect(mockClient.post).toHaveBeenCalledWith('/crawl', {})
    })

    it('有参数时 POST 参数 body', async () => {
      mockClient.post.mockResolvedValueOnce({ triggered: true })
      await beefCrawler.triggerCrawl({ source: 'wechat' })
      expect(mockClient.post).toHaveBeenCalledWith('/crawl', { source: 'wechat' })
    })
  })

  describe('stopCrawl', () => {
    it('调用 POST /stop', async () => {
      mockClient.post.mockResolvedValueOnce({ stopped: true })
      await beefCrawler.stopCrawl()
      expect(mockClient.post).toHaveBeenCalledWith('/stop')
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// beefo-data.ts（createRawApi）
// ═══════════════════════════════════════════════════════════════════════════════

describe('beefo-data.ts', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('getBeefoChinaProducts', () => {
    it('无参数调用 GET /products', async () => {
      const mockData = [{ id: 1, 供货类型: '现货' }]
      mockClient.get.mockResolvedValueOnce({ data: mockData, total: 1, page: 1, pageSize: 20 })
      const result = await beefoData.getBeefoChinaProducts()
      expect(mockClient.get).toHaveBeenCalledWith('/products', {})
      expect(result.data).toEqual(mockData)
      expect(result.total).toBe(1)
      expect(result.error).toBeNull()
    })

    it('有筛选参数时构造 query', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [], total: 0, page: 1, pageSize: 20 })
      await beefoData.getBeefoChinaProducts({
        page: 2,
        pageSize: 10,
        keyword: '牛肉',
        supplyType: '现货',
        sortBy: '价格',
        sortOrder: 'desc'
      })
      expect(mockClient.get).toHaveBeenCalledWith('/products', {
        page: '2',
        pageSize: '10',
        keyword: '牛肉',
        supplyType: '现货',
        sortBy: '价格',
        sortOrder: 'desc'
      })
    })

    it('返回数组格式时自动包装', async () => {
      const mockArr = [{ id: 1 }, { id: 2 }]
      mockClient.get.mockResolvedValueOnce(mockArr)
      const result = await beefoData.getBeefoChinaProducts()
      expect(result.data).toEqual(mockArr)
      expect(result.total).toBe(2)
    })

    it('异常时返回 error', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('network'))
      const result = await beefoData.getBeefoChinaProducts()
      expect(result.data).toEqual([])
      expect(result.error).toBe('network')
    })
  })

  describe('getBeefoChinaProductsCount', () => {
    it('返回 total 字段', async () => {
      mockClient.get.mockResolvedValueOnce({ total: 42 })
      const result = await beefoData.getBeefoChinaProductsCount()
      expect(result.data).toBe(42)
      expect(result.error).toBeNull()
    })

    it('返回 data 数组时取长度', async () => {
      mockClient.get.mockResolvedValueOnce({ data: [1, 2, 3] })
      const result = await beefoData.getBeefoChinaProductsCount()
      expect(result.data).toBe(3)
    })

    it('异常返回 0 + error', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('fail'))
      const result = await beefoData.getBeefoChinaProductsCount()
      expect(result.data).toBe(0)
      expect(result.error).toBe('fail')
    })
  })

  describe('getBeefoChinaProductById', () => {
    it('调用 GET /products/:id', async () => {
      mockClient.get.mockResolvedValueOnce({ id: 1 })
      const result = await beefoData.getBeefoChinaProductById(1)
      expect(mockClient.get).toHaveBeenCalledWith('/products/1')
      expect(result.data).toEqual({ id: 1 })
    })
  })

  describe('createBeefoChinaProduct', () => {
    it('调用 POST /products', async () => {
      const payload = {
        供货类型: '现货',
        产地: '巴西',
        部位: '牛腩',
        货币类型: 'CNY',
        更新时间: '2024-01-01'
      }
      mockClient.post.mockResolvedValueOnce({ id: 1 })
      const result = await beefoData.createBeefoChinaProduct(payload)
      expect(mockClient.post).toHaveBeenCalledWith('/products', payload)
      expect(result.data).toEqual({ id: 1 })
    })
  })

  describe('updateBeefoChinaProduct', () => {
    it('调用 PUT /products/:id', async () => {
      const payload = { 产地: '阿根廷' }
      mockClient.put.mockResolvedValueOnce({ id: 1 })
      const result = await beefoData.updateBeefoChinaProduct(1, payload)
      expect(mockClient.put).toHaveBeenCalledWith('/products/1', payload)
      expect(result.data).toEqual({ id: 1 })
    })
  })

  describe('deleteBeefoChinaProduct', () => {
    it('调用 DELETE /products/:id', async () => {
      mockClient.del.mockResolvedValueOnce({ ok: true })
      const result = await beefoData.deleteBeefoChinaProduct(1)
      expect(mockClient.del).toHaveBeenCalledWith('/products/1')
      expect(result.data).toEqual({ ok: true })
    })
  })

  describe('batchDeleteBeefoChinaProducts', () => {
    it('调用 POST /products/batch-delete', async () => {
      mockClient.post.mockResolvedValueOnce({ deleted: 3 })
      const result = await beefoData.batchDeleteBeefoChinaProducts([1, 2, 3])
      expect(mockClient.post).toHaveBeenCalledWith('/products/batch-delete', { ids: [1, 2, 3] })
      expect(result.data).toEqual({ deleted: 3 })
    })
  })

  describe('getBeefoChinaAllDistinctValues', () => {
    it('调用 GET /distinct-all 并映射中文字段', async () => {
      mockClient.get.mockResolvedValueOnce({
        供货类型: ['现货', '期货'],
        产地: ['巴西', '阿根廷'],
        部位: ['牛腩'],
        等级: ['A'],
        厂号: ['1234'],
        饲养方式: ['草饲'],
        货币类型: ['CNY'],
        更新时间: ['2024-01-01']
      })
      const result = await beefoData.getBeefoChinaAllDistinctValues()
      expect(mockClient.get).toHaveBeenCalledWith('/distinct-all')
      expect(result.data.supplyTypes).toEqual(['现货', '期货'])
      expect(result.data.locations).toEqual(['巴西', '阿根廷'])
      expect(result.data.parts).toEqual(['牛腩'])
      expect(result.data.grades).toEqual(['A'])
      expect(result.data.factoryNumbers).toEqual(['1234'])
      expect(result.data.feedingMethods).toEqual(['草饲'])
      expect(result.data.currencyTypes).toEqual(['CNY'])
      expect(result.data.updatedAtValues).toEqual(['2024-01-01'])
      expect(result.error).toBeNull()
    })

    it('异常时返回空数组', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('fail'))
      const result = await beefoData.getBeefoChinaAllDistinctValues()
      expect(result.data.supplyTypes).toEqual([])
      expect(result.error).toBe('fail')
    })
  })

  describe('getBeefoChinaDistinctValues', () => {
    it('从 allDistinctValues 中按字段提取', async () => {
      mockClient.get.mockResolvedValueOnce({
        供货类型: ['现货', '期货'],
        产地: ['巴西']
      })
      // getBeefoChinaAllDistinctValues 映射为英文 key（supplyTypes / locations / ...）
      const result = await beefoData.getBeefoChinaDistinctValues('supplyTypes')
      expect(result.data).toEqual(['现货', '期货'])
      expect(result.error).toBeNull()
    })

    it('字段不存在时返回空数组', async () => {
      mockClient.get.mockResolvedValueOnce({ 供货类型: ['现货'] })
      const result = await beefoData.getBeefoChinaDistinctValues('不存在')
      expect(result.data).toEqual([])
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// article-sqlite.ts（authFetch）
// ═══════════════════════════════════════════════════════════════════════════════

describe('article-sqlite.ts', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('fetchArticleList', () => {
    it('无参数调用并解析 data.data 数组', async () => {
      const articles = [{ id: '1', title: 'test' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { data: articles, total: 1 } }))
      const result = await articleSqlite.fetchArticleList()
      expect(result.list).toEqual(articles)
      expect(result.total).toBe(1)
    })

    it('有参数时构造 query string', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { list: [], total: 0 } }))
      await articleSqlite.fetchArticleList({
        page: 2,
        pageSize: 10,
        title: '牛',
        status: 'published'
      })
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      const calledUrl = mockAuthFetch.mock.calls[0][0] as string
      expect(calledUrl).toContain('current=2')
      expect(calledUrl).toContain('size=10')
      expect(calledUrl).toContain('title=')
      expect(calledUrl).toContain('status=published')
    })

    it('categories[0] 映射为 category 参数', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { list: [], total: 0 } }))
      await articleSqlite.fetchArticleList({ categories: ['市场分析'] })
      const calledUrl = mockAuthFetch.mock.calls[0][0] as string
      expect(calledUrl).toContain('category=')
    })

    it('直接返回数组时自动包装', async () => {
      const articles = [{ id: '1', title: 'test' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse(articles))
      const result = await articleSqlite.fetchArticleList()
      expect(result.list).toEqual(articles)
      expect(result.total).toBe(1)
    })
  })

  describe('fetchArticleDetail', () => {
    it('调用 GET /beef/articles/:id', async () => {
      const article = { id: '1', title: 'test' }
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: article }))
      const result = await articleSqlite.fetchArticleDetail('1')
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/1')
      expect(result).toEqual(article)
    })
  })

  describe('createArticle', () => {
    it('调用 POST /beef/articles', async () => {
      const article = { title: 'new', content: 'content' }
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { id: '1', ...article } }))
      const result = await articleSqlite.createArticle(article)
      expect(mockAuthFetch).toHaveBeenCalledTimes(1)
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.title).toBe('new')
    })
  })

  describe('updateArticle', () => {
    it('调用 PUT /beef/articles/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { id: '1', title: 'updated' } }))
      const result = await articleSqlite.updateArticle('1', { title: 'updated' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'PUT' })
      expect(result.title).toBe('updated')
    })
  })

  describe('deleteArticle', () => {
    it('调用 DELETE /beef/articles/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.deleteArticle('1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
    })

    it('HTTP 错误时抛出异常', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 404, statusText: 'Not Found' })
      )
      await expect(articleSqlite.deleteArticle('1')).rejects.toThrow('HTTP 404')
    })
  })

  describe('permanentDeleteArticle', () => {
    it('调用 DELETE /beef/articles/trash/:id', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.permanentDeleteArticle('1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/trash/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
    })
  })

  describe('restoreArticle', () => {
    it('调用 POST /beef/articles/trash/:id/restore', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.restoreArticle('1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/trash/1/restore')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
    })
  })

  describe('fetchArticleCategories', () => {
    it('返回数组', async () => {
      const cats = [{ id: '1', name: '市场分析' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: cats }))
      const result = await articleSqlite.fetchArticleCategories()
      expect(result).toEqual(cats)
    })

    it('非数组时返回空数组', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: null }))
      const result = await articleSqlite.fetchArticleCategories()
      expect(result).toEqual([])
    })
  })

  describe('fetchFilterOptions', () => {
    it('返回 years/authors/sources', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ data: { years: ['2024'], authors: ['张三'], sources: ['来源'] } })
      )
      const result = await articleSqlite.fetchFilterOptions()
      expect(result.years).toEqual(['2024'])
      expect(result.authors).toEqual(['张三'])
      expect(result.sources).toEqual(['来源'])
    })

    it('无数据时返回空数组', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: null }))
      const result = await articleSqlite.fetchFilterOptions()
      expect(result.years).toEqual([])
      expect(result.authors).toEqual([])
      expect(result.sources).toEqual([])
    })
  })

  describe('文章分类 CRUD', () => {
    it('createCategory 调用 POST', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { id: '1', name: 'cat' } }))
      const result = await articleSqlite.createCategory({ name: 'cat' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/categories')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.name).toBe('cat')
    })

    it('updateCategory 调用 PUT', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { id: '1', name: 'updated' } }))
      await articleSqlite.updateCategory('1', { name: 'updated' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/categories/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'PUT' })
    })

    it('deleteCategory 调用 DELETE', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.deleteCategory('1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/categories/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
    })
  })

  describe('文章标签 CRUD', () => {
    it('fetchArticleTags 返回数组', async () => {
      const tags = [{ id: '1', name: '标签' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: tags }))
      const result = await articleSqlite.fetchArticleTags()
      expect(result).toEqual(tags)
    })

    it('createTag 调用 POST', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { id: '1', name: 'tag' } }))
      const result = await articleSqlite.createTag({ name: 'tag' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/tags')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
      expect(result.name).toBe('tag')
    })

    it('updateTag 调用 PUT', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { id: '1', name: 'updated' } }))
      await articleSqlite.updateTag('1', { name: 'updated' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/tags/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'PUT' })
    })

    it('deleteTag 调用 DELETE', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.deleteTag('1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/tags/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
    })
  })

  describe('文章评论', () => {
    it('fetchArticleComments 返回数组', async () => {
      const comments = [{ id: '1', content: 'good' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: comments }))
      const result = await articleSqlite.fetchArticleComments('art1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/comments/art1')
      expect(result).toEqual(comments)
    })

    it('createComment 调用 POST', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: { id: '1', content: 'good' } }))
      await articleSqlite.createComment({ content: 'good', author: '张三' })
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/comments')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
    })

    it('deleteComment 调用 DELETE', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.deleteComment('1')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/comments/1')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
    })
  })

  describe('回收站', () => {
    it('fetchRecycleBin 返回列表和总数', async () => {
      const articles = [{ id: '1', title: 'deleted' }]
      mockAuthFetch.mockResolvedValueOnce(makeResponse({ data: articles }))
      const result = await articleSqlite.fetchRecycleBin()
      expect(result.list).toEqual(articles)
      expect(result.total).toBe(1)
    })

    it('clearRecycleBin 调用 DELETE', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.clearRecycleBin()
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/trash')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'DELETE' })
    })
  })

  describe('fetchArticleStatistics', () => {
    it('返回统计数据', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({ data: { total: 100, published: 80, draft: 15, archived: 5 } })
      )
      const result = await articleSqlite.fetchArticleStatistics()
      expect(result.total).toBe(100)
      expect(result.published).toBe(80)
      expect(result.draft).toBe(15)
      expect(result.archived).toBe(5)
      expect(result.deleted).toBe(0)
    })

    it('异常时返回全零', async () => {
      mockAuthFetch.mockResolvedValueOnce(
        makeResponse({}, { ok: false, status: 500, statusText: 'Server Error' })
      )
      const result = await articleSqlite.fetchArticleStatistics()
      expect(result.total).toBe(0)
      expect(result.published).toBe(0)
    })
  })

  describe('updateArticleAuthor', () => {
    it('调用 POST /beef/articles/update-author', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.updateArticleAuthor('old', 'new')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/update-author')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
    })
  })

  describe('updateCommentAuthor', () => {
    it('调用 POST /beef/articles/comments/update-author', async () => {
      mockAuthFetch.mockResolvedValueOnce(makeResponse({}))
      await articleSqlite.updateCommentAuthor('old', 'new')
      expect(mockAuthFetch.mock.calls[0][0]).toContain('/beef/articles/comments/update-author')
      expect(mockAuthFetch.mock.calls[0][1]).toMatchObject({ method: 'POST' })
    })
  })
})

// ═══════════════════════════════════════════════════════════════════════════════
// beef-cattle.ts（authFetch 直接调用）
// ═══════════════════════════════════════════════════════════════════════════════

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
