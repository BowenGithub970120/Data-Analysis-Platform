/**
 * 量化交易公共类型定义
 * ====================
 * 统一前端各模块间共享的交易数据结构，避免重复定义。
 *
 * 来源：backtrader.ts Trade + quant-analysis store UnifiedTrade（两者完全一致）
 */

/** 单笔交易记录 */
export interface Trade {
  date: string
  side: 'buy' | 'sell'
  price: number
  volume: number
  amount: number
  commission: number
  pnl: number
  pnl_rate: number
  holding_days?: number
}

/** UnifiedTrade 是 Trade 的别名，兼容 store 层的命名 */
export type UnifiedTrade = Trade

/** 回测摘要指标（精简版，用于 store 持久化） */
export interface BacktestSummaryMetrics {
  totalReturn: number
  annualReturn: number
  maxDrawdown: number
  sharpeRatio: number
  winRate: number
  profitLossRatio: number
  calmarRatio: number
}
