import { createRawApi } from '@/utils/http/api-base'
import type { ApiResponse } from '@/types/api'

const _raw = createRawApi('/api/v1/market-data/prices')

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

export interface MarketPriceResponse extends ApiResponse<MarketPriceRecord[]> {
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

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export async function getMarketPrices(params: Record<string, any>) {
  return _raw.get<MarketPriceResponse>('', params)
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export async function getMarketPriceDistinct(params?: Record<string, any>) {
  return _raw.get<MarketPriceDistinctResponse>('/distinct-all', params)
}

export async function deleteMarketPrice(id: number) {
  await _raw.del(`/${id}`)
}

export async function batchDeleteMarketPrices(ids: number[]) {
  return _raw.post<{ message: string }>('/batch-delete', { ids })
}
