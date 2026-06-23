/**
 * 代理模式利润计算策略
 *
 * 代理模式的核心逻辑：
 * - 净利润 = 服务费收益 - 资金成本 + 汇率优惠收益 + 其他费用收益(净) + 仓储费用收益(净) - 我司承担的印花税
 * - 营业收入基数（agentIncome）= 客户实际付出的全额费用（不含税）
 *   = totalCost - 资金成本 + 服务费收益 + 汇率优惠 + 客户其他费用全额 + 客户仓储费全额 - 转嫁印花税
 * - 净利率 = 净利润 / agentIncome
 * - 通过服务费获利，而非销售差价
 *
 * @module calculations/strategies/agentStrategy
 */

import { AbstractProfitStrategy } from './profitStrategy'
import type { ProfitCalculationContext } from './profitStrategy'
import { getMinDate, getDaysBetweenInclusive } from '../../helpers'
import { MAX_PROFIT_RATE, MIN_PROFIT_RATE } from '../../constants'

/**
 * 代理模式利润计算策略
 */
export class AgentProfitStrategy extends AbstractProfitStrategy {
  /**
   * 计算净利润
   *
   * 代理模式：
   * - 我司承担印花税：净利润 = 服务费收益 - 资金成本 + 汇率优惠收益 + 其他费用收益 + 仓储费用收益 - 印花税
   * - 我司不承担印花税：净利润 = 服务费收益 - 资金成本 + 汇率优惠收益 + 其他费用收益 + 仓储费用收益（印花税已转嫁给客户）
   */
  calculateNetProfit(context: ProfitCalculationContext): number {
    const { form, fundData, taxData } = context
    const { totalFundCost } = fundData
    const { stampPurchase, stampSales } = taxData

    const additionalRevenues = this.calculateAdditionalRevenues(context)
    const { clientServiceFeeRevenue, exchangeRateBenefit, otherFeesRevenue, warehouseFeesRevenue } =
      additionalRevenues

    // 我司实际承担的印花税（勾选承担时才从利润中扣除）
    const stampBorne =
      (form.tax?.stampPurchasePaid ? stampPurchase : 0) +
      (form.tax?.stampSalesPaid ? stampSales : 0)

    return (
      clientServiceFeeRevenue -
      totalFundCost +
      exchangeRateBenefit +
      otherFeesRevenue +
      warehouseFeesRevenue -
      stampBorne
    )
  }

  /**
   * 计算净利率
   *
   * 代理模式：净利率 = 净利润 / agentIncome
   * agentIncome = 客户实际付出的全额费用（不含税）
   * = totalCost - 资金成本 + 服务费收益 + 汇率优惠 + 客户其他费用全额 + 客户仓储费全额 - 转嫁印花税
   */
  calculateProfitRate(context: ProfitCalculationContext, netProfit: number): number {
    // 代理模式的收入基数 = 客户实际付出的全额费用（不含税）
    const agentIncome = this.getAgentIncome(context)

    if (agentIncome <= 0) {
      return 0
    }

    const rate = (netProfit / agentIncome) * 100

    // 裁切极端值，与自营模式保持一致
    if (!isFinite(rate)) return 0
    if (rate > MAX_PROFIT_RATE) return MAX_PROFIT_RATE
    if (rate < MIN_PROFIT_RATE) return MIN_PROFIT_RATE
    return rate
  }

  /**
   * 获取代理收入基数（agentIncome）
   *
   * 代理模式：agentIncome = 客户实际付出的全额费用（不含税）
   * = totalCost - 资金成本                    // 代垫成本（客户还款部分）
   * + clientServiceFeeRevenue               // 服务费（全额）
   * + exchangeRateBenefit                   // 汇率优惠（差额归我司，即全额）
   * + clientOtherFees                       // 客户其他费用全额
   * + clientWarehouseFeesTotal              // 客户仓储费全额
   * - stampPassThrough                      // 转嫁印花税（已在totalCost中需扣除）
   * totalCost 已含完整印花税，不承担时需从基数中扣除
   */
  getAgentIncome(context: ProfitCalculationContext): number {
    const { form, fundData, taxData, basicData } = context
    const { totalFundCost } = fundData
    const { stampPurchase, stampSales } = taxData
    const { weight, today, settlementDate } = basicData
    const totalCost = this.calculateTotalCost(context)
    const { clientServiceFeeRevenue, exchangeRateBenefit } =
      this.calculateAdditionalRevenues(context)

    // 印花税转嫁部分
    const stampPurchasePassThrough = !form.tax?.stampPurchasePaid ? stampPurchase : 0
    const stampSalesPassThrough = !form.tax?.stampSalesPaid ? stampSales : 0

    // 客户其他费用全额（不是净收益）
    const clientOtherFees = form.sales.clientOtherFees || 0

    // 客户仓储费全额（不是净收益）
    const clientWarehouseUnitPrice =
      form.sales.clientWarehouseUnitPrice ?? form.warehouse.unitPrice ?? 0
    const clientInOutFee = form.sales.clientInOutFee ?? form.warehouse.inOutFee ?? 0
    const warehouseDate = form.goods.warehouseDate ? new Date(form.goods.warehouseDate) : today
    const maxStorageDate = getMinDate(settlementDate, today)
    const storageDays = getDaysBetweenInclusive(warehouseDate, maxStorageDate)
    const clientWarehouseFeesTotal =
      clientWarehouseUnitPrice * weight * storageDays + clientInOutFee * weight

    return (
      totalCost -
      totalFundCost +
      clientServiceFeeRevenue +
      exchangeRateBenefit +
      clientOtherFees +
      clientWarehouseFeesTotal -
      stampPurchasePassThrough -
      stampSalesPassThrough
    )
  }

