/**
 * 文章管理 API（Python 后端端口 8002）
 */
import { createApi, createRawApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

// 此文件路径约定：path 参数均以 /beef/articles 开头，拼接后即为完整 /api/v1/beef/articles/...
// 对应后端路由 APIRouter(prefix="/api/v1/beef/articles")
const BASE = '/api/v1'

// 标准响应（{ data: T }）：createApi 自动提取 data
const api = createApi({ basePath: BASE, retries: 3, retryDelay: 2000 })

// 原始响应（用于 fetchArticleList 等需要适配多种返回格式的场景）
const rawApi = createRawApi({ basePath: BASE, retries: 3, retryDelay: 2000 })

export interface Article {
  id?: string
  title: string
  content?: string
  summary?: string
  cover?: string
  category?: string
  tags?: string[]
  status?: 'draft' | 'published' | 'archived'
  author?: string
  authorId?: string
  source?: string
  year?: string
  viewCount?: number
  likeCount?: number
  createdAt?: string
  updatedAt?: string
  deletedAt?: string | null
  publishTime?: string
  category_name?: string
}

export interface ArticleListParams {
  page?: number
  pageSize?: number
  title?: string
  category?: string
  status?: string
  years?: string[]
  authors?: string[]
  sources?: string[]
  categories?: string[]
}

export interface ArticleListResult {
  list: Article[]
  total: number
}

/** 获取文章列表（响应格式不统一，需手动适配） */
export async function fetchArticleList(params: ArticleListParams = {}): Promise<ArticleListResult> {
  const queryParams: Record<string, unknown> = {}
  if (params.page) queryParams.current = params.page
  if (params.pageSize) queryParams.size = params.pageSize
  if (params.title) queryParams.title = params.title
  if (params.category) queryParams.category = params.category
  if (params.status) queryParams.status = params.status
  if (params.categories?.length) queryParams.category = params.categories[0]

  const res = await rawApi.get<{
    data?: { data?: Article[]; list?: Article[]; records?: Article[]; total?: number } | Article[]
  }>('/beef/articles/', queryParams)

  const d = res?.data ?? res
  const items: Article[] = Array.isArray(d)
    ? d
    : ((d as { data?: Article[]; list?: Article[]; records?: Article[] })?.data ??
      (d as { list?: Article[] })?.list ??
      (d as { records?: Article[] })?.records ??
      [])
  const total: number = Array.isArray(d) ? d.length : ((d as { total?: number })?.total ?? 0)
  return { list: items, total }
}

/** 获取文章详情 */
export async function fetchArticleDetail(id: string): Promise<Article> {
  return api.get<Article>(`/beef/articles/${id}`)
}

/** 创建文章 */
export async function createArticle(articleData: Omit<Article, 'id'>): Promise<Article> {
  return api.post<Article>('/beef/articles', articleData)
}

/** 更新文章 */
export async function updateArticle(id: string, articleData: Partial<Article>): Promise<Article> {
  return api.put<Article>(`/beef/articles/${id}`, articleData)
}

/** 删除文章（移到回收站）*/
export async function deleteArticle(id: string): Promise<void> {
  await api.del(`/beef/articles/${id}`)
}

/** 永久删除文章 */
export async function permanentDeleteArticle(id: string): Promise<void> {
  await api.del(`/beef/articles/trash/${id}`)
}

/** 恢复已删除文章 */
export async function restoreArticle(id: string): Promise<void> {
  await api.post(`/beef/articles/trash/${id}/restore`)
}

/** 获取文章分类列表 */
export async function fetchArticleCategories(): Promise<{ id: string; name: string }[]> {
  const data = await api.get<{ id: string; name: string }[]>('/beef/articles/categories')
  return Array.isArray(data) ? data : []
}

/** 获取筛选可选项（年份、作者、来源）*/
export async function fetchFilterOptions(): Promise<{
  years: string[]
  authors: string[]
  sources: string[]
}> {
  const data = await api.get<{ years?: string[]; authors?: string[]; sources?: string[] }>(
    '/beef/articles/filter-options'
  )
  return {
    years: data?.years ?? [],
    authors: data?.authors ?? [],
    sources: data?.sources ?? []
  }
}

// ─── 文章分类 CRUD ───────────────────────────────────────────────────────────

export interface ArticleCategory {
  id?: string
  name: string
  code?: string
  sort?: number
  description?: string
  status?: string
  parentId?: string | null
  createTime?: string
  updateTime?: string
  articleCount?: number
  createdAt?: string
  updatedAt?: string
}

export async function createCategory(data: Omit<ArticleCategory, 'id'>): Promise<ArticleCategory> {
  return api.post<ArticleCategory>('/beef/articles/categories', data)
}

export async function updateCategory(
  id: string,
  data: Partial<ArticleCategory>
): Promise<ArticleCategory> {
  return api.put<ArticleCategory>(`/beef/articles/categories/${id}`, data)
}

export async function deleteCategory(id: string): Promise<void> {
  await api.del(`/beef/articles/categories/${id}`)
}

// ─── 文章标签 CRUD ───────────────────────────────────────────────────────────

export interface ArticleTag {
  id?: string
  name: string
  code?: string
  sort?: number
  color?: string
  articleCount?: number
  createdAt?: string
  updatedAt?: string
}

export async function fetchArticleTags(): Promise<ArticleTag[]> {
  const data = await api.get<ArticleTag[]>('/beef/articles/tags')
  return Array.isArray(data) ? data : []
}

export async function createTag(data: Omit<ArticleTag, 'id'>): Promise<ArticleTag> {
  return api.post<ArticleTag>('/beef/articles/tags', data)
}

export async function updateTag(id: string, data: Partial<ArticleTag>): Promise<ArticleTag> {
  return api.put<ArticleTag>(`/beef/articles/tags/${id}`, data)
}

export async function deleteTag(id: string): Promise<void> {
  await api.del(`/beef/articles/tags/${id}`)
}

// ─── 文章评论 ─────────────────────────────────────────────────────────────────

export interface ArticleComment {
  id?: string
  articleId?: string
  article_id?: string
  content: string
  author?: string
  authorId?: string
  authorName?: string
  isAnonymous?: boolean
  status?: string
  createdAt?: string
}

export async function fetchArticleComments(articleId: string): Promise<ArticleComment[]> {
  const data = await api.get<ArticleComment[]>(`/beef/articles/comments/${articleId}`)
  return Array.isArray(data) ? data : []
}

export async function createComment(data: Omit<ArticleComment, 'id'>): Promise<ArticleComment> {
  return api.post<ArticleComment>('/beef/articles/comments', {
    articleId: data.articleId ?? data.article_id,
    content: data.content,
    author: data.author,
    authorName: data.author,
    isAnonymous: false
  })
}

export async function deleteComment(id: string): Promise<void> {
  await api.del(`/beef/articles/comments/${id}`)
}

// ─── 回收站 ───────────────────────────────────────────────────────────────────

export async function fetchRecycleBin(_params: ArticleListParams = {}): Promise<ArticleListResult> {
  const data = await api.get<Article[]>('/beef/articles/trash')
  const list = Array.isArray(data) ? data : []
  return { list, total: list.length }
}

export async function clearRecycleBin(): Promise<void> {
  await api.del('/beef/articles/trash')
}

export { permanentDeleteArticle as permanentlyDeleteArticle }

// ─── 统计 ─────────────────────────────────────────────────────────────────────

export interface ArticleStatistics {
  total: number
  published: number
  draft: number
  archived: number
  deleted: number
}

export async function fetchArticleStatistics(): Promise<ArticleStatistics> {
  try {
    const d = await api.get<ArticleStatistics>('/beef/articles/stats')
    return {
      total: d?.total ?? 0,
      published: d?.published ?? 0,
      draft: d?.draft ?? 0,
      archived: d?.archived ?? 0,
      deleted: 0
    }
  } catch {
    return { total: 0, published: 0, draft: 0, archived: 0, deleted: 0 }
  }
}

export async function updateArticleAuthor(oldAuthor: string, newAuthor: string): Promise<void> {
  await api.post('/beef/articles/update-author', { oldAuthor, newAuthor })
}

export async function updateCommentAuthor(oldAuthor: string, newAuthor: string): Promise<void> {
  await api.post('/beef/articles/comments/update-author', { oldAuthor, newAuthor })
}
