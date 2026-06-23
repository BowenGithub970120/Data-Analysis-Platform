/**
 * 利润计算模块 - 利润计算
 *
 * 提供利润、利润率、资金利润率的计算功能
 *
 * @module calculations/profitData
 */

import {
  getDaysInYear,
  formatAmount,
  calculateReceiptAmount,
  calculateReceiptWeightedDays,
  calculateReceiptFundRevenue,
  getMinDate,
  getDaysBetweenInclusive
} from '../helpers'
import {
  FULL_PERCENTAGE,
  MIN_FUND_OCCUPATION,
  MAX_PROFIT_RATE,
  MIN_PROFIT_RATE,
  MAX_ANNUALIZATION_FACTOR,
  MAX_PROFIT_RATE_LIMIT,
  CONSTRUCTION_TAX_RATE,
  SHORT_PERIOD_THRESHOLD
} from '../constants'
import type { BasicDataResult } from './basicData'
import type { PurchaseDataResult } from './purchaseData'
import type { TaxDataResult } from './taxData'
import type { WarehouseDataResult } from './warehouseData'
import type { ProfitFormData, ReceiptInfo } from '../types'
import type { FundDataResult } from './fundData'
import { ProfitStrategyFactory } from './strategies'
import type { ProfitCalculationContext } from './strategies'

/**
 * 计算最低销售单价（考虑城建税的循环依赖）
 *
 * 由于城建税依赖于销售单价，形成循环依赖，使用推导公式一次性计算。
 * 印花税不征增值税，但需参与城建税基数推导。
 *
 * 推导过程（设 P=含税单价, W=重量, v=增值税率, t=城建税率, C₀=固定成本(不含城建税/印花税), S=印花税, V_in=进项增值税）：
 * 保本条件：不含税收入 = C₀ + 城建税 + S
 *   P·W/(1+v) = C₀ + [P·W·v/(1+v) - V_in]·t + S
 * 整理得：
 *   P = [(C₀ - V_in·t + S) × (1+v)] / [W × (1 - v·t)]
 *
 * @param fixedCostExStamp - 固定成本（不含城建税、不含印花税）
 * @param stampTaxCost - 印花税成本
 * @param importVAT - 进项增值税
 * @param salesVatRate - 销售增值税率（小数形式）
 * @param weight - 重量
 * @returns 最低销售单价（含税）
 */
function calculateTrueMinSalesPrice(
  fixedCostExStamp: number,
  stampTaxCost: number,
  importVAT: number,
  salesVatRate: number,
  weight: number
): number {
  if (weight <= 0) return 0

  // 先估算是否会产生应缴增值税
  const estimatedPrice =
    ((fixedCostExStamp + stampTaxCost - importVAT * CONSTRUCTION_TAX_RATE) * (1 + salesVatRate)) /
    (weight * (1 - salesVatRate * CONSTRUCTION_TAX_RATE))
  const estimatedPayableVAT =
    (estimatedPrice / (1 + salesVatRate)) * weight * salesVatRate - importVAT

  if (estimatedPayableVAT <= 0) {
    // 应缴增值税 <= 0，城建税为 0，简化公式：P = (C₀ + S) × (1+v) / W
    return ((fixedCostExStamp + stampTaxCost) * (1 + salesVatRate)) / weight
  }

  // 应缴增值税 > 0，使用完整推导公式
  // P = [(C₀ - V_in·t + S) × (1+v)] / [W × (1 - v·t)]
  const numerator =
    (fixedCostExStamp - importVAT * CONSTRUCTION_TAX_RATE + stampTaxCost) * (1 + salesVatRate)
  const denominator = weight * (1 - salesVatRate * CONSTRUCTION_TAX_RATE)

  return numerator / denominator
}

/**
 * 收款明细（内部计算使用数字类型）
 */
export interface ReceiptDetail {
  index: number
  depositRatio: number
  depositExchangeRate: number
  depositAmount: number
  fundRevenue: number
}

/**
 * 利润数据计算结果
 */
export interface ProfitDataResult {
  receiptsDetails: ReceiptDetail[]
  totalReceiptRevenue: number
  purchaseCost: number
  totalCost: number
  minSalesPrice: number
  netProfit: number
  profitRate: number
  fundProfitRate: number
  clientServiceFeeRevenue: number // 客户服务费收益
  exchangeRateBenefit: number // 汇率优惠收益
  otherFeesRevenue: number // 其他费用收益
  warehouseFeesRevenue: number // 仓储费用收益
  otherTaxCost: number // 调整后的其他税费成本
  agentIncome: number // 代理模式营业收入基数（客户实际付出的全额：totalCost - 资金成本 + 服务费 + 汇率优惠 + 客户其他费用全额 + 客户仓储费全额 - 转嫁印花税），自营模式为0
  isNegativeFundOccupation: boolean // 是否为负资金占用（收款 > 付款）
  fundOccupationStatus: 'normal' | 'minimal' | 'negative' // 资金占用状态
}

/**
 * 计算利润数据
 *
 * @param form - 表单数据
 * @param basicData - 基础数据
 * @param purchaseData - 采购数据
 * @param taxData - 税费数据
 * @param warehouseData - 仓储数据
 * @param fundData - 资金数据
 * @returns 利润数据计算结果
 */
