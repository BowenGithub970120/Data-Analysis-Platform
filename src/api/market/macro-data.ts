import { authFetch } from '@/utils/http/auth-fetch'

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

export interface MacroDataResponse {
  data: MacroDataRecord[]
  total: number
  page: number
  pageSize: number
  totalPages: number
}

export async function getMacroData(params: Record<string, any>) {
  const query = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      if (Array.isArray(value)) {
        if (value.length > 0) {
          query.append(key, value.join(','))
        }
      } else {
        query.append(key, String(value))
      }
    }
  })
  const res = await authFetch(`/api/v1/market-data/macro?${query.toString()}`)
  return res.json() as Promise<MacroDataResponse>
}

export async function syncMacroData(params: {
  keyword?: string
  limit?: number
  pageSize?: number
  category?: string
}) {
  const query = new URLSearchParams()
  if (params.keyword) query.append('keyword', params.keyword)
  if (params.limit !== undefined) query.append('limit', String(params.limit))
  if (params.pageSize !== undefined) query.append('pageSize', String(params.pageSize))
  if (params.category) query.append('category', params.category)

  const res = await authFetch(`/api/v1/market-data/macro/sync?${query.toString()}`, {
    method: 'POST'
  })
  return res.json() as Promise<{ message: string }>
}

export async function deleteMacroData(id: number) {
  const res = await authFetch(`/api/v1/market-data/macro/${id}`, {
    method: 'DELETE'
  })
  return res.json() as Promise<{ message: string }>
}

export async function batchDeleteMacroData(ids: number[]) {
  const res = await authFetch('/api/v1/market-data/macro/batch-delete', {
    method: 'POST',
    body: JSON.stringify({ ids })
  })
  return res.json() as Promise<{ message: string }>
}

export async function deleteAllMacroData() {
  const res = await authFetch('/api/v1/market-data/macro?confirm=YES', {
    method: 'DELETE'
  })
  return res.json() as Promise<{ message: string }>
}
