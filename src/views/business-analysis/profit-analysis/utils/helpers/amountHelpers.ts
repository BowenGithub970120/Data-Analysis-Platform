/**
 * 金额计算相关工具函数
 *
 * 提供合同金额、付款金额、银行费用、资金成本、收款计算等功能
 *
 * 使用 decimal.js 进行精确计算，避免浮点数误差
 *
 * @module amountHelpers
 */

import { calculateCrossYearOccupancyDays, getMinDate, getDaysInYear } from './dateHelpers'
import { FULL_PERCENTAGE } from '../constants'
import { AmountCalculator, PreciseCalculator } from './preciseCalculator'

/**
 * 计算合同金额（外币）
 *
 * 基础计算公式：合同金额 = 单价 × 重量
 *
 * 使用 decimal.js 进行精确计算
 *
 * @param unitPrice - 采购单价（外币/吨）
 * @param weight - 合同重量（吨）
 * @returns 合同金额（外币）
 *
 * @example
 * ```typescript
 * // 单价5000美元/吨，重量100吨
 * calculateContractAmount(5000, 100) // 500000美元（精确）
 * ```
 */
export function calculateContractAmount(unitPrice: number, weight: number): number {
  return AmountCalculator.calculateContractAmount(unitPrice, weight)
}

/**
 * 计算实际汇率（考虑优惠点差）
 *
 * 银行可能提供优惠汇率，实际汇率 = 基础汇率 - 优惠点差
 * 只有在勾选"使用优惠汇率"时才减去优惠点差
 *
 * 注意：如果汇率为空、0或null，默认为1（表示不涉及货币换算）
 *
 * @param baseRate - 基础汇率（如 7.2000）
 * @param discountSpread - 优惠点差（如 0.0050）
 * @param useDiscount - 是否使用优惠汇率
 * @returns 实际汇率
 *
 * @example
 * ```typescript
 * // 不使用优惠汇率
 * calculateActualExchangeRate(7.2, 0.005, false) // 7.2
 *
 * // 使用优惠汇率
 * calculateActualExchangeRate(7.2, 0.005, true) // 7.195
 *
 * // 汇率为空时默认为1
 * calculateActualExchangeRate(0, 0.005, false) // 1
 * calculateActualExchangeRate(null, 0.005, false) // 1
 * ```
 */
export function calculateActualExchangeRate(
  baseRate: number,
  discountSpread: number,
  useDiscount: boolean
): number {
  // 如果汇率为空、0或null，默认为1（表示不涉及货币换算）
  const effectiveRate = baseRate || 1

  if (useDiscount) {
    return effectiveRate - discountSpread
  }
  return effectiveRate
}

/**
 * 计算付款金额（RMB）
 *
 * 计算公式：
 * 1. 外币金额 = 合同金额 × 付款比例
 * 2. 人民币金额 = 外币金额 × 实际汇率
 *
 * 使用 decimal.js 进行精确计算
 *
 * @param contractAmount - 合同金额（外币）
 * @param ratio - 付款比例（百分比，如 30 表示 30%）
 * @param exchangeRate - 实际汇率
 * @returns 付款金额（RMB）
 *
 * @example
 * ```typescript
 * // 合同金额500000美元，付款30%，汇率7.2
 * calculatePaymentAmount(500000, 30, 7.2)
 * // = 500000 × 30% × 7.2 = 1,080,000元（精确）
 * ```
 */
export function calculatePaymentAmount(
  contractAmount: number,
  ratio: number,
  exchangeRate: number
): number {
  return AmountCalculator.calculatePaymentAmount(contractAmount, ratio, exchangeRate)
}

/**
 * 计算银行手续费（带最低和最高限制）
 *
 * 计算规则：
 * 1. 基础手续费 = 付款金额 × 手续费率
 * 2. 如果设置了最低/最高限制，应用限制：
 *    - 手续费 = max(最低费用, min(基础手续费, 最高费用))
 * 3. 如果没有设置限制（最低=0且最高=0），直接返回基础手续费
 *
 * 使用 decimal.js 进行精确计算
 *
 * @param amount - 付款金额（RMB）
 * @param rate - 手续费率（小数形式，如 0.001 表示 0.1%）
 * @param minFee - 最低费用（元），默认为0表示无限制
 * @param maxFee - 最高费用（元），默认为0表示无限制
 * @returns 手续费（元）
 *
 * @example
 * ```typescript
 * // 无限制的情况
 * calculateBankFee(100000, 0.001, 0, 0) // 100元（精确）
 *
 * // 应用最低限制
 * calculateBankFee(10000, 0.001, 50, 0)
 * // 基础手续费 = 10元，但最低50元，返回50元
 *
 * // 应用最高限制
 * calculateBankFee(1000000, 0.001, 0, 200)
 * // 基础手续费 = 1000元，但最高200元，返回200元
 * ```
 */
