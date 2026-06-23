/**
 * 利润计算策略工厂
 *
 * 单独的工厂文件，避免循环依赖
 *
 * @module calculations/strategies/profitStrategyFactory
 */

import type { ProfitStrategy } from './profitStrategy'
import { SelfOperatedProfitStrategy } from './selfOperatedStrategy'
import { AgentProfitStrategy } from './agentStrategy'

/**
 * 策略工厂：根据业务模式创建对应的策略
 */
export class ProfitStrategyFactory {
  /**
   * 创建利润计算策略
   *
   * @param businessMode - 业务模式（'self' | 'agent'）
   * @returns 对应的策略实例
   */
  static create(businessMode: 'self' | 'agent'): ProfitStrategy {
    switch (businessMode) {
      case 'agent':
        return new AgentProfitStrategy()
      case 'self':
      default:
        return new SelfOperatedProfitStrategy()
    }
  }
}
