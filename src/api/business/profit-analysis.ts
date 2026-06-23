/**
 * 利润分析 API
 * 草稿的保存、读取、删除；业务记录 CRUD
 */

import { authFetch } from '@/utils/http/auth-fetch'
import { API_PREFIX } from '@/config/app.config'

const BASE = API_PREFIX.PROFIT

export interface DraftData {
  id?: string
  userId?: string
  userEmail?: string
  title?: string
  formData?: Record<string, unknown>
  draftData?: Record<string, unknown>
  currentStep?: number
  createdAt?: string
  updatedAt?: string
  createTime?: string
  updateTime?: string
  success?: boolean
  data?: DraftData
}

/**
 * 保存草稿（存在则更新，否则新增）
 * 后端路由：POST /api/v1/business/profit/draft
 */
export async function saveDraft(
  data: Omit<DraftData, 'id' | 'createdAt' | 'updatedAt'>
): Promise<DraftData> {
  const payload = {
    user_id: data.userId,
    user_email: data.userEmail,
    draft_data: data.draftData ?? data.formData,
    current_step: data.currentStep ?? 0
  }
  const res = await authFetch(`${BASE}/draft`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  if (!res.ok) throw new Error(`saveDraft HTTP ${res.status}`)
  const json = await res.json()
  return json.data ?? json
}

/**
 * 读取当前用户草稿
 * 后端路由：GET /api/v1/business/profit/draft
 */
export async function fetchDraft(userId?: string): Promise<DraftData | null> {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : ''
  const res = await authFetch(`${BASE}/draft${query}`)
  if (!res.ok) throw new Error(`fetchDraft HTTP ${res.status}`)
  const json = await res.json()
  // 修复：只返回 data 字段，如果 data 为 null 则返回 null
  return json.data ?? null
}

/**
 * 删除草稿
 * 后端路由：DELETE /api/v1/business/profit/draft
 */
export async function deleteDraft(userId?: string): Promise<void> {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : ''
  const res = await authFetch(`${BASE}/draft${query}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`deleteDraft HTTP ${res.status}`)
}

// ─── 业务记录 CRUD ────────────────────────────────────────────────────────────

export interface BusinessRecord {
  id?: string | number
  userId?: string
  userName?: string
  userEmail?: string
  title?: string
  formData?: Record<string, unknown>
  businessData?: Record<string, unknown>
  result?: Record<string, unknown>
  createTime?: string
  updateTime?: string
  createdAt?: string
  updatedAt?: string
  roleCode?: string
  [key: string]: unknown
}

export interface BusinessListParams {
  page?: number
  pageSize?: number
  keyword?: string
  userId?: string
  isAdmin?: boolean
  roleCode?: string
}

export interface BusinessOpContext {
  userId?: string
  roleCode?: string
}

function pickBusinessData(data: Partial<BusinessRecord>): Record<string, unknown> {
  return (data.businessData ?? data.formData ?? data.result ?? {}) as Record<string, unknown>
}

export async function fetchBusinessList(
  params: BusinessListParams = {}
): Promise<{ success: boolean; data: BusinessRecord[] }> {
  const query = new URLSearchParams()
  if (params.page) query.set('page', String(params.page))
  if (params.pageSize) query.set('pageSize', String(params.pageSize))
  if (params.keyword) query.set('keyword', params.keyword)
  if (params.userId) query.set('user_id', params.userId)
  if (params.roleCode) query.set('role_code', params.roleCode)

  const qs = query.toString()
  const url = qs ? `${BASE}/records?${qs}` : `${BASE}/records`
  const res = await authFetch(url)
  if (!res.ok) throw new Error(`fetchBusinessList HTTP ${res.status}`)
  const json = await res.json()
  return { success: true, data: json.records ?? json.data ?? json.list ?? [] }
}

export async function createBusiness(
  data: Omit<BusinessRecord, 'id'>
): Promise<{ success: boolean; data: BusinessRecord }> {
  const payload = {
    user_id: data.userId,
    user_email: data.userEmail,
    user_name: data.userName,
    business_data: pickBusinessData(data)
  }

  const res = await authFetch(`${BASE}/records`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  if (!res.ok) throw new Error(`createBusiness HTTP ${res.status}`)
  const json = await res.json()
  return { success: true, data: json.data ?? json }
}

export async function updateBusiness(
  id: string | number,
  data: Partial<BusinessRecord>,
  context: BusinessOpContext = {}
): Promise<{ success: boolean; data: BusinessRecord }> {
  const payload = {
    business_data: pickBusinessData(data),
    user_id: data.userId ?? context.userId,
    role_code: data.roleCode ?? context.roleCode
  }

  const res = await authFetch(`${BASE}/records/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  })
  if (!res.ok) throw new Error(`updateBusiness HTTP ${res.status}`)
  const json = await res.json()
  return { success: true, data: json.data ?? json }
}

export async function deleteBusiness(
  id: string | number,
  context: BusinessOpContext = {}
): Promise<void> {
  const query = context.userId ? `?user_id=${encodeURIComponent(context.userId)}` : ''
  const res = await authFetch(`${BASE}/records/${id}${query}`, {
    method: 'DELETE'
  })
  if (!res.ok) throw new Error(`deleteBusiness HTTP ${res.status}`)
}
