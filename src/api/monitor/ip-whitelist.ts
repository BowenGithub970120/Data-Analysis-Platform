/**
 * IP 白名单 API
 * 对接后端 /api/v1/monitor/ip-whitelist/* 路由
 */
import { createApi } from '@/utils/http/api-base'

export interface IPWhitelistItem {
  id: number
  ip_address: string
  description: string
  enabled: boolean
  created_by: string
  created_at: string
  updated_at: string
}

export interface IPWhitelistListResponse {
  records: IPWhitelistItem[]
  total: number
  current: number
  size: number
}

export interface IPWhitelistCheckResponse {
  allowed: boolean
}

export interface IPWhitelistConfigResponse {
  enabled: boolean
}

const api = createApi('/api/v1/monitor')

export const ipWhitelistApi = {
  /** 分页查询 IP 白名单列表 */
  fetchList(params?: {
    page?: number
    size?: number
    keyword?: string
    enabled?: boolean
  }) {
    return api.get<IPWhitelistListResponse>('/ip-whitelist', params as Record<string, unknown>)
  },

  /** 添加 IP */
  add(data: { ip_address: string; description: string; enabled?: boolean }) {
    return api.post<IPWhitelistItem>('/ip-whitelist', data)
  },

  /** 更新 IP */
  update(id: number, data: { ip_address?: string; description?: string; enabled?: boolean }) {
    return api.put<IPWhitelistItem>(`/ip-whitelist/${id}`, data)
  },

  /** 删除单个 IP */
  delete(id: number) {
    return api.del(`/ip-whitelist/${id}`)
  },

  /** 批量删除 */
  batchDelete(ids: number[]) {
    return api.post<void>('/ip-whitelist/batch-delete', { ids })
  },

  /** 检查 IP 是否在白名单中 */
  check(ip: string) {
    return api.get<IPWhitelistCheckResponse>('/ip-whitelist/check', { ip })
  },

  /** 获取开关状态 */
  fetchConfig() {
    return api.get<IPWhitelistConfigResponse>('/ip-whitelist/config')
  },

  /** 设置开关状态 */
  setConfig(enabled: boolean) {
    return api.put<IPWhitelistConfigResponse>('/ip-whitelist/config', { enabled })
  }
}
