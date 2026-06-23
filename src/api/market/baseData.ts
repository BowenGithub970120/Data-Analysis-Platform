/**
 * 基础数据 API
 * 利润分析统一通过 Python 后端访问基础数据，走项目内稳定的 `/api/v1` 代理方式。
 */
import { authFetch } from '@/utils/http/auth-fetch'
import type { BankFeeInfo } from '@/views/business-analysis/profit-analysis/utils/types'

// 路径格式：${BASE_DATA_API}/base-data/xxx → /api/v1/base-data/xxx（匹配后端路由）
const BASE_DATA_API: string = import.meta.env?.VITE_BASE_DATA_API_URL || '/api/v1'

function normalizeBaseDataPath(path: string): string {
  if (!path) return '/base-data'
  if (path.startsWith('/api/base-data')) return path.slice(4)
  if (path.startsWith('/base-data')) return path
  return `/base-data${path.startsWith('/') ? path : `/${path}`}`
}

async function baseDataGet<T = any>(
  path: string,
  query?: Record<string, string | number | null | undefined>
): Promise<T> {
  const qs = new URLSearchParams()
  Object.entries(query || {}).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      qs.set(key, String(value))
    }
  })

  const url = `${BASE_DATA_API}${normalizeBaseDataPath(path)}${qs.toString() ? `?${qs.toString()}` : ''}`
  const res = await authFetch(url, { retries: 2, retryDelay: 1000 })
  if (!res.ok) throw new Error(`base-data HTTP ${res.status}: ${path}`)
  return res.json()
}

function normalizeRows<T = unknown>(data: unknown): T[] {
  if (Array.isArray(data)) return data as T[]
  const d = data as { records?: T[]; data?: T[] }
  if (Array.isArray(d?.records)) return d.records!
  if (Array.isArray(d?.data)) return d.data!
  return []
}

// ─── 国别 ─────────────────────────────────────────────────────────────────────

export interface CountryItem {
  id?: string
  name: string
  code?: string
  payment_days?: number
  enabled?: boolean
}

export async function getCountries(): Promise<CountryItem[]> {
  const data = await baseDataGet('/countries')
  const rows = normalizeRows<{ country_name: string }>(data)
  return rows.map((r) => ({ name: r.country_name, enabled: true }))
}

export async function getCountryPaymentDays(country: string): Promise<number> {
  try {
    const data = await baseDataGet(`/countries/${encodeURIComponent(country)}`)
    return data?.default_payment_days ?? 0
  } catch (error) {
    console.error('[baseData->data] request failed:', error)
    return 0
  }
}

// ─── 品类 ─────────────────────────────────────────────────────────────────────

export interface CategoryItem {
  id?: string
  name: string
  code?: string
  vat_rate?: number
  enabled?: boolean
}

export async function getCategories(): Promise<CategoryItem[]> {
  const data = await baseDataGet('/categories')
  const rows = normalizeRows<{ category_name: string }>(data)
  return rows.map((r) => ({ name: r.category_name, enabled: true }))
}

export async function getVatRateByCategory(category: string): Promise<number> {
  try {
    const data = await baseDataGet('/products', { product_name: category })
    const rows = normalizeRows<{ vat_rate?: number }>(data)
    return rows[0]?.vat_rate ?? 0.09
  } catch (error) {
    console.error('[baseData->rows] request failed:', error)
    return 0.09
  }
}

// ─── 产品 ─────────────────────────────────────────────────────────────────────

export interface BaseProductItem {
  id?: string
  name: string
  category?: string
  factory_number?: string
  enabled?: boolean
}

export async function getProducts(): Promise<BaseProductItem[]> {
  const data = await baseDataGet('/products')
  const rows = normalizeRows<{ product_name: string; meat_type?: string }>(data)
  return rows.map((r) => ({
    name: r.product_name,
    category: r.meat_type,
    enabled: true
  }))
}

// ─── 银行 ─────────────────────────────────────────────────────────────────────

export interface PaymentBankItem {
  id?: string
  name: string
  rate?: number
  min_fee?: number
  max_fee?: number
  telegram_fee?: number
  discount_spread?: number
  enabled?: boolean
}

export async function getPaymentBanks(): Promise<PaymentBankItem[]> {
  try {
    const data = await baseDataGet('/payment-banks')
    const rows = normalizeRows<{ bank_name: string }>(data)
    return rows.map((r) => ({ name: r.bank_name, enabled: true }))
  } catch (error) {
    console.error('[baseData->rows] request failed:', error)
    const fallbackData = await baseDataGet('/banks')
    const fallbackRows = normalizeRows<{ bank_name: string }>(fallbackData)
    return fallbackRows.map((r) => ({ name: r.bank_name, enabled: true }))
  }
}

export async function getBankFeeInfo(bankName: string): Promise<BankFeeInfo> {
  try {
    const row = await baseDataGet(`/payment-banks/${encodeURIComponent(bankName)}`)
    return {
      费率: row?.rate ?? 0,
      最低: row?.min_fee ?? 0,
      最高: row?.max_fee ?? 0,
      电报费: row?.telegram_fee ?? 0,
      优惠点差: row?.discount_spread ?? 0
    }
  } catch (error) {
    console.error('[baseData->row] request failed:', error)
    return { 费率: 0.001, 最低: 0, 最高: 0, 电报费: 0, 优惠点差: 0 }
  }
}

// ─── 税率 ─────────────────────────────────────────────────────────────────────

export interface TaxRateItem {
  id?: string
  country: string
  category: string
  tariff_rate: number
  vat_rate: number
  enabled?: boolean
}

export async function getTaxRates(
  country: string,
  category: string
): Promise<{ tariff_rate: number; vat_rate: number }> {
  try {
    const data = await baseDataGet('/tax-rates', { country, category })
    const row = Array.isArray(data) ? data[0] : data
    return {
      tariff_rate: row?.tariff_rate ?? 0.12,
      vat_rate: row?.vat_rate ?? 0.09
    }
  } catch (error) {
    console.error('[baseData->row] request failed:', error)
    return { tariff_rate: 0.12, vat_rate: 0.09 }
  }
}

// ─── 客户 ─────────────────────────────────────────────────────────────────────

export interface CustomerItem {
  id?: string
  name: string
  penalty_rate?: number
  enabled?: boolean
}

export async function getCustomers(): Promise<CustomerItem[]> {
  const data = await baseDataGet('/customers')
  const rows = normalizeRows<{ customer_name: string; default_penalty_rate?: number }>(data)
  return rows.map((r) => ({
    name: r.customer_name,
    penalty_rate: r.default_penalty_rate,
    enabled: true
  }))
}

export async function getCustomerPenaltyRate(customerName: string): Promise<number> {
  try {
    const data = await baseDataGet(`/customers/${encodeURIComponent(customerName)}`)
    return data?.default_penalty_rate ?? 0
  } catch (error) {
    console.error('[baseData->data] request failed:', error)
    return 0
  }
}