export function calculateProfitData(
  form: ProfitFormData,
  basicData: BasicDataResult,
  purchaseData: PurchaseDataResult,
  taxData: TaxDataResult,
  warehouseData: WarehouseDataResult,
  fundData: FundDataResult
): ProfitDataResult {
  const { weight, today, settlementDate, contractAmountForeign } = basicData
  const { totalPaymentRMB, bankFeesCost, totalExchangeRateBenefit } = purchaseData
  const {
    customsDuty,
    customsFees,
    importVAT,
    otherTaxCost,
    stampTaxCost,
    stampPurchase,
    stampSales,
    salesRevenueExVAT,
    salesVatRate
  } = taxData
  const { warehouseCost } = warehouseData
  const { totalFundCost, holdingPeriodDays, weightedAvgHoldingDays, avgFundOccupation } = fundData

  // 收款信息计算 - 使用共享函数避免重复
  let totalReceiptRevenue = 0
  const receiptsDetails = form.sales.receipts.map((receipt: ReceiptInfo, index: number) => {
    const payment = form.payments[index]

    // 使用默认值或用户输入值
    const depositRatio = receipt.depositRatio !== null ? receipt.depositRatio : payment?.ratio || 0
    const depositExchangeRate =
      receipt.depositExchangeRate !== null
        ? receipt.depositExchangeRate
        : payment?.exchangeRate || 0

    // 使用共享函数计算收款金额
    const depositAmount = calculateReceiptAmount(
      contractAmountForeign,
      depositRatio,
      depositExchangeRate
    )

    // 资金收益计算 - 使用跨年度加权计算
    const receiptDate = receipt.depositDate ? new Date(receipt.depositDate) : today

    // 使用共享函数计算加权天数和资金收益
    const weightedFundDays = calculateReceiptWeightedDays(receiptDate, settlementDate, today)
    const fundRevenue = calculateReceiptFundRevenue(
      depositAmount,
      weightedFundDays,
      form.settlement.fundAssessmentRate || 0,
      receiptDate.getFullYear() // 传入收款年份，正确处理闰年
    )
    totalReceiptRevenue += fundRevenue

    return {
      index,
      depositRatio,
      depositExchangeRate,
      depositAmount,
      fundRevenue
    }
  })

  // 成本汇总
  // 采购成本只包括付款金额 + 关税，不包括清关费用
  const purchaseCost = totalPaymentRMB + customsDuty
  // 其他税费成本包括城建税 + 清关费用（清关费 + 滞纳金）
  const adjustedOtherTaxCost = otherTaxCost + customsFees
  // 自营和代理业务的总成本都包含全额印花税
  const totalCost =
    purchaseCost +
    adjustedOtherTaxCost +
    stampTaxCost +
    warehouseCost +
    totalFundCost +
    bankFeesCost

  // 使用策略模式计算利润
  const businessMode = form.sales.businessMode || 'self'
  const strategy = ProfitStrategyFactory.create(businessMode)

  const context: ProfitCalculationContext = {
    form,
    basicData,
    purchaseData,
    taxData,
    warehouseData,
    fundData
  }

  const strategyResult = strategy.calculate(context)

  const { netProfit, profitRate, additionalRevenues } = strategyResult

  const { clientServiceFeeRevenue, exchangeRateBenefit, otherFeesRevenue, warehouseFeesRevenue } =
    additionalRevenues

  // 使用数学公式法计算真正的最低销售单价（考虑城建税循环依赖）
  // 印花税不征增值税，单独传入，在公式中直接加到含税价外
  // 自营和代理业务保本价都包含全额印花税
  const fixedCostExStamp = purchaseCost + customsFees + warehouseCost + totalFundCost + bankFeesCost
  const minSalesPrice = calculateTrueMinSalesPrice(
    fixedCostExStamp,
    stampTaxCost,
    importVAT,
    salesVatRate,
    weight
  )

  // 资金利润率计算
  // 使用加权平均占用天数进行年化，更准确地反映资金的实际占用情况
  // 短周期（< 30天）使用简单年化，长周期使用复利年化
  const calculationYear = today.getFullYear()
  const daysInCalculationYear = getDaysInYear(calculationYear)
  let fundProfitRate = 0
  let fundOccupationStatus: 'normal' | 'minimal' | 'negative' = 'normal'
  let isNegativeFundOccupation = false

  if (weightedAvgHoldingDays > 0) {
    // 检查资金占用状态
    if (avgFundOccupation <= MIN_FUND_OCCUPATION) {
      // 极小资金占用（接近0或为负）
      fundOccupationStatus = avgFundOccupation < 0 ? 'negative' : 'minimal'
      isNegativeFundOccupation = avgFundOccupation < 0

      if (netProfit > 0) {
        fundProfitRate = MAX_PROFIT_RATE
      } else if (netProfit < 0) {
        fundProfitRate = MIN_PROFIT_RATE
      } else {
        fundProfitRate = 0
      }
    } else {
      // 正常资金占用
      fundOccupationStatus = 'normal'
      const holdingReturn = netProfit / avgFundOccupation
      const annualizationFactor = daysInCalculationYear / weightedAvgHoldingDays

      if (annualizationFactor > MAX_ANNUALIZATION_FACTOR) {
        fundProfitRate = 0
      } else if (weightedAvgHoldingDays < SHORT_PERIOD_THRESHOLD) {
        // 短周期使用简单年化：年化收益率 = 持有期收益率 × 年化因子
        const calculatedRate = holdingReturn * annualizationFactor * FULL_PERCENTAGE

        if (
          isFinite(calculatedRate) &&
          calculatedRate >= MIN_PROFIT_RATE &&
          calculatedRate <= MAX_PROFIT_RATE_LIMIT
        ) {
          fundProfitRate = calculatedRate
        } else if (calculatedRate > MAX_PROFIT_RATE_LIMIT) {
          fundProfitRate = MAX_PROFIT_RATE
        } else if (calculatedRate < MIN_PROFIT_RATE) {
          fundProfitRate = MIN_PROFIT_RATE
        } else {
          fundProfitRate = 0
        }
      } else {
        // 长周期使用复利年化：年化收益率 = (1 + 持有期收益率)^年化因子 - 1
        const holdingReturnWithPrincipal = 1 + holdingReturn

        if (holdingReturnWithPrincipal <= 0) {
          fundProfitRate = MIN_PROFIT_RATE
        } else {
          const calculatedRate =
            (Math.pow(holdingReturnWithPrincipal, annualizationFactor) - 1) * FULL_PERCENTAGE

          if (
            isFinite(calculatedRate) &&
            calculatedRate >= MIN_PROFIT_RATE &&
            calculatedRate <= MAX_PROFIT_RATE_LIMIT
          ) {
            fundProfitRate = calculatedRate
          } else if (calculatedRate > MAX_PROFIT_RATE_LIMIT) {
            fundProfitRate = MAX_PROFIT_RATE
          } else if (calculatedRate < MIN_PROFIT_RATE) {
            fundProfitRate = MIN_PROFIT_RATE
          } else {
            fundProfitRate = 0
          }
        }
      }
    }
  }

  // 代理模式营业收入基数 = 客户实际付出的全额费用（不含税）
  // 与 agentStrategy.ts 中的 getAgentIncome() 逻辑保持一致：
  // = totalCost - 资金成本                    // 代垫成本（客户还款部分，不含资金成本）
  // + clientServiceFeeRevenue               // 服务费（全额，含资金占用计息）
  // + exchangeRateBenefit                   // 汇率优惠（差额归我司）
  // + clientOtherFees                       // 客户其他费用全额（非净收益）
  // + clientWarehouseFeesTotal              // 客户仓储费全额（非净收益）
  // - stampPassThrough                      // 转嫁给客户的印花税（totalCost 已含完整印花税，不承担时扣除）
  // 注意：此处与 assembleResult.ts 中的 agentIncome 保持同源，供 profitModel.ts 反算使用
  // 自营模式为 0（使用 salesRevenueExVAT）
  const isAgentMode = form.sales.businessMode === 'agent'
  const stampPurchasePassThrough = isAgentMode && !form.tax?.stampPurchasePaid ? stampPurchase : 0
  const stampSalesPassThrough = isAgentMode && !form.tax?.stampSalesPaid ? stampSales : 0

  // 客户其他费用全额
  const clientOtherFees = isAgentMode ? form.sales.clientOtherFees || 0 : 0

  // 客户仓储费全额
  const clientWarehouseUnitPrice = isAgentMode
    ? (form.sales.clientWarehouseUnitPrice ?? form.warehouse?.unitPrice ?? 0)
    : 0
  const clientInOutFee = isAgentMode
    ? (form.sales.clientInOutFee ?? form.warehouse?.inOutFee ?? 0)
    : 0
  const warehouseDateForIncome = form.goods.warehouseDate
    ? new Date(form.goods.warehouseDate)
    : today
  const maxStorageDateForIncome = getMinDate(settlementDate, today)
  const storageDaysForIncome = isAgentMode
    ? getDaysBetweenInclusive(warehouseDateForIncome, maxStorageDateForIncome)
    : 0
  const clientWarehouseFeesTotal =
    clientWarehouseUnitPrice * weight * storageDaysForIncome + clientInOutFee * weight

  const agentIncome = isAgentMode
    ? totalCost -
      totalFundCost +
      clientServiceFeeRevenue +
      exchangeRateBenefit +
      clientOtherFees +
      clientWarehouseFeesTotal -
      stampPurchasePassThrough -
      stampSalesPassThrough
    : 0

  return {
    receiptsDetails,
    totalReceiptRevenue,
    purchaseCost,
    totalCost,
    minSalesPrice,
    netProfit,
    profitRate,
    fundProfitRate,
    clientServiceFeeRevenue,
    exchangeRateBenefit,
    otherFeesRevenue,
    warehouseFeesRevenue,
    otherTaxCost: adjustedOtherTaxCost,
    agentIncome,
    isNegativeFundOccupation,
    fundOccupationStatus
  }
}
