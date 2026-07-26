/**
 * 缓存监控 API
 * 对接后端 /api/v1/cache/* 路由
 *
 * 注意：createApi 只暴露 post/get/req，parseResponse 自动解包 { data: ... } 只返回内层数据。
 */
import { createApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

const { get, post, req } = createApi('/api/v1/cache')

export interface CacheStats {
  enabled: boolean
  l1: {
    size: number
    max_size: number
    hit_count: number
    miss_count: number
    hit_rate: number
  }
  l2: {
    available: boolean
    size: number
    hit_count: number
    miss_count: number
    fresh_fills: number
    used_memory_human?: string
  }
}

export interface CacheKeyItem {
  key: string
  type: string
  value: unknown
  size: number
}

export interface CacheKeysResponse {
  items: CacheKeyItem[]
  total: number
  page: number
  page_size: number
}

export const cacheApi = {
  /** 获取缓存统计 */
  fetchStats() {
    return get<CacheStats>('/stats')
  },

  /** 获取缓存 key 列表 */
  fetchKeys(params?: { namespace?: string; page?: number; page_size?: number }) {
    const qs = new URLSearchParams()
    if (params?.namespace) qs.set('namespace', params.namespace)
    if (params?.page) qs.set('page', String(params.page))
    if (params?.page_size) qs.set('page_size', String(params.page_size))
    const qsStr = qs.toString()
    return get<CacheKeysResponse>(`/keys${qsStr ? `?${qsStr}` : ''}`)
  },

  /** 获取单个 key 值 */
  fetchKeyValue(key: string) {
    return get<{ key: string; type: string; value: unknown }>(`/keys/${encodeURIComponent(key)}`)
  },

  /** 设置 key 值 */
  setKeyValue(key: string, value: unknown, ttl?: number) {
    return req<{ success?: boolean; message: string }>(`/keys/${encodeURIComponent(key)}`, {
      method: 'PUT',
      body: { value, ttl }
    })
  },

  /** 删除单个 key */
  deleteKey(key: string) {
    return req<{ success?: boolean; message: string }>(`/keys/${encodeURIComponent(key)}`, {
      method: 'DELETE'
    })
  },

  /** 清除全部缓存 */
  clearAll() {
    return req<{ success?: boolean; message: string }>('/clear', { method: 'DELETE' })
  },

  /** 清除命名空间 */
  deleteNamespace(namespace: string) {
    return req<{ success?: boolean; message: string; count: number }>(
      `/namespace/${encodeURIComponent(namespace)}`,
      { method: 'DELETE' }
    )
  }
}

export default cacheApi