  /**
   * 获取利润率计算基数
   *
   * 代理模式：revenueBase = agentIncome（客户实际付出的全额费用）
   */
  getRevenueBase(context: ProfitCalculationContext): number {
    return this.getAgentIncome(context)
  }

  /**
   * 计算额外收益
   *
   * 代理模式有多种额外收益：
   * 1. 客户服务费收益（已在 fundData 中计算）
   * 2. 汇率优惠收益
   * 3. 其他费用收益
   * 4. 仓储费用收益
   */
  calculateAdditionalRevenues(context: ProfitCalculationContext): {
    clientServiceFeeRevenue: number
    exchangeRateBenefit: number
    otherFeesRevenue: number
    warehouseFeesRevenue: number
  } {
    const { form, basicData, purchaseData, taxData, warehouseData, fundData } = context
    const { weight, today, settlementDate } = basicData
    const { bankFeesCost, totalExchangeRateBenefit } = purchaseData
    const { customsFees } = taxData

    // 1. 客户服务费收益（已在 fundData 中计算）
    const clientServiceFeeRevenue = fundData.clientServiceFeeRevenue

    // 2. 汇率优惠收益（已在 purchaseData 中计算）
    const exchangeRateBenefit = totalExchangeRateBenefit

    // 3. 其他费用收益 = 客户其他费用 - (银行费用成本 + 清关费用成本)
    const clientOtherFees = form.sales.clientOtherFees || 0
    const otherFeesRevenue = clientOtherFees - (bankFeesCost + customsFees)

    // 4. 仓储费用收益
    const warehouseFeesRevenue = this.calculateWarehouseFeesRevenue(context)

    return {
      clientServiceFeeRevenue,
      exchangeRateBenefit,
      otherFeesRevenue,
      warehouseFeesRevenue
    }
  }

  /**
   * 计算仓储费用收益
   *
   * 仓储费用收益 = (客户仓储费 - 实际仓储费) + (客户出入库费 - 实际出入库费)
   * - 仓储费按天累计
   * - 出入库费固定不变
   */
  private calculateWarehouseFeesRevenue(context: ProfitCalculationContext): number {
    const { form, basicData } = context
    const { weight, today, settlementDate } = basicData

    // 获取客户和实际的仓储费率
    const clientWarehouseUnitPrice =
      form.sales.clientWarehouseUnitPrice ?? form.warehouse.unitPrice ?? 0
    const clientInOutFee = form.sales.clientInOutFee ?? form.warehouse.inOutFee ?? 0
    const actualWarehouseUnitPrice = form.warehouse.unitPrice ?? 0
    const actualInOutFee = form.warehouse.inOutFee ?? 0

    // 计算仓储天数（从入库日期到结算日期，使用 min(结算日期, 当前日期)）
    const warehouseDate = form.goods.warehouseDate ? new Date(form.goods.warehouseDate) : today
    const maxStorageDate = getMinDate(settlementDate, today)
    const storageDays = getDaysBetweenInclusive(warehouseDate, maxStorageDate)

    // 仓储费收益（按天累计）
    const storageFeeRevenue =
      (clientWarehouseUnitPrice - actualWarehouseUnitPrice) * weight * storageDays

    // 出入库费收益（固定金额）
    const inOutFeeRevenue = (clientInOutFee - actualInOutFee) * weight

    // 总仓储费用收益
    return storageFeeRevenue + inOutFeeRevenue
  }
}
