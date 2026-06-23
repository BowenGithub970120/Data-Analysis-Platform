/**
 * 利润计算策略模式
 *
 * 将自营模式和代理模式的利润计算逻辑完全隔离，消除散落的 if 分支
 *
 * @module calculations/strategies/profitStrategy
 */

import type { BasicDataResult } from '../basicData'
import type { PurchaseDataResult } from '../purchaseData'
import type { TaxDataResult } from '../taxData'
import type { WarehouseDataResult } from '../warehouseData'
import type { FundDataResult } from '../fundData'
import type { ProfitFormData } from '../../types'

/**
 * 利润计算上下文数据
 */
export interface ProfitCalculationContext {
  form: ProfitFormData
  basicData: BasicDataResult
  purchaseData: PurchaseDataResult
  taxData: TaxDataResult
  warehouseData: WarehouseDataResult
  fundData: FundDataResult
}

/**
 * 利润计算结果
 */
export interface ProfitCalculationResult {
  netProfit: number
  profitRate: number
  additionalRevenues: {
    clientServiceFeeRevenue: number
    exchangeRateBenefit: number
    otherFeesRevenue: number
    warehouseFeesRevenue: number
  }
}

/**
 * 利润计算策略接口
 *
 * 定义了利润计算的标准流程，不同业务模式实现不同的计算逻辑
 */
export interface ProfitStrategy {
  /**
   * 计算净利润
   *
   * @param context - 计算上下文
   * @returns 净利润（元）
   */
  calculateNetProfit(context: ProfitCalculationContext): number

  /**
   * 计算净利率
   *
   * @param context - 计算上下文
   * @param netProfit - 净利润
   * @returns 净利率（%）
   */
  calculateProfitRate(context: ProfitCalculationContext, netProfit: number): number

  /**
   * 获取代理收入基数（agentIncome）
   *
   * 用于代理模式的净利率分母和单价推导：
   * - 代理模式：agentIncome = totalCost - 资金成本
   *   + clientServiceFeeRevenue（服务费收益）
   *   + exchangeRateBenefit（汇率优惠收益）
   *   + clientOtherFees（客户其他费用全额）
   *   + clientWarehouseFeesTotal（客户仓储费全额）
   *   - stampPurchasePassThrough（转嫁的采购印花税）
   *   - stampSalesPassThrough（转嫁的销售印花税）
   *   （代表客户实际为代理服务支付的有效金额）
   * - 自营模式：无代理收入概念，返回 totalCost 作为占位实现
   *
   * @param context - 计算上下文
   * @returns 代理收入基数（代理模式）或总成本（自营模式）
   */
  getAgentIncome(context: ProfitCalculationContext): number

  /**
   * 获取利润率计算基数（revenueBase）
   *
   * 代理模式：revenueBase = agentIncome（totalCost - 资金成本 + 服务费收益）
   * 自营模式：revenueBase = salesRevenueExVAT（不含税销售收入）
   *
   * @param context - 计算上下文
   * @returns 利润率计算基数
   */
  getRevenueBase(context: ProfitCalculationContext): number

  /**
   * 计算额外收益
   *
   * 代理模式有多种额外收益，自营模式没有
   *
   * @param context - 计算上下文
   * @returns 额外收益明细
   */
  calculateAdditionalRevenues(context: ProfitCalculationContext): {
    clientServiceFeeRevenue: number
    exchangeRateBenefit: number
    otherFeesRevenue: number
    warehouseFeesRevenue: number
  }

  /**
   * 执行完整的利润计算
   *
   * 这是策略模式的主入口，协调所有计算步骤
   *
   * @param context - 计算上下文
   * @returns 利润计算结果
   */
  calculate(context: ProfitCalculationContext): ProfitCalculationResult
}

/**
 * 抽象基类：提供通用的计算流程
 */
export abstract class AbstractProfitStrategy implements ProfitStrategy {
  /**
   * 模板方法：定义计算流程
   */
  calculate(context: ProfitCalculationContext): ProfitCalculationResult {
    const additionalRevenues = this.calculateAdditionalRevenues(context)
    const netProfit = this.calculateNetProfit(context)
    const profitRate = this.calculateProfitRate(context, netProfit)

    return {
      netProfit,
      profitRate,
      additionalRevenues
    }
  }

  abstract calculateNetProfit(context: ProfitCalculationContext): number
  abstract calculateProfitRate(context: ProfitCalculationContext, netProfit: number): number
  abstract getAgentIncome(context: ProfitCalculationContext): number
  abstract getRevenueBase(context: ProfitCalculationContext): number
  abstract calculateAdditionalRevenues(context: ProfitCalculationContext): {
    clientServiceFeeRevenue: number
    exchangeRateBenefit: number
    otherFeesRevenue: number
    warehouseFeesRevenue: number
  }

  /**
   * 辅助方法：计算总成本
   */
  protected calculateTotalCost(context: ProfitCalculationContext): number {
    const { purchaseData, taxData, warehouseData, fundData } = context
    const { totalPaymentRMB, bankFeesCost } = purchaseData
    const { customsDuty, customsFees, otherTaxCost, stampTaxCost } = taxData
    const { warehouseCost } = warehouseData
    const { totalFundCost } = fundData

    const purchaseCost = totalPaymentRMB + customsDuty
    const adjustedOtherTaxCost = otherTaxCost + customsFees

    return (
      purchaseCost +
      adjustedOtherTaxCost +
      stampTaxCost +
      warehouseCost +
      totalFundCost +
      bankFeesCost
    )
  }
}
