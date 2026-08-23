/**
 * 本地日志服务 HTTP 客户端
 * 统一封装对 Python 后端（端口 8002）的日志相关请求
 * 通过 Vite 代理 /api/v1/* → http://127.0.0.1:8002
 */
import { authFetch } from '@/utils/http/auth-fetch'

export const LOGS_API: string = import.meta.env?.VITE_LOGS_API_URL || '/api/v1'

function normalizeLogPath(path: string): string {
  if (!path) return ''
  if (path.startsWith('/api/')) return path.slice(4)
  return path.startsWith('/') ? path : `/${path}`
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export async function logsGet<T = any>(path: string, query: Record<string, any> = {}): Promise<T> {
  const qs = new URLSearchParams()
  Object.entries(query).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
  })
  const url = `${LOGS_API}${normalizeLogPath(path)}${qs.toString() ? '?' + qs.toString() : ''}`
  const res = await authFetch(url, { retries: 2, retryDelay: 1000 })
  if (!res.ok) throw new Error(`logs-api HTTP ${res.status}: ${path}`)
  return res.json()
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
export async function logsRequest(method: string, path: string, body?: unknown): Promise<any> {
  const res = await authFetch(`${LOGS_API}${normalizeLogPath(path)}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined
  })
  if (!res.ok) throw new Error(`logs-api HTTP ${res.status}: ${path}`)
  return res.json()
}