export function calculateBankFee(
  amount: number,
  rate: number,
  minFee: number = 0,
  maxFee: number = 0
): number {
  const feeByRate = PreciseCalculator.multiply(amount, rate)

  // 如果没有设置最低和最高限制，直接返回按费率计算的值
  if (minFee === 0 && maxFee === 0) {
    return PreciseCalculator.toNumber(feeByRate, 2)
  }

  // 应用最低和最高限制
  let finalFee = feeByRate
  if (minFee > 0) {
    finalFee = PreciseCalculator.max(finalFee, minFee)
  }
  if (maxFee > 0) {
    finalFee = PreciseCalculator.min(finalFee, maxFee)
  }

  return PreciseCalculator.toNumber(finalFee, 2)
}

/**
 * 计算收款金额（RMB）
 *
 * 计算公式：
 * 1. 外币金额 = 合同金额 × 收款比例
 * 2. 人民币金额 = 外币金额 × 收款汇率
 *
 * 使用 decimal.js 进行精确计算
 *
 * @param contractAmountForeign - 合同外币金额
 * @param depositRatio - 收款比例（百分比，如 30 表示 30%）
 * @param depositExchangeRate - 收款汇率
 * @returns 收款金额（人民币）
 *
 * @example
 * ```typescript
 * // 合同金额500000美元，收款30%，汇率7.2
 * calculateReceiptAmount(500000, 30, 7.2)
 * // = 500000 × 30% × 7.2 = 1,080,000元（精确）
 * ```
 */
export function calculateReceiptAmount(
  contractAmountForeign: number,
  depositRatio: number,
  depositExchangeRate: number
): number {
  const ratioDecimal = PreciseCalculator.divide(depositRatio, FULL_PERCENTAGE)
  const temp = PreciseCalculator.multiply(ratioDecimal, depositExchangeRate)
  const result = PreciseCalculator.multiply(temp, contractAmountForeign)
  return PreciseCalculator.toNumber(result, 2)
}

/**
 * 计算收款加权天数（跨年度加权）
 *
 * 使用跨年度加权计算，考虑闰年因素
 *
 * @param receiptDate - 收款日期
 * @param settlementDate - 结算日期
 * @param today - 计算日期（默认今天）
 * @returns 加权天数（跨年度加权）
 *
 * @example
 * ```typescript
 * const receiptDate = new Date('2024-01-15')
 * const settlementDate = new Date('2024-12-31')
 * const today = new Date('2024-03-07')
 * calculateReceiptWeightedDays(receiptDate, settlementDate, today)
 * // 返回从收款日期到今天的跨年度加权天数
 * ```
 */
export function calculateReceiptWeightedDays(
  receiptDate: Date,
  settlementDate: Date,
  today: Date
): number {
  const receiptMaxDate = getMinDate(settlementDate, today)
  if (receiptDate > receiptMaxDate) return 0
  return calculateCrossYearOccupancyDays(receiptDate, receiptMaxDate)
}

/**
 * 计算收款资金收益
 *
 * 资金收益 = 收款金额 × (加权天数 / 365) × 资金考核费率
 *
 * 使用 decimal.js 进行精确计算
 *
 * @param depositAmount - 收款金额
 * @param weightedDays - 加权天数
 * @param fundAssessmentRatePercent - 资金考核费率（百分比形式，如 5 表示 5%）
 * @returns 资金收益
 *
 * @example
 * ```typescript
 * // 收款100万，占用30天，费率5%
 * calculateReceiptFundRevenue(1000000, 30, 5)
 * // = 1000000 × (30 / 365) × 0.05 = 4,109.59元（精确，平年）
 * ```
 */
export function calculateReceiptFundRevenue(
  depositAmount: number,
  weightedDays: number,
  fundAssessmentRatePercent: number,
  startYear?: number
): number {
  // 统一费率处理：先转换为小数形式
  const fundAssessmentRate = PreciseCalculator.divide(fundAssessmentRatePercent, FULL_PERCENTAGE)
  // 资金收益 = 金额 × (天数 / 当年天数) × 费率（考虑闰年）
  const daysInYear = startYear ? getDaysInYear(startYear) : 365
  const daysRatio = PreciseCalculator.divide(weightedDays, daysInYear)
  const temp = PreciseCalculator.multiply(depositAmount, daysRatio)
  const result = PreciseCalculator.multiply(temp, fundAssessmentRate)
  return PreciseCalculator.toNumber(result, 2)
}

/**
 * 计算收款资金占用
 *
 * 资金占用 = 收款金额 × 加权天数
 *
 * @param depositAmount - 收款金额
 * @param weightedDays - 加权天数
 * @returns 资金占用额
 *
 * @example
 * ```typescript
 * // 收款100万，占用30天
 * calculateReceiptFundOccupation(1000000, 30)
 * // = 1000000 × 30 = 30,000,000
 * ```
 */
export function calculateReceiptFundOccupation(
  depositAmount: number,
  weightedDays: number
): number {
  return depositAmount * weightedDays
}
