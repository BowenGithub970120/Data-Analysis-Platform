/**
 * 前端 API 公共 HTTP 封装
 * ========================
 * 提供两种工厂函数：
 *   1. createApi()  — 自动提取 result.data，适用于标准 { data: T } 响应
 *   2. createRawApi() — 返回原始 JSON，适用于非标准响应格式
 *
 * 两者均通过 authFetch 自动携带 JWT、401 重试、refreshSession 兜底。
 *
 * 使用方式：
 *   import { createApi, createRawApi } from '@/utils/http/api-base'
 *   const api = createApi('/api/my-module')      // 标准模式
 *   const raw = createRawApi('/api/python')       // 原始响应模式
 */

import { authFetch } from './auth-fetch'
import { SUCCESS_CODE } from '@/types/common/constants'
import { $t } from '@/locales'

export interface ApiClientConfig {
  /** API 基础路径，如 '/api/easyxt' 或 '/api/factor' */
  basePath: string

  /** 自定义错误消息提取函数，默认从 result.message / result.error 中取 */
  extractError?: (result: Record<string, unknown>, status: number) => string

  /** 是否附带鉴权 Token（默认 true），公开接口可设为 false */
  withAuth?: boolean

  /** GET 请求网络错误重试次数（默认 0） */
  retries?: number

  /** 重试间隔 ms（默认 2000） */
  retryDelay?: number
}

/**
 * 创建带 BASE 路径的 API 客户端
 */
export function createApi(config: string | ApiClientConfig) {
  const basePath: string = typeof config === 'string' ? config : config.basePath
  const withAuth: boolean = typeof config === 'object' ? (config.withAuth ?? true) : true
  const retries: number = typeof config === 'object' ? (config.retries ?? 0) : 0
  const retryDelay: number = typeof config === 'object' ? (config.retryDelay ?? 2000) : 2000
  const extractErr =
    typeof config === 'object' && config.extractError
      ? config.extractError
      : (result: Record<string, unknown>, _status: number) =>
          (result?.message as string) ||
          (result?.error as string) ||
          (result?.detail as string) ||
          ''

  async function post<T>(path: string, body?: unknown): Promise<T> {
    const url = `${basePath}${path}`
    const res = await authFetch(url, {
      method: 'POST',
      withAuth,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined
    })
    return await parseResponse<T>(res, extractErr)
  }

  async function get<T>(path: string, params?: Record<string, unknown>): Promise<T> {
    const search = params
      ? new URLSearchParams(
          Object.entries(params)
            .filter(([, v]) => v !== undefined && v !== null && v !== '')
            .map(([k, v]) => [k, String(v)])
        ).toString()
      : ''
    const qs = search ? `?${search}` : ''
    const url = `${basePath}${path}${qs}`
    const res = await authFetch(url, { withAuth, retries, retryDelay })
    return await parseResponse<T>(res, extractErr)
  }

  /** 带自定义 method 的通用请求 */
  async function put<T>(path: string, body?: unknown): Promise<T> {
    const url = `${basePath}${path}`
    const res = await authFetch(url, {
      method: 'PUT',
      withAuth,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined
    })
    return await parseResponse<T>(res, extractErr)
  }

  /**
   * DELETE 请求。
   *
   * 泛型默认 `void`（2026-10-11）：DELETE 多数场景确实无响应体，保持既有调用点
   * 行为不变；但部分接口（如撤单）会返回业务字段，需在调用侧显式标注类型，
   * 例如 `api.del<{ cancelled?: boolean }>(path)`。
   *
   * 此前本方法签名是 `del(path: string): Promise<void>`（无泛型），而同文件
   * post/get/put 均为泛型版 —— 导致 `api.del()` 的返回值被推断为 `void`，
   * 调用侧访问 `data?.xxx` 时 TS 报 TS2339（属性不存在于 never）。
   */
  async function del<T = void>(path: string): Promise<T> {
    const url = `${basePath}${path}`
    const res = await authFetch(url, { method: 'DELETE', withAuth })
    return await parseResponse<T>(res, extractErr)
  }

  async function req<T>(
    path: string,
    options: {
      method?: string
      body?: unknown
      headers?: Record<string, string>
      withAuth?: boolean
    } = {}
  ): Promise<T> {
    const effectiveWithAuth = options.withAuth ?? withAuth
    const url = `${basePath}${path}`
    const res = await authFetch(url, {
      method: options.method || 'GET',
      withAuth: effectiveWithAuth,
      headers: {
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...options.headers
      },
      body: options.body ? JSON.stringify(options.body) : undefined
    })
    return await parseResponse<T>(res, extractErr)
  }

  return { post, get, put, del, req }
}

/**
 * 统一响应解析逻辑：
 * 1. 非 2xx → 抛出错误
 * 2. result.error 非空 → 抛出错误
 * 3. result.data 存在 → 返回 data
 * 4. 否则返回原始 result
 */
