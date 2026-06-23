/**
 * 文章管理 API（Python 后端端口 8002）
 */
import { authFetch } from '@/utils/http/auth-fetch'

// 此文件路径约定：path 参数均以 /beef/articles 开头，拼接后即为完整 /api/v1/beef/articles/...
// 对应后端路由 APIRouter(prefix="/api/v1/beef/articles")
const BASE = '/api/v1'

const DEFAULT_RETRY = 3
const RETRY_DELAY = 2000

/** API 响应包装类型：兼容 { data: T } 和直接返回 T 两种格式 */
type ApiResponse<T> = T & { data?: T }

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  // 统一走 authFetch：自动处理 Token 获取、401 重试、refreshSession 兜底
  const isGet = method === 'GET'
  const options: RequestInit = {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
    // GET 请求失败重试 DEFAULT_RETRY 次，网络抖动也能自愈
    ...(isGet ? { retries: DEFAULT_RETRY, retryDelay: RETRY_DELAY } : {})
  }

  const res = await authFetch(`${BASE}${path}`, options)
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${res.statusText}`)
  return res.json() as Promise<T>
}

const get = <T>(path: string) => request<T>('GET', path)
const post = <T>(path: string, body?: unknown) => request<T>('POST', path, body)
const put = <T>(path: string, body?: unknown) => request<T>('PUT', path, body)
const del = <T>(path: string) => request<T>('DELETE', path)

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

/** 获取文章列表 */
export async function fetchArticleList(params: ArticleListParams = {}): Promise<ArticleListResult> {
  const qs = new URLSearchParams()
  if (params.page) qs.set('current', String(params.page))
  if (params.pageSize) qs.set('size', String(params.pageSize))
  if (params.title) qs.set('title', params.title)
  if (params.category) qs.set('category', params.category)
  if (params.status) qs.set('status', params.status)
  if (params.categories?.length) qs.set('category', params.categories[0])
  const res = await get<{
    data?: { data?: Article[]; list?: Article[]; records?: Article[]; total?: number } | Article[]
  }>(`/beef/articles/?${qs}`)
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
  const res = await get<ApiResponse<Article>>(`/beef/articles/${id}`)
  return (res.data ?? res) as Article
}

/** 创建文章 */
export async function createArticle(articleData: Omit<Article, 'id'>): Promise<Article> {
  const res = await post<ApiResponse<Article>>('/beef/articles', articleData)
  return (res.data ?? res) as Article
}

/** 更新文章 */
export async function updateArticle(id: string, articleData: Partial<Article>): Promise<Article> {
  const res = await put<ApiResponse<Article>>(`/beef/articles/${id}`, articleData)
  return (res.data ?? res) as Article
}

/** 删除文章（移到回收站）*/
export async function deleteArticle(id: string): Promise<void> {
  await del(`/beef/articles/${id}`)
}

/** 永久删除文章 */
export async function permanentDeleteArticle(id: string): Promise<void> {
  await del(`/beef/articles/trash/${id}`)
}

/** 恢复已删除文章 */
export async function restoreArticle(id: string): Promise<void> {
  await post(`/beef/articles/trash/${id}/restore`)
}

/** 获取文章分类列表 */
export async function fetchArticleCategories(): Promise<{ id: string; name: string }[]> {
  const res = await get<ApiResponse<{ id: string; name: string }[]>>('/beef/articles/categories')
  const data = (res as ApiResponse<{ id: string; name: string }[]>).data ?? res
  return Array.isArray(data) ? data : []
}

/** 获取筛选可选项（年份、作者、来源）*/
export async function fetchFilterOptions(): Promise<{
  years: string[]
  authors: string[]
  sources: string[]
}> {
  const res = await get<ApiResponse<FilterOptionData>>('/beef/articles/filter-options')
  const data = (res as ApiResponse<FilterOptionData>).data ?? res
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
  const res = await post<ApiResponse<ArticleCategory>>('/beef/articles/categories', data)
  return (res.data ?? res) as ArticleCategory
}

export async function updateCategory(
  id: string,
  data: Partial<ArticleCategory>
): Promise<ArticleCategory> {
  const res = await put<ApiResponse<ArticleCategory>>(`/beef/articles/categories/${id}`, data)
  return (res.data ?? res) as ArticleCategory
}

export async function deleteCategory(id: string): Promise<void> {
  await del(`/beef/articles/categories/${id}`)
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
  const res = await get<ApiResponse<ArticleTag[]>>('/beef/articles/tags')
  const data = (res as ApiResponse<ArticleTag[]>).data ?? res
  return Array.isArray(data) ? data : []
}

export async function createTag(data: Omit<ArticleTag, 'id'>): Promise<ArticleTag> {
  const res = await post<ApiResponse<ArticleTag>>('/beef/articles/tags', data)
  return (res.data ?? res) as ArticleTag
}

export async function updateTag(id: string, data: Partial<ArticleTag>): Promise<ArticleTag> {
  const res = await put<ApiResponse<ArticleTag>>(`/beef/articles/tags/${id}`, data)
  return (res.data ?? res) as ArticleTag
}

export async function deleteTag(id: string): Promise<void> {
  await del(`/beef/articles/tags/${id}`)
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
  const res = await get<ApiResponse<ArticleComment[]>>(`/beef/articles/comments/${articleId}`)
  const data = (res as ApiResponse<ArticleComment[]>).data ?? res
  return Array.isArray(data) ? data : []
}

export async function createComment(data: Omit<ArticleComment, 'id'>): Promise<ArticleComment> {
  const res = await post<ApiResponse<ArticleComment>>('/beef/articles/comments', {
    articleId: data.articleId ?? data.article_id,
    content: data.content,
    author: data.author,
    authorName: data.author,
    isAnonymous: false
  })
  return (res.data ?? res) as ArticleComment
}

export async function deleteComment(id: string): Promise<void> {
  await del(`/beef/articles/comments/${id}`)
}

// ─── 回收站 ───────────────────────────────────────────────────────────────────

export async function fetchRecycleBin(params: ArticleListParams = {}): Promise<ArticleListResult> {
  const res = await get<ApiResponse<Article[]>>('/beef/articles/trash')
  const data = (res as ApiResponse<Article[]>).data ?? res
  const list = Array.isArray(data) ? data : []
  return { list, total: list.length }
}

export async function clearRecycleBin(): Promise<void> {
  await del('/beef/articles/trash')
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

interface FilterOptionData {
  years?: string[]
  authors?: string[]
  sources?: string[]
}

export async function fetchArticleStatistics(): Promise<ArticleStatistics> {
  try {
    const res = await get<ApiResponse<ArticleStatistics>>('/beef/articles/stats')
    const d = (res as ApiResponse<ArticleStatistics>).data ?? res
    return {
      total: d?.total ?? 0,
      published: d?.published ?? 0,
      draft: d?.draft ?? 0,
      archived: d?.archived ?? 0,
      deleted: 0
    }
  } catch (error) {
    console.error('[article-sqlite->d] request failed:', error)
    return { total: 0, published: 0, draft: 0, archived: 0, deleted: 0 }
  }
}

export async function updateArticleAuthor(oldAuthor: string, newAuthor: string): Promise<void> {
  await post('/beef/articles/update-author', { oldAuthor, newAuthor })
}

export async function updateCommentAuthor(oldAuthor: string, newAuthor: string): Promise<void> {
  await post('/beef/articles/comments/update-author', { oldAuthor, newAuthor })
}
