/**
 * 数值格式化相关工具函数
 *
 * 提供金额、汇率、百分比等数值的格式化功能
 *
 * @module formatHelpers
 */

import { AMOUNT_PRECISION, EXCHANGE_RATE_PRECISION, PERCENTAGE_PRECISION } from '../constants'

/**
 * 格式化金额（保留2位小数，带千位分隔符）
 *
 * 将数字金额格式化为标准的金额字符串，统一保留2位小数，并添加千位分隔符
 * 用于显示所有金额相关的数据
 *
 * @param amount - 金额数字
 * @returns 格式化后的金额字符串（保留2位小数，带千位分隔符）
 *
 * @example
 * ```typescript
 * formatAmount(1234567.89)  // '1,234,567.89'
 * formatAmount(1234.5)      // '1,234.50'
 * formatAmount(1234)        // '1,234.00'
 * formatAmount(-1234567.89) // '-1,234,567.89'
 * ```
 */
export function formatAmount(amount: number): string {
  // 先保留2位小数
  const fixed = amount.toFixed(AMOUNT_PRECISION)

  // 分离整数和小数部分
  const parts = fixed.split('.')
  const integerPart = parts[0]
  const decimalPart = parts[1]

  // 处理负号
  const isNegative = integerPart.startsWith('-')
  const absoluteInteger = isNegative ? integerPart.slice(1) : integerPart

  // 添加千位分隔符
  const formattedInteger = absoluteInteger.replace(/\B(?=(\d{3})+(?!\d))/g, ',')

  // 组合结果
  return (isNegative ? '-' : '') + formattedInteger + '.' + decimalPart
}

/**
 * 格式化汇率（保留4位小数）
 *
 * 将数字汇率格式化为标准的汇率字符串，统一保留4位小数
 * 汇率需要更高精度，因为小数点后的微小差异会影响大额交易
 *
 * @param rate - 汇率数字
 * @returns 格式化后的汇率字符串（保留4位小数）
 *
 * @example
 * ```typescript
 * formatExchangeRate(7.2345)  // '7.2345'
 * formatExchangeRate(7.2)     // '7.2000'
 * formatExchangeRate(7)       // '7.0000'
 * ```
 */
export function formatExchangeRate(rate: number): string {
  return rate.toFixed(EXCHANGE_RATE_PRECISION)
}

/**
 * 格式化百分比（保留2位小数）
 *
 * 将数字百分比格式化为标准的百分比字符串，统一保留2位小数
 * 注意：输入应为百分比数值（如 12.34 表示 12.34%），而非小数形式
 *
 * @param percentage - 百分比数字（如 12.34 表示 12.34%）
 * @returns 格式化后的百分比字符串（保留2位小数）
 *
 * @example
 * ```typescript
 * formatPercentage(12.345)  // '12.35'
 * formatPercentage(12.3)    // '12.30'
 * formatPercentage(12)      // '12.00'
 * ```
 */
export function formatPercentage(percentage: number): string {
  return percentage.toFixed(PERCENTAGE_PRECISION)
}
