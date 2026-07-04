/**
 * 利润分析 API
 * 草稿的保存、读取、删除；业务记录 CRUD
 */

import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const _raw = createRawApi(API_PREFIX.PROFIT)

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
  const json: Record<string, unknown> = await _raw.post('/draft', payload)
  return (json.data ?? json) as DraftData
}

/**
 * 读取当前用户草稿
 * 后端路由：GET /api/v1/business/profit/draft
 */
export async function fetchDraft(userId?: string): Promise<DraftData | null> {
  const params = userId ? { user_id: userId } : undefined
  const json: Record<string, unknown> = await _raw.get('/draft', params)
  return (json.data ?? null) as DraftData | null
}

/**
 * 删除草稿
 * 后端路由：DELETE /api/v1/business/profit/draft
 */
export async function deleteDraft(userId?: string): Promise<void> {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : ''
  await _raw.del(`/draft${query}`)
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
  const query: Record<string, string> = {}
  if (params.page) query.page = String(params.page)
  if (params.pageSize) query.pageSize = String(params.pageSize)
  if (params.keyword) query.keyword = params.keyword
  if (params.userId) query.user_id = params.userId
  if (params.roleCode) query.role_code = params.roleCode

  const json: Record<string, unknown> = await _raw.get('/records', query)
  return { success: true, data: (json.records ?? json.data ?? json.list ?? []) as BusinessRecord[] }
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
  const json: Record<string, unknown> = await _raw.post('/records', payload)
  return { success: true, data: (json.data ?? json) as BusinessRecord }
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
  const json: Record<string, unknown> = await _raw.put(`/records/${id}`, payload)
  return { success: true, data: (json.data ?? json) as BusinessRecord }
}

export async function deleteBusiness(
  id: string | number,
  context: BusinessOpContext = {}
): Promise<void> {
  const query = context.userId ? `?user_id=${encodeURIComponent(context.userId)}` : ''
  await _raw.del(`/records/${id}${query}`)
}