async function parseResponse<T>(
  res: Response,
  extractError: (result: Record<string, unknown>, status: number) => string
): Promise<T> {
  const contentType = res.headers.get('content-type') || ''
  const isJson = contentType.includes('application/json')
  const result = isJson ? await res.json().catch(() => null) : null
  if (!res.ok) {
    throw new Error(extractError(result, res.status) || `HTTP ${res.status}`)
  }
  if (!isJson) {
    const text = await res.text().catch(() => '')
    const looksLikeHtml = /<!doctype|<html/i.test(text)
    throw new Error(
      looksLikeHtml
        ? extractError(result ?? {}, res.status) ||
            '接口返回了 HTML 页面，请检查前端代理配置或后端路由是否存在'
        : extractError(result ?? {}, res.status) || '接口返回了非 JSON 内容，请检查代理或路由配置'
    )
  }
  if (result && typeof result === 'object') {
    if ('error' in result && result.error) {
      throw new Error(String(result.error))
    }
    if ('data' in result && result.data === null && result.message !== SUCCESS_CODE) {
      throw new Error(
        (result.message as string) || extractError(result, res.status) || $t('httpMsg.emptyData')
      )
    }
    if ('data' in result) {
      return result.data as T
    }
  }
  return result as T
}

/**
 * 创建「原始响应」API 客户端
 * ==========================
 * 与 createApi 的区别：不自动提取 result.data，直接返回完整 JSON 响应。
 * 适用于后端响应格式不统一的情况（如直接返回数组、{ records, total } 等）。
 *
 * 使用方式：
 *   import { createRawApi } from '@/utils/http/api-base'
 *   const raw = createRawApi('/api/python')
 *   const result = await raw.get<MyResponse>('/endpoint', { page: 1 })
 */
export interface RawApiClientConfig {
  basePath: string
  /** GET 请求网络错误重试次数（默认 0） */
  retries?: number
  /** 重试间隔 ms（默认 2000） */
  retryDelay?: number
  /** 是否附带鉴权 Token（默认 true），公开接口可设为 false */
  withAuth?: boolean
}

export function createRawApi(config: string | RawApiClientConfig) {
  const basePath: string = typeof config === 'string' ? config : config.basePath
  const retries: number = typeof config === 'object' ? (config.retries ?? 0) : 0
  const retryDelay: number = typeof config === 'object' ? (config.retryDelay ?? 2000) : 2000
  const withAuth: boolean = typeof config === 'object' ? (config.withAuth ?? true) : true

  async function post<T>(path: string, body?: unknown): Promise<T> {
    const url = `${basePath}${path}`
    const res = await authFetch(url, {
      method: 'POST',
      withAuth,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined
    })
    return parseRawResponse<T>(res)
  }

  async function get<T>(path: string, params?: Record<string, unknown>): Promise<T> {
    const search = params
      ? new URLSearchParams(
          Object.entries(params)
            .filter(([, v]) => v !== undefined && v !== null && v !== '')
            .map(([k, v]) => [k, String(v)])
        ).toString()
      : ''
    const qs = search ? `?${search}` : ''
    const url = `${basePath}${path}${qs}`
    const res = await authFetch(url, { retries, retryDelay, withAuth })
    return parseRawResponse<T>(res)
  }

  async function req<T>(
    path: string,
    options: {
      method?: string
      body?: unknown
      headers?: Record<string, string>
      withAuth?: boolean
    } = {}
  ): Promise<T> {
    const effectiveWithAuth = options.withAuth ?? withAuth
    const url = `${basePath}${path}`
    const res = await authFetch(url, {
      method: options.method || 'GET',
      withAuth: effectiveWithAuth,
      headers: {
        ...(options.body ? { 'Content-Type': 'application/json' } : {}),
        ...options.headers
      },
      body: options.body ? JSON.stringify(options.body) : undefined
    })
    return parseRawResponse<T>(res)
  }

  async function put<T>(path: string, body?: unknown): Promise<T> {
    const url = `${basePath}${path}`
    const res = await authFetch(url, {
      method: 'PUT',
      withAuth,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: body ? JSON.stringify(body) : undefined
    })
    return parseRawResponse<T>(res)
  }

  /** DELETE 请求（raw 变体，不提取 data 字段）。泛型默认 void，理由同createApi 的 del。 */
  async function del<T = void>(path: string): Promise<T> {
    const url = `${basePath}${path}`
    const res = await authFetch(url, { method: 'DELETE', withAuth })
    return parseRawResponse<T>(res)
  }

  return { post, get, put, del, req }
}

/**
 * 原始响应解析：仅做 ok 检查 + JSON 解析，不提取 data 字段
 */
async function parseRawResponse<T>(res: Response): Promise<T> {
  const contentType = res.headers.get('content-type') || ''
  const isJson = contentType.includes('application/json')
  if (!res.ok) {
    const result = isJson ? await res.json().catch(() => null) : null
    const message = result?.message || result?.error || result?.detail || ''
    throw new Error(message || `HTTP ${res.status}`)
  }
  if (!isJson) {
    throw new Error('接口返回了非 JSON 内容，请检查代理或路由配置')
  }
  return res.json() as Promise<T>
}
