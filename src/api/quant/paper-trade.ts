/**
 * 模拟交易 API（前端客户端）
 * 对接后端 /api/v1/paper/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'

const { req } = createApi(API_PREFIX.PAPER_TRADE)

// ── 数据模型 ──────────────────────────────────────────────────────────────

export interface PaperAccount {
  id: string
  user_id: string
  name: string
  initial_cash: number
  current_cash: number
  strategy_id?: string
  strategy_name?: string
  strategy_code?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  strategy_params?: Record<string, any>
  created_at: string
  updated_at: string
  snapshot?: AccountSnapshot
}

export interface AccountSnapshot {
  account_id: string
  cash: number
  initial_cash: number
  total_position_value: number
  total_equity: number
  total_pnl: number
  total_return: number
  positions: Position[]
  timestamp: string
}

export interface Position {
  symbol: string
  quantity: number
  avg_cost: number
  realized_pnl: number
  market_value: number
}

export type OrderSide = 'buy' | 'sell'
export type OrderType = 'market' | 'limit' | 'stop'
export type OrderStatus =
  | 'created'
  | 'pending'
  | 'partially_filled'
  | 'filled'
  | 'cancelled'
  | 'rejected'

export interface PaperOrder {
  id: string
  account_id: string
  symbol: string
  side: OrderSide
  order_type: OrderType
  quantity: number
  price?: number
  stop_price?: number
  status: OrderStatus
  filled_qty: number
  avg_fill_price: number
  commission: number
  created_at: string
  updated_at: string
  filled_at?: string
  reject_reason?: string
}

export interface PaperAccountAnalysis {
  task_id: string
  strategy_id?: string
  strategy_name?: string
  strategy_code?: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  strategy_params?: Record<string, any>
  symbol: string
  metrics: Record<string, number>
  equity_curve: Array<{ date: string; total_assets: number; cash: number; position_value: number }>
  drawdown_curve: Array<{ date: string; drawdown: number; peak: number }>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  trades: Array<Record<string, any>>
  created_at: string
}

export interface SubmitOrderPayload {
  account_id: string
  symbol: string
  side: OrderSide
  order_type: OrderType
  quantity: number
  price?: number
  stop_price?: number
  current_price?: number
}

// ── API 客户端 ─────────────────────────────────────────────────────────────

export const paperTradeApi = {
  // ── 账户管理 ──────────────────────────────────────────────────────

  /** 获取所有模拟账户 */
  listAccounts() {
    return req<PaperAccount[]>('/accounts')
  },

  /** 创建模拟账户 */
  createAccount(payload: {
    name: string
    initial_cash?: number
    strategy_id?: string
    strategy_name?: string
    strategy_code?: string
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    strategy_params?: Record<string, any>
  }) {
    return req<PaperAccount>('/accounts', { method: 'POST', body: payload })
  },

  /** 删除模拟账户 */
  deleteAccount(accountId: string) {
    return req<{ deleted: boolean; id: string }>(`/accounts/${accountId}`, { method: 'DELETE' })
  },

  /** 获取账户详情 + 持仓快照 */
  getAccount(accountId: string) {
    return req<PaperAccount>(`/accounts/${accountId}`)
  },

  /** 获取账户分析数据 */
  getAccountAnalysis(accountId: string) {
    return req<PaperAccountAnalysis>(`/accounts/${accountId}/analysis`)
  },

  /** 获取账户月度收益 */
  getMonthlyReturns(accountId: string) {
    return req<{
      years: number[]
      items: Array<{ year: number; month: number; return: number; pnl: number }>
    }>(`/accounts/${accountId}/monthly-returns`)
  },

  // ── 订单管理 ──────────────────────────────────────────────────────

  /** 提交订单（立即撮合） */
  submitOrder(payload: SubmitOrderPayload) {
    return req<PaperOrder>('/orders', { method: 'POST', body: payload })
  },

  /** 获取订单列表 */
  listOrders(accountId: string, status?: OrderStatus) {
    const qs = new URLSearchParams({ account_id: accountId })
    if (status) qs.set('status', status)
    return req<PaperOrder[]>(`/orders?${qs.toString()}`)
  },

  /** 撤单 */
  cancelOrder(orderId: string, accountId: string) {
    return req<PaperOrder>(`/orders/${orderId}?account_id=${accountId}`, { method: 'DELETE' })
  },

  // ── 持仓 ──────────────────────────────────────────────────────────

  /** 获取当前持仓 */
  getPositions(accountId: string) {
    return req<Position[]>(`/positions?account_id=${accountId}`)
  },

  /** 推送行情更新（触发撮合） */
  updatePrices(accountId: string, prices: Record<string, number>) {
    return req<AccountSnapshot>('/prices', {
      method: 'POST',
      body: { account_id: accountId, prices }
    })
  }
}

export default paperTradeApi
