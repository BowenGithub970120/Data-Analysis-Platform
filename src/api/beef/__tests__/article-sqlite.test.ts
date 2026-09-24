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
import * as articleSqlite from '../article-sqlite'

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
