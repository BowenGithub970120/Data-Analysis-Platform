import { createRawApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import type { ApiResponse } from '@/types/api'

const api = createRawApi(API_PREFIX.CATTLE_GLOBAL)

export interface USDAMarketPriceItem {
  report_type: string
  report_begin_date: string
  report_end_date: string
  price_dollars_per_cwt: number
  price_yuan_per_kg: number
}

export interface USDAMarketPriceResponse extends ApiResponse<{
  year_range: { start: number; end: number }
  prices: USDAMarketPriceItem[]
  report_types: string[]
}> {}

export function fetchUSDAMarketYears() {
  return api.get<number[]>('/usda-market-price/years')
}

export function fetchUSDAMarketReportTypes() {
  return api.get<string[]>('/usda-market-price/report-types')
}

export function fetchUSDAMarketPrices(startYear: number, endYear: number, reportTypes?: string[]) {
  return api.get<USDAMarketPriceResponse>('/usda-market-price/prices', {
    params: {
      start_year: startYear,
      end_year: endYear,
      report_types: reportTypes?.join(',')
    }
  })
}
