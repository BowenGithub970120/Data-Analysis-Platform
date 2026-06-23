/**
 * 交易所对接 API（前端客户端）
 * 对接后端 /api/v1/exchange/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { post, get, req } = createApi(API_PREFIX.EXCHANGE)

// ── 类型定义 ──

export interface ExchangeAccount {
  id: string
  exchange: string
  label?: string
  api_key?: string
  account_id?: string
  testnet?: boolean
  created_at?: string
  [key: string]: unknown
}

export interface ExchangeAccountPayload {
  exchange: string
  label?: string
  api_key: string
  api_secret?: string
  passphrase?: string
  testnet?: boolean
  [key: string]: unknown
}

export interface ConnectionTestResult {
  success: boolean
  message: string
  latency_ms?: number
  [key: string]: unknown
}

export interface ExchangeOrderPayload {
  account_id: string
  symbol: string
  side: 'buy' | 'sell'
  volume: number
  price?: number
  order_type?: 'MARKET' | 'LIMIT'
  [key: string]: unknown
}

export interface ExchangePosition {
  symbol: string
  volume: number
  avg_cost: number
  market_value?: number
  unrealized_pnl?: number
  [key: string]: unknown
}

// ── API 端点 ──

export const createAccount = (data: ExchangeAccountPayload) =>
  post<ExchangeAccount>('/accounts', data)
export const listAccounts = () => get<ExchangeAccount[]>('/accounts')
export const deleteAccount = (id: string) =>
  req<{ deleted: boolean }>(`/accounts/${id}`, { method: 'DELETE' })
export const testConnection = (id: string) => post<ConnectionTestResult>(`/accounts/${id}/test`)
export const testConnectionDirect = (data: ExchangeAccountPayload) =>
  post<ConnectionTestResult>('/test-connection', data)
export const placeOrder = (data: ExchangeOrderPayload) =>
  post<Record<string, unknown>>('/order', data)
export const getPositions = (accountId: string) =>
  get<ExchangePosition[]>(`/positions/${accountId}`)
