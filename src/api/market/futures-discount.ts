import { getErrorMessage } from '@/utils/error'
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const _api = createApi(API_PREFIX.FUTURES_DISCOUNT)

// ── Type Definitions ──

export interface CalculationParams {
  futuresDataSources: string[]
  futuresOrigin: string
  futuresPart: string
  futuresPercentile: number
  spotDataSources: string[]
  spotOrigin: string
  spotPart: string
  spotFactoryCode?: string
  spotPercentile: number
  tariffRate: number
  vatRate: number
  annualFundingCostRate: number
  firstPaymentRatio: number
  firstPaymentDays: number
  secondPaymentRatio: number
  secondPaymentDays: number
  finalPaymentRatio: number
  finalPaymentDays: number
  miscFees: number
}

export interface SpotConvertedPoint {
  date: string
  futuresPrice: number
  spotPrice: number
  exchangeRate: number
  convertedPrice: number
  spread: number
  spreadRate: number
}

export interface CalculateRequest {
  startDate: string
  endDate: string
  params: CalculationParams
}

export interface CalculateResult {
  points: SpotConvertedPoint[]
  avgSpread: number
  avgSpreadRate: number
}

export interface FilterOptions {
  origins: string[]
  parts: string[]
  dataSources?: string[]
}

// ── Filter Options ──

export async function getDataSources(supplyType: string) {
  try {
    const result = await _api.get<FilterOptions>(
      `/filter-options/data-sources?supply_type=${supplyType}`
    )
    return { data: result, error: null }
  } catch (error: unknown) {
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getOrigins(supplyType: string, dataSources?: string) {
  try {
    let url = `/filter-options?supply_type=${supplyType}`
    if (dataSources) {
      url += `&data_sources=${encodeURIComponent(dataSources)}`
    }
    const result = await _api.get<FilterOptions>(url)
    return { data: result, error: null }
  } catch (error: unknown) {
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getParts(supplyType: string, origin: string, dataSources?: string) {
  try {
    let url = `/filter-options/parts?supply_type=${supplyType}&origin=${encodeURIComponent(origin)}`
    if (dataSources) {
      url += `&data_sources=${encodeURIComponent(dataSources)}`
    }
    const result = await _api.get<FilterOptions>(url)
    return { data: result, error: null }
  } catch (error: unknown) {
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getFactoryCodes(
  supplyType: string,
  origin: string,
  part: string,
  dataSources?: string
) {
  try {
    let url = `/filter-options/factory-codes?supply_type=${supplyType}&origin=${encodeURIComponent(
      origin
    )}&part=${encodeURIComponent(part)}`
    if (dataSources) {
      url += `&data_sources=${encodeURIComponent(dataSources)}`
    }
    const result = await _api.get<{ factoryCodes: string[] }>(url)
    return { data: result, error: null }
  } catch (error: unknown) {
    return { data: null, error: getErrorMessage(error) }
  }
}

// ── Calculation ──

export async function calculateFuturesDiscount(req: CalculateRequest) {
  try {
    const result = await _api.post<CalculateResult>('/calculate', req)
    return { data: result, error: null }
  } catch (error: unknown) {
    return { data: null, error: getErrorMessage(error) }
  }
}
