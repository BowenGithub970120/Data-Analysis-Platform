/**
 * 利润计算策略模式导出
 *
 * @module calculations/strategies
 */

export { ProfitStrategyFactory } from './profitStrategyFactory'
export type {
  ProfitStrategy,
  ProfitCalculationContext,
  ProfitCalculationResult
} from './profitStrategy'
export { SelfOperatedProfitStrategy } from './selfOperatedStrategy'
export { AgentProfitStrategy } from './agentStrategy'
