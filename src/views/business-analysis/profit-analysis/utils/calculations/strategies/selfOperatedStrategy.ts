/**
 * 自营模式利润计算策略
 *
 * 自营模式的核心逻辑：
 * - 净利润 = 销售收入（不含税）- 总成本
 * - 净利率 = 净利润 / 销售收入（不含税）
 * - 通过销售差价获利
 *
 * @module calculations/strategies/selfOperatedStrategy
 */

import { AbstractProfitStrategy } from './profitStrategy'
import type { ProfitCalculationContext } from './profitStrategy'

/**
 * 自营模式利润计算策略
 */
export class SelfOperatedProfitStrategy extends AbstractProfitStrategy {
  /**
   * 计算净利润
   *
   * 自营模式：净利润 = 销售收入（不含税）- 总成本
   */
  calculateNetProfit(context: ProfitCalculationContext): number {
    const { taxData } = context
    const { salesRevenueExVAT } = taxData
    const totalCost = this.calculateTotalCost(context)

    return salesRevenueExVAT - totalCost
  }

  /**
   * 计算净利率
   *
   * 自营模式：净利率 = 净利润 / 销售收入（不含税）
   */
  calculateProfitRate(context: ProfitCalculationContext, netProfit: number): number {
    const { taxData } = context
    const { salesRevenueExVAT } = taxData

    if (salesRevenueExVAT <= 0) {
      return 0
    }

    return (netProfit / salesRevenueExVAT) * 100
  }

  /**
   * 获取最低保本价计算基数（接口要求实现，自营模式语义为总成本）
   *
   * 注意：此方法名 getAgentIncome 源自代理模式的概念，在自营模式下无「代理收入」概念。
   * 自营模式中此方法仅作为接口占位实现，返回总成本供最低保本价推导使用。
   * 如需获取自营模式的营业收入，请使用 getRevenueBase()。
   */
  getAgentIncome(context: ProfitCalculationContext): number {
    return this.calculateTotalCost(context)
  }

  /**
   * 获取利润率计算基数
   *
   * 自营模式：revenueBase = salesRevenueExVAT（不含税销售收入）
   */
  getRevenueBase(context: ProfitCalculationContext): number {
    const { taxData } = context
    return taxData.salesRevenueExVAT
  }

  /**
   * 计算额外收益
   *
   * 自营模式：没有额外收益，全部返回 0
   */
  calculateAdditionalRevenues(_context: ProfitCalculationContext): {
    clientServiceFeeRevenue: number
    exchangeRateBenefit: number
    otherFeesRevenue: number
    warehouseFeesRevenue: number
  } {
    // 自营模式没有这些额外收益
    return {
      clientServiceFeeRevenue: 0,
      exchangeRateBenefit: 0,
      otherFeesRevenue: 0,
      warehouseFeesRevenue: 0
    }
  }
}
