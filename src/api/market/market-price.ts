import { authFetch } from '@/utils/http/auth-fetch'

export interface MarketPriceRecord {
  id: number
  sku_code: string
  data_source: string
  product_category: string
  origin: string
  feeding_mode: string
  product_name: string
  factory_code: string
  date: string
  supply_type: string
  price_type: string
  price: number
  currency_type: string
  grade: string
  spec?: string
  warehouse?: string
  quantity?: string
  created_at?: string
  updated_at?: string
}

export interface MarketPriceResponse {
  data: MarketPriceRecord[]
  total: number
  page: number
  pageSize: number
  totalPages: number
}

export interface MarketPriceDistinctResponse {
  data_source: string[]
  product_category: string[]
  origin: string[]
  feeding_mode: string[]
  product_name: string[]
  factory_code: string[]
  supply_type: string[]
  price_type: string[]
  currency_type: string[]
  grade: string[]
  spec?: string[]
  warehouse?: string[]
  macroFactorName?: string[]
  macroCategoryPath?: string[]
  macroProductCategory?: string[]
  macroUnit?: string[]
  macroPriceType?: string[]
}

export async function getMarketPrices(params: Record<string, any>) {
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
  const res = await authFetch(`/api/v1/market-data/prices?${query.toString()}`)
  return res.json() as Promise<MarketPriceResponse>
}

export async function getMarketPriceDistinct() {
  const res = await authFetch('/api/v1/market-data/prices/distinct-all')
  return res.json() as Promise<MarketPriceDistinctResponse>
}

export async function deleteMarketPrice(id: number) {
  const res = await authFetch(`/api/v1/market-data/prices/${id}`, {
    method: 'DELETE'
  })
  return res.json() as Promise<{ message: string }>
}

export async function batchDeleteMarketPrices(ids: number[]) {
  const res = await authFetch('/api/v1/market-data/prices/batch-delete', {
    method: 'POST',
    body: JSON.stringify({ ids })
  })
  return res.json() as Promise<{ message: string }>
}
