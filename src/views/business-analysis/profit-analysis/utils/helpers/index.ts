/**
 * 利润分析模块工具函数统一导出
 *
 * @module helpers
 */

// 导出比例计算相关函数
export { calculateRemainingRatio, calculateDefaultRatio } from './ratioHelpers'

// 导出日期处理相关函数
export {
  calculateDefaultPaymentDate,
  formatDate,
  isLeapYear,
  getDaysInYear,
  getMinDate,
  getMaxDate,
  getDaysBetween,
  getDaysBetweenInclusive,
  calculateOccupancyDays,
  calculateCrossYearOccupancyDays,
  validateDateNotAfterSettlement,
  daysBetween,
  normalizeDate
} from './dateHelpers'

export type { DateInput, DateCalculationOptions } from './dateHelpers'

// 导出金额计算相关函数
export {
  calculateContractAmount,
  calculateActualExchangeRate,
  calculatePaymentAmount,
  calculateBankFee,
  calculateReceiptAmount,
  calculateReceiptWeightedDays,
  calculateReceiptFundRevenue,
  calculateReceiptFundOccupation
} from './amountHelpers'

// 导出格式化相关函数
export { formatAmount, formatExchangeRate, formatPercentage } from './formatHelpers'

// 导出资金成本计算器
export {
  calculateFundCostItem,
  calculateFundCostBatch,
  createFundCostItem,
  calculateFundRevenue,
  calculateFundOccupation
} from './fundCostCalculator'

export type { FundCostItem, FundCostResult } from './fundCostCalculator'

// 导出精确计算器
export { PreciseCalculator, AmountCalculator, Precise, Amount } from './preciseCalculator'

export type { NumberInput } from './preciseCalculator'
