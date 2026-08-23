import { createRawApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

const _raw = createRawApi('/api/v1/market-data/macro')

export interface MacroDataRecord {
  id: number
  factor_name: string
  category_path: string
  product_category: string
  date: string
  metric_value: number
  unit: string
  price_type: string
  change_value: number
  change_ratio: number
  source?: string
  created_at: string
  updated_at: string
}

export interface MacroDataResponse extends ApiResponse<MacroDataRecord[]> {
  total: number
  page: number
  pageSize: number
  totalPages: number
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export async function getMacroData(params: Record<string, any>) {
  return _raw.get<MacroDataResponse>('', params)
}

export async function syncMacroData(params: {
  keyword?: string
  limit?: number
  pageSize?: number
  category?: string
}) {
  const search = new URLSearchParams()
  if (params.keyword) search.append('keyword', params.keyword)
  if (params.limit !== undefined) search.append('limit', String(params.limit))
  if (params.pageSize !== undefined) search.append('pageSize', String(params.pageSize))
  if (params.category) search.append('category', params.category)
  const qs = search.toString()
  return _raw.post<{ message: string }>(`/sync${qs ? `?${qs}` : ''}`)
}

export async function deleteMacroData(id: number) {
  await _raw.del(`/${id}`)
}

export async function batchDeleteMacroData(ids: number[]) {
  return _raw.post<{ message: string }>('/batch-delete', { ids })
}

export async function deleteAllMacroData() {
  await _raw.del('?confirm=YES')
}
