import { getErrorMessage } from '@/utils/error'
import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const _api = createApi(API_PREFIX.FUTURES_DISCOUNT)

// ── Type Definitions ──

export interface CalculationParams {
  futuresOrigin: string
  futuresPart: string
  futuresPercentile: number
  spotOrigin: string
  spotPart: string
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
}

// ── Filter Options ──

export async function getOrigins(supplyType: string) {
  try {
    const result = await _api.get<FilterOptions>(`/filter-options?supply_type=${supplyType}`)
    return { data: result, error: null }
  } catch (error: unknown) {
    return { data: null, error: getErrorMessage(error) }
  }
}

export async function getParts(supplyType: string, origin: string) {
  try {
    const result = await _api.get<FilterOptions>(
      `/filter-options/parts?supply_type=${supplyType}&origin=${encodeURIComponent(origin)}`
    )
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
