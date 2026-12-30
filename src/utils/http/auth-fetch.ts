/**
 * 统一认证 Fetch 封装
 * --------------------
 * 集成了目前项目中最完善的鉴权逻辑：
 * 1. 自动从 Supabase session 获取 Token
 * 2. session 为空时尝试 refreshSession 兜底（网络不可用时跳过，避免级联失败）
 * 3. 401 时刷新 Token 并重试 1 次
 * 4. GET 请求支持可选重试（默认关闭，由调用方控制）
 *
 * 使用方式：
 *   import { authFetch } from '@/utils/http/auth-fetch'
 *   const res = await authFetch('/api/data', { method: 'POST', body: ... })
 */

import { supabase as supabaseClient } from '@/plugins/supabase'
import { logger } from '@/utils/logger'
import { resolveApiUrl } from './api-origin'

// ── Global Error Handler ────────────────────────────────────────────────────────
export type GlobalErrorHandler = (
  error: unknown,
  context: { url: string; method: string; status?: number }
) => void

let _globalErrorHandler: GlobalErrorHandler | null = null

export function setGlobalErrorHandler(handler: GlobalErrorHandler) {
  _globalErrorHandler = handler
}

export function getGlobalErrorHandler(): GlobalErrorHandler | null {
  return _globalErrorHandler
}

const hasSupabaseEnv =
  typeof import.meta !== 'undefined' &&
  Boolean(import.meta.env?.VITE_SUPABASE_URL) &&
  Boolean(import.meta.env?.VITE_SUPABASE_KEY)

// ── Session 30s 内存缓存（减少重复调用 getSession）──
let _cachedSession: { session: { access_token?: string } | null } | null = null
let _sessionExpiresAt = 0

const shouldSkipFrontendAuth =
  typeof import.meta !== 'undefined' &&
  import.meta.env?.DEV &&
  (!import.meta.env?.VITE_SUPABASE_URL || !import.meta.env?.VITE_SUPABASE_KEY)

export interface AuthFetchOptions extends RequestInit {
  /** 是否附带 Supabase Bearer Token（默认 true） */
  withAuth?: boolean
  /** GET 请求失败重试次数（默认 0，不重试） */
  retries?: number
  /** 重试间隔 ms（默认 2000） */
  retryDelay?: number
}

/**
 * 判断是否为网络层错误（包括超时、连接关闭、离线等）
 * 注意：AbortError 不属于网络错误，是主动取消，应直接透传
 */
function isNetworkError(err: unknown): boolean {
  if (!err) return false
  // AbortError 是主动取消，不是网络故障，不应重试
  if (err instanceof Error && err.name === 'AbortError') return false
  const msg = err instanceof Error ? err.message : String(err)
  return (
    msg.includes('Failed to fetch') ||
    msg.includes('NetworkError') ||
    msg.includes('ERR_CONNECTION_CLOSED')
  )
}

/**
 * 安全刷新 session（网络不可用时静默返回 null，不抛出异常）
 */
async function safeRefreshSession() {
  try {
    const { data } = await supabaseClient.auth.refreshSession()
    return data
  } catch (err) {
    // 区分网络错误和认证错误
    if (isNetworkError(err)) {
      return null // 网络错误，稍后重试
    }
    logger.warn('[authFetch] 认证刷新失败:', err)
    return null
  }
}

/**
 * 核心认证 fetch
 * 返回原始 Response，由调用方处理 JSON/throw
 */
export async function authFetch(
  input: RequestInfo,
  options: AuthFetchOptions = {}
): Promise<Response> {
  const { withAuth = true, retries = 0, retryDelay = 2000, ...fetchOptions } = options
  const effectiveWithAuth = withAuth && !shouldSkipFrontendAuth

  // ── 1. 获取有效 Token（带 30s 内存缓存，避免每次 API 请求都调用 getSession）──
  let sessionData: { session: { access_token?: string } | null } = { session: null }

  if (effectiveWithAuth) {
    if (hasSupabaseEnv) {
      const now = Date.now()
      // 命中缓存
      if (_cachedSession && now < _sessionExpiresAt) {
        sessionData = _cachedSession
      } else {
        const { data } = await supabaseClient.auth.getSession()
        sessionData = data
        _cachedSession = data
        _sessionExpiresAt = now + 30_000
      }
    } else {
      sessionData = { session: null }
    }
  }

  // session 为空时尝试刷新（页面刷新后 Supabase session 可能尚未恢复）
  if (effectiveWithAuth && !sessionData.session && navigator.onLine !== false && supabaseClient) {
    const refreshed = await safeRefreshSession()
    if (refreshed?.session) {
      sessionData = refreshed
      // 刷新后更新缓存
      _cachedSession = refreshed
      _sessionExpiresAt = Date.now() + 30_000
    }
  }

  const buildHeaders = (token: string) => {
    const base = fetchOptions.headers as Record<string, string> | undefined
    return {
      ...base,
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    }
  }

  let token = sessionData.session?.access_token ?? ''
  let res: Response

  // ── 2. 首次请求（支持 GET 网络错误重试） ───────────────────────────────────
  const doFetch = (tok: string) =>
    fetch(typeof input === 'string' ? resolveApiUrl(input) : input, {
      ...fetchOptions,
      headers: buildHeaders(tok)
    })

  const isGet = fetchOptions.method === undefined || fetchOptions.method === 'GET'
  const requestWithNetworkRetry = async (tok: string): Promise<Response> => {
    const attempts = isGet ? retries + 1 : 1
    for (let attempt = 0; attempt < attempts; attempt++) {
      try {
        return await doFetch(tok)
      } catch (err) {
        if (!isNetworkError(err)) throw err
        if (attempt === attempts - 1) {
          const netErr = new Error('网络连接失败，请检查网络后重试')
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          ;(netErr as any).isNetworkError = true
          throw netErr
        }
        await new Promise((r) => setTimeout(r, retryDelay * (attempt + 1)))
      }
    }
    throw new Error('请求失败')
  }

  res = await requestWithNetworkRetry(token)

  // ── 3. 401 → 刷新并重试（刷新后更新缓存） ──────────────────────────────────
  if (res.status === 401 && effectiveWithAuth && navigator.onLine !== false && hasSupabaseEnv) {
    const refreshed = await safeRefreshSession()
    const refreshedToken = refreshed?.session?.access_token ?? ''
    if (refreshedToken && refreshedToken !== token) {
      token = refreshedToken
      _cachedSession = refreshed
      _sessionExpiresAt = Date.now() + 30_000
      try {
        res = await doFetch(token)
      } catch (error: unknown) {
        logger.error('[auth-fetch->refreshedToken] error:', error)
      }
    }
  }

  // ── 4. GET 请求失败时可选重试（HTTP 非 2xx） ───────────────────────────────
  if (isGet && !res.ok && retries > 0) {
    for (let attempt = 1; attempt <= retries; attempt++) {
      await new Promise((r) => setTimeout(r, retryDelay * attempt))
      try {
        res = await doFetch(token)
        if (res.ok) break
      } catch (error: unknown) {
        logger.error('[auth-fetch->attempt] error:', error)
      }
    }
  }

  return res
}
