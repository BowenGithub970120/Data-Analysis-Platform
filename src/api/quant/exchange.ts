/**
 * 交易所对接 API（前端客户端）
 * 对接后端 /api/v1/exchange/* 路由
 *
 * ⚠️ 字段名必须与后端 wire format 一致（ADR-056）：
 * 历史版本这里写的是 exchange / api_secret / testnet / side / volume，
 * 而后端读的是 exchange_id / secret / is_testnet / signal_type / amount
 * —— 字段对不上导致 UI 建账户与下单必然失败（且失败被静默吞掉）。
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { post, get, req } = createApi(API_PREFIX.EXCHANGE)

// ── 类型定义 ──

export interface ExchangeAccount {
  id: string
  user_id?: string
  exchange_id: string
  label?: string
  /** true = 测试网；false = 实盘 */
  is_testnet: boolean
  /** 账户级配置 JSON 字符串（实盘账户含限额 max_order_amount / max_daily_amount） */
  config_json?: string
  created_at?: string
  updated_at?: string
  [key: string]: unknown
}

export interface ExchangeAccountPayload {
  /** 交易所标识：binance / okx / bybit / bitget */
  exchange_id: string
  api_key: string
  secret: string
  passphrase?: string
  label?: string
  /** 默认 true（测试网）；实盘必须显式传 false */
  is_testnet?: boolean
  /**
   * 账户级配置 JSON 字符串。
   * 实盘账户必须包含限额（ADR-056 实盘限额必填，缺失即拒单）：
   * `{"max_order_amount": 1000, "max_daily_amount": 5000}`
   */
  config_json?: string
  [key: string]: unknown
}

export interface ConnectionTestResult {
  success: boolean
  message: string
  latency_ms?: number
  [key: string]: unknown
}

/**
 * 下单载荷（ADR-056 破坏性变更：字段名与语义均已变更）
 *
 * - `biz_req_no` **必填**：幂等键，重复提交返回既有订单，不会重复下单
 * - `signal_type` 用信号语义而非 buy/sell：
 *   open_long / add_long / close_long / reduce_long / open_short / add_short / close_short / reduce_short
 * - `live_ack`：实盘账户必须显式传 true，缺失即拒单
 */
export interface ExchangeOrderPayload {
  account_id: string
  symbol: string
  signal_type: string
  amount: number
  /** swap（默认，合约）| spot（现货） */
  market_type?: 'swap' | 'spot'
  /** 幂等键（必填，业务请求号） */
  biz_req_no: string
  /** 实盘账户必须显式确认 */
  live_ack?: boolean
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
/**
 * 下单。失败按语义返回 4xx/5xx（不再返回 HTTP 200 + code:1）：
 * 400 请求非法 / 403 被风控或守门拒绝 / 404 账户不存在 / 502 交易所执行失败
 */
export const placeOrder = (data: ExchangeOrderPayload) =>
  post<Record<string, unknown>>('/order', data)
export const getPositions = (accountId: string) =>
  get<ExchangePosition[]>(`/positions/${accountId}`)
