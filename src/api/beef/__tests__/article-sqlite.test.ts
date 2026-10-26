/**
 * src/api/beef 模块 API 测试
 *
 * 覆盖：article-sqlite
 *
 * 策略：
 *  - mock @/utils/http/api-base 的 createApi / createRawApi，返回同一个 mock 客户端
 *    （2026-10-26 更新：article-sqlite.ts 实现已迁移到 createApi/createRawApi 封装，
 *    不再直接调用 authFetch —— 断言相应从 mockAuthFetch 改为 mockClient.*）
 *  - mock 辅助工具（logger / getErrorMessage）
 *  - 验证请求构造（method + path + params + body）和响应处理
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── 共享 mock 客户端（必须用 vi.hoisted 提升，避免 vi.mock 工厂引用未初始化变量）──
const { mockClient } = vi.hoisted(() => {
  const mockClient = {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    del: vi.fn(),
    req: vi.fn()
  }
  return { mockClient }
})

vi.mock('@/utils/http/api-base', () => ({
  createApi: vi.fn(() => mockClient),
  createRawApi: vi.fn(() => mockClient)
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
      // rawApi.get 返回原始 JSON（不自动解包 data），实现内部自行适配
      mockClient.get.mockResolvedValueOnce({ data: { data: articles, total: 1 } })
      const result = await articleSqlite.fetchArticleList()
      expect(mockClient.get).toHaveBeenCalledWith('/beef/articles/', {})
      expect(result.list).toEqual(articles)
      expect(result.total).toBe(1)
    })

    it('有参数时构造 query 参数对象', async () => {
      mockClient.get.mockResolvedValueOnce({ data: { list: [], total: 0 } })
      await articleSqlite.fetchArticleList({
        page: 2,
        pageSize: 10,
        title: '牛',
        status: 'published'
      })
      expect(mockClient.get).toHaveBeenCalledTimes(1)
      expect(mockClient.get).toHaveBeenCalledWith('/beef/articles/', {
        current: 2,
        size: 10,
        title: '牛',
        status: 'published'
      })
    })

    it('categories[0] 映射为 category 参数', async () => {
      mockClient.get.mockResolvedValueOnce({ data: { list: [], total: 0 } })
      await articleSqlite.fetchArticleList({ categories: ['市场分析'] })
      expect(mockClient.get).toHaveBeenCalledWith('/beef/articles/', { category: '市场分析' })
    })

    it('直接返回数组时自动包装', async () => {
      const articles = [{ id: '1', title: 'test' }]
      mockClient.get.mockResolvedValueOnce(articles)
      const result = await articleSqlite.fetchArticleList()
      expect(result.list).toEqual(articles)
      expect(result.total).toBe(1)
    })
  })

  describe('fetchArticleDetail', () => {
    it('调用 GET /beef/articles/:id', async () => {
      const article = { id: '1', title: 'test' }
      // createApi 自动提取 data，mockClient.get 直接返回解包后的值
      mockClient.get.mockResolvedValueOnce(article)
      const result = await articleSqlite.fetchArticleDetail('1')
      expect(mockClient.get).toHaveBeenCalledTimes(1)
      expect(mockClient.get).toHaveBeenCalledWith('/beef/articles/1')
      expect(result).toEqual(article)
    })
  })

  describe('createArticle', () => {
    it('调用 POST /beef/articles', async () => {
      const article = { title: 'new', content: 'content' }
      mockClient.post.mockResolvedValueOnce({ id: '1', ...article })
      const result = await articleSqlite.createArticle(article)
      expect(mockClient.post).toHaveBeenCalledTimes(1)
      expect(mockClient.post).toHaveBeenCalledWith('/beef/articles', article)
      expect(result.title).toBe('new')
    })
  })

  describe('updateArticle', () => {
    it('调用 PUT /beef/articles/:id', async () => {
      mockClient.put.mockResolvedValueOnce({ id: '1', title: 'updated' })
      const result = await articleSqlite.updateArticle('1', { title: 'updated' })
      expect(mockClient.put).toHaveBeenCalledWith('/beef/articles/1', { title: 'updated' })
      expect(result.title).toBe('updated')
    })
  })

  describe('deleteArticle', () => {
    it('调用 DELETE /beef/articles/:id', async () => {
      mockClient.del.mockResolvedValueOnce(undefined)
      await articleSqlite.deleteArticle('1')
      expect(mockClient.del).toHaveBeenCalledWith('/beef/articles/1')
    })

    it('HTTP 错误时抛出异常', async () => {
      mockClient.del.mockRejectedValueOnce(new Error('HTTP 404'))
      await expect(articleSqlite.deleteArticle('1')).rejects.toThrow('HTTP 404')
    })
  })

  describe('permanentDeleteArticle', () => {
    it('调用 DELETE /beef/articles/trash/:id', async () => {
      mockClient.del.mockResolvedValueOnce(undefined)
      await articleSqlite.permanentDeleteArticle('1')
      expect(mockClient.del).toHaveBeenCalledWith('/beef/articles/trash/1')
    })
  })

  describe('restoreArticle', () => {
    it('调用 POST /beef/articles/trash/:id/restore', async () => {
      mockClient.post.mockResolvedValueOnce(undefined)
      await articleSqlite.restoreArticle('1')
      expect(mockClient.post).toHaveBeenCalledWith('/beef/articles/trash/1/restore')
    })
  })

  describe('fetchArticleCategories', () => {
    it('返回数组', async () => {
      const cats = [{ id: '1', name: '市场分析' }]
      mockClient.get.mockResolvedValueOnce(cats)
      const result = await articleSqlite.fetchArticleCategories()
      expect(result).toEqual(cats)
    })

    it('非数组时返回空数组', async () => {
      mockClient.get.mockResolvedValueOnce(null)
      const result = await articleSqlite.fetchArticleCategories()
      expect(result).toEqual([])
    })
  })

  describe('fetchFilterOptions', () => {
    it('返回 years/authors/sources', async () => {
      mockClient.get.mockResolvedValueOnce({
        years: ['2024'],
        authors: ['张三'],
        sources: ['来源']
      })
      const result = await articleSqlite.fetchFilterOptions()
      expect(result.years).toEqual(['2024'])
      expect(result.authors).toEqual(['张三'])
      expect(result.sources).toEqual(['来源'])
    })

    it('无数据时返回空数组', async () => {
      mockClient.get.mockResolvedValueOnce(null)
      const result = await articleSqlite.fetchFilterOptions()
      expect(result.years).toEqual([])
      expect(result.authors).toEqual([])
      expect(result.sources).toEqual([])
    })
  })

  describe('文章分类 CRUD', () => {
    it('createCategory 调用 POST', async () => {
      mockClient.post.mockResolvedValueOnce({ id: '1', name: 'cat' })
      const result = await articleSqlite.createCategory({ name: 'cat' })
      expect(mockClient.post).toHaveBeenCalledWith('/beef/articles/categories', { name: 'cat' })
      expect(result.name).toBe('cat')
    })

    it('updateCategory 调用 PUT', async () => {
      mockClient.put.mockResolvedValueOnce({ id: '1', name: 'updated' })
      await articleSqlite.updateCategory('1', { name: 'updated' })
      expect(mockClient.put).toHaveBeenCalledWith('/beef/articles/categories/1', {
        name: 'updated'
      })
    })

    it('deleteCategory 调用 DELETE', async () => {
      mockClient.del.mockResolvedValueOnce(undefined)
      await articleSqlite.deleteCategory('1')
      expect(mockClient.del).toHaveBeenCalledWith('/beef/articles/categories/1')
    })
  })

  describe('文章标签 CRUD', () => {
    it('fetchArticleTags 返回数组', async () => {
      const tags = [{ id: '1', name: '标签' }]
      mockClient.get.mockResolvedValueOnce(tags)
      const result = await articleSqlite.fetchArticleTags()
      expect(result).toEqual(tags)
    })

    it('createTag 调用 POST', async () => {
      mockClient.post.mockResolvedValueOnce({ id: '1', name: 'tag' })
      const result = await articleSqlite.createTag({ name: 'tag' })
      expect(mockClient.post).toHaveBeenCalledWith('/beef/articles/tags', { name: 'tag' })
      expect(result.name).toBe('tag')
    })

    it('updateTag 调用 PUT', async () => {
      mockClient.put.mockResolvedValueOnce({ id: '1', name: 'updated' })
      await articleSqlite.updateTag('1', { name: 'updated' })
      expect(mockClient.put).toHaveBeenCalledWith('/beef/articles/tags/1', { name: 'updated' })
    })

    it('deleteTag 调用 DELETE', async () => {
      mockClient.del.mockResolvedValueOnce(undefined)
      await articleSqlite.deleteTag('1')
      expect(mockClient.del).toHaveBeenCalledWith('/beef/articles/tags/1')
    })
  })

  describe('文章评论', () => {
    it('fetchArticleComments 返回数组', async () => {
      const comments = [{ id: '1', content: 'good' }]
      mockClient.get.mockResolvedValueOnce(comments)
      const result = await articleSqlite.fetchArticleComments('art1')
      expect(mockClient.get).toHaveBeenCalledWith('/beef/articles/comments/art1')
      expect(result).toEqual(comments)
    })

    it('createComment 调用 POST', async () => {
      mockClient.post.mockResolvedValueOnce({ id: '1', content: 'good' })
      await articleSqlite.createComment({ content: 'good', author: '张三' })
      expect(mockClient.post).toHaveBeenCalledWith(
        '/beef/articles/comments',
        expect.objectContaining({ content: 'good' })
      )
    })

    it('deleteComment 调用 DELETE', async () => {
      mockClient.del.mockResolvedValueOnce(undefined)
      await articleSqlite.deleteComment('1')
      expect(mockClient.del).toHaveBeenCalledWith('/beef/articles/comments/1')
    })
  })

  describe('回收站', () => {
    it('fetchRecycleBin 返回列表和总数', async () => {
      const articles = [{ id: '1', title: 'deleted' }]
      mockClient.get.mockResolvedValueOnce(articles)
      const result = await articleSqlite.fetchRecycleBin()
      expect(mockClient.get).toHaveBeenCalledWith('/beef/articles/trash')
      expect(result.list).toEqual(articles)
      expect(result.total).toBe(1)
    })

    it('clearRecycleBin 调用 DELETE', async () => {
      mockClient.del.mockResolvedValueOnce(undefined)
      await articleSqlite.clearRecycleBin()
      expect(mockClient.del).toHaveBeenCalledWith('/beef/articles/trash')
    })
  })

  describe('fetchArticleStatistics', () => {
    it('返回统计数据', async () => {
      mockClient.get.mockResolvedValueOnce({ total: 100, published: 80, draft: 15, archived: 5 })
      const result = await articleSqlite.fetchArticleStatistics()
      expect(mockClient.get).toHaveBeenCalledWith('/beef/articles/stats')
      expect(result.total).toBe(100)
      expect(result.published).toBe(80)
      expect(result.draft).toBe(15)
      expect(result.archived).toBe(5)
      expect(result.deleted).toBe(0)
    })

    it('异常时返回全零', async () => {
      mockClient.get.mockRejectedValueOnce(new Error('HTTP 500'))
      const result = await articleSqlite.fetchArticleStatistics()
      expect(result.total).toBe(0)
      expect(result.published).toBe(0)
    })
  })

  describe('updateArticleAuthor', () => {
    it('调用 POST /beef/articles/update-author', async () => {
      mockClient.post.mockResolvedValueOnce(undefined)
      await articleSqlite.updateArticleAuthor('old', 'new')
      expect(mockClient.post).toHaveBeenCalledWith('/beef/articles/update-author', {
        oldAuthor: 'old',
        newAuthor: 'new'
      })
    })
  })

  describe('updateCommentAuthor', () => {
    it('调用 POST /beef/articles/comments/update-author', async () => {
      mockClient.post.mockResolvedValueOnce(undefined)
      await articleSqlite.updateCommentAuthor('old', 'new')
      expect(mockClient.post).toHaveBeenCalledWith('/beef/articles/comments/update-author', {
        oldAuthor: 'old',
        newAuthor: 'new'
      })
    })
  })
})
