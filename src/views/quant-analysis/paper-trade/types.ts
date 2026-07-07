/**
 * 模拟交易页面类型定义
 *
 * 与后端 paper_trade_router.py 接口对齐：
 *   GET    /api/v1/paper/accounts
 *   POST   /api/v1/paper/accounts
 *   DELETE /api/v1/paper/accounts/{id}
 *   GET    /api/v1/paper/accounts/{id}
 *   GET    /api/v1/paper/orders
 *   POST   /api/v1/paper/orders
 *   DELETE /api/v1/paper/orders/{id}
 *   GET    /api/v1/paper/positions
 */

/** 模拟账户 */
export interface PaperAccount {
  id: string
  name: string
  initial_cash: number
  current_cash: number
  market_value: number
  total_return: number
  total_return_pct: number
  strategy_id: string | null
  strategy_name?: string | null
  created_at: string
  updated_at?: string
}

/** 下单请求 */
export interface PaperOrder {
  account_id: string
  symbol: string
  side: 'buy' | 'sell'
  order_type: 'market' | 'limit' | 'stop'
  quantity: number
  price?: number
  stop_price?: number
  current_price?: number
}

/** 持仓 */
export interface PaperPosition {
  symbol: string
  quantity: number
  avg_cost: number
  current_price: number
  market_value: number
  unrealized_pnl: number
  unrealized_pnl_pct: number
}

/** 订单记录（委托） */
export interface PaperOrderRecord {
  id: string
  account_id: string
  symbol: string
  side: 'buy' | 'sell'
  order_type: string
  quantity: number
  price: number
  status: 'pending' | 'filled' | 'cancelled' | 'rejected'
  filled_quantity: number
  filled_price: number
  created_at: string
  updated_at?: string
}

/** 创建账户请求体 */
export interface CreateAccountRequest {
  name: string
  initial_cash: number
  strategy_id?: string | null
  strategy_name?: string | null
  strategy_code?: string | null
  strategy_params?: Record<string, unknown>
}
