/**
 * 前端风控校验工具（P3-3）
 *
 * 模拟交易（paper-trade）下单前本地风控校验，
 * 与实盘交易的风控参数保持一致。
 *
 * 风控规则：
 * - max_single_order_value: 单笔订单金额上限
 * - max_daily_loss: 日累计亏损上限
 * - max_position_pct: 单只标的持仓占比上限
 */

export interface RiskParams {
  max_single_order_value: number
  max_daily_loss: number
  max_position_pct: number
  allow_market_open: boolean
  allow_trading_time_check: boolean
}

export interface OrderCheckInput {
  symbol: string
  side: 'buy' | 'sell'
  quantity: number
  price: number
  currentPrice?: number
  /** 当前账户总资产 */
  totalEquity: number
  /** 当前账户现金 */
  currentCash: number
  /** 当日已实现亏损 */
  dailyPnl: number
  /** 该标的当前持仓市值 */
  symbolPositionValue: number
}

export interface RiskCheckResult {
  passed: boolean
  reason?: string
}

const DEFAULT_RISK_PARAMS: RiskParams = {
  max_single_order_value: 500000,
  max_daily_loss: 50000,
  max_position_pct: 30,
  allow_market_open: true,
  allow_trading_time_check: true
}

/**
 * 校验下单是否通过风控规则
 * @returns 校验结果（passed + 失败原因）
 */
export function validatePaperTradeOrder(
  input: OrderCheckInput,
  riskParams: Partial<RiskParams> = {}
): RiskCheckResult {
  const params = { ...DEFAULT_RISK_PARAMS, ...riskParams }
  const orderValue = input.quantity * (input.currentPrice || input.price)

  // 1. 单笔订单金额限制
  if (orderValue > params.max_single_order_value) {
    return {
      passed: false,
      reason: `单笔订单金额 ¥${orderValue.toLocaleString()} 超过上限 ¥${params.max_single_order_value.toLocaleString()}`
    }
  }

  // 2. 日累计亏损限制
  if (input.dailyPnl < -params.max_daily_loss) {
    return {
      passed: false,
      reason: `当日累计亏损 ¥${Math.abs(input.dailyPnl).toLocaleString()} 已超过上限 ¥${params.max_daily_loss.toLocaleString()}`
    }
  }

  // 3. 买入时检查现金是否足够
  if (input.side === 'buy' && orderValue > input.currentCash) {
    return {
      passed: false,
      reason: `买入金额 ¥${orderValue.toLocaleString()} 超过可用现金 ¥${input.currentCash.toLocaleString()}`
    }
  }

  // 4. 单只持仓占比限制（买入时检查）
  if (input.side === 'buy') {
    const newPositionValue = input.symbolPositionValue + orderValue
    const newPct = input.totalEquity > 0 ? (newPositionValue / input.totalEquity) * 100 : 0
    if (newPct > params.max_position_pct) {
      return {
        passed: false,
        reason: `买入后该标持仓占比 ${newPct.toFixed(1)}% 超过上限 ${params.max_position_pct}%`
      }
    }
  }

  // 5. 交易时间检查
  if (params.allow_trading_time_check) {
    const now = new Date()
    const hour = now.getHours()
    const minute = now.getMinutes()
    const timeInMin = hour * 60 + minute
    const isWeekend = now.getDay() === 0 || now.getDay() === 6
    // 9:30-11:30, 13:00-15:00
    const inMorningSession = timeInMin >= 570 && timeInMin <= 690
    const inAfternoonSession = timeInMin >= 780 && timeInMin <= 900
    if (isWeekend || (!inMorningSession && !inAfternoonSession)) {
      return {
        passed: false,
        reason: '当前不在交易时段（交易日 9:30-11:30, 13:00-15:00）'
      }
    }
  }

  return { passed: true }
}
