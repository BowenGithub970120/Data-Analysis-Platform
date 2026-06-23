/**
 * 资金成本计算器
 *
 * 统一处理资金成本和服务费收益的计算，避免代码重复
 *
 * @module helpers/fundCostCalculator
 */

import { calculateCrossYearOccupancyDays, getMinDate, getDaysInYear } from './dateHelpers'
import { FULL_PERCENTAGE } from '../constants'

/**
 * 资金成本项配置
 */
export interface FundCostItem {
  /** 成本项名称 */
  name: string
  /** 金额（元）*/
  amount: number
  /** 起始日期 */
  startDate: Date
  /** 结束日期（通常是 min(结算日期, 今天)）*/
  endDate: Date
  /** 费率（小数形式，如 0.05 表示 5%）*/
  rate: number
}

/**
 * 资金成本计算结果
 */
export interface FundCostResult {
  /** 资金成本（元）*/
  cost: number
  /** 资金占用额（元·天）*/
  occupation: number
  /** 占用天数 */
  days: number
}

/**
 * 计算单个资金成本项
 *
 * 统一的资金成本计算公式：
 * - 资金成本 = 金额 × (天数 / 当年天数) × 费率（考虑闰年）
 * - 资金占用额 = 金额 × 天数
 *
 * @param item - 资金成本项配置
 * @returns 资金成本计算结果
 *
 * @example
 * ```typescript
 * const item: FundCostItem = {
 *   name: '采购付款',
 *   amount: 1000000,
 *   startDate: new Date('2026-01-01'),
 *   endDate: new Date('2026-03-07'),
 *   rate: 0.05
 * }
 *
 * const result = calculateFundCostItem(item)
 * // result.cost: 资金成本
 * // result.occupation: 资金占用额
 * // result.days: 占用天数
 * ```
 */
export function calculateFundCostItem(item: FundCostItem): FundCostResult {
  // 计算占用天数（跨年度加权）
  const days = calculateCrossYearOccupancyDays(item.startDate, item.endDate)

  // 使用起始年份的实际天数（考虑闰年）
  const daysInYear = getDaysInYear(item.startDate.getFullYear())

  // 资金成本 = 金额 × (天数 / 当年天数) × 费率
  const cost = (item.amount * days * item.rate) / daysInYear

  // 资金占用额 = 金额 × 天数
  const occupation = item.amount * days

  return {
    cost,
    occupation,
    days
  }
}

/**
 * 批量计算资金成本
 *
 * 对多个资金成本项进行批量计算，返回汇总结果
 *
 * @param items - 资金成本项列表
 * @returns 汇总的资金成本计算结果
 *
 * @example
 * ```typescript
 * const items: FundCostItem[] = [
 *   { name: '采购付款', amount: 1000000, startDate: ..., endDate: ..., rate: 0.05 },
 *   { name: '关税', amount: 50000, startDate: ..., endDate: ..., rate: 0.05 },
 *   { name: '增值税', amount: 100000, startDate: ..., endDate: ..., rate: 0.05 }
 * ]
 *
 * const result = calculateFundCostBatch(items)
 * // result.cost: 总资金成本
 * // result.occupation: 总资金占用额
 * ```
 */
export function calculateFundCostBatch(items: FundCostItem[]): FundCostResult {
  let totalCost = 0
  let totalOccupation = 0
  let totalDays = 0

  for (const item of items) {
    const result = calculateFundCostItem(item)
    totalCost += result.cost
    totalOccupation += result.occupation
    totalDays += result.days
  }

  return {
    cost: totalCost,
    occupation: totalOccupation,
    days: totalDays
  }
}

/**
 * 创建资金成本项（简化版）
 *
 * 快速创建资金成本项配置，自动处理日期限制
 *
 * @param name - 成本项名称
 * @param amount - 金额
 * @param startDate - 起始日期
 * @param settlementDate - 结算日期
 * @param today - 今天日期
 * @param ratePercent - 费率（百分比形式，如 5 表示 5%）
 * @returns 资金成本项配置
 *
 * @example
 * ```typescript
 * const item = createFundCostItem(
 *   '采购付款',
 *   1000000,
 *   new Date('2026-01-01'),
 *   new Date('2026-12-31'),
 *   new Date('2026-03-07'),
 *   5
 * )
 * ```
 */
export function createFundCostItem(
  name: string,
  amount: number,
  startDate: Date,
  settlementDate: Date,
  today: Date,
  ratePercent: number
): FundCostItem {
  return {
    name,
    amount,
    startDate,
    endDate: getMinDate(settlementDate, today),
    rate: ratePercent / FULL_PERCENTAGE
  }
}

/**
 * 计算资金收益（与资金成本公式相同，但语义不同）
 *
 * 资金收益 = 金额 × (天数 / 当年天数) × 费率（考虑闰年）
 *
 * @param amount - 金额
 * @param days - 天数
 * @param ratePercent - 费率（百分比形式）
 * @returns 资金收益
 *
 * @example
 * ```typescript
 * // 收款100万，占用30天，费率5%
 * const revenue = calculateFundRevenue(1000000, 30, 5)
 * // = 1000000 × (30 / 365) × 0.05 = 4,109.59元
 * ```
 */
export function calculateFundRevenue(
  amount: number,
  days: number,
  ratePercent: number,
  startYear?: number
): number {
  const rate = ratePercent / FULL_PERCENTAGE
  const daysInYear = getDaysInYear(startYear ?? new Date().getFullYear())
  return (amount * days * rate) / daysInYear
}

/**
 * 计算资金占用额
 *
 * 资金占用额 = 金额 × 天数
 *
 * @param amount - 金额
 * @param days - 天数
 * @returns 资金占用额（元·天）
 *
 * @example
 * ```typescript
 * // 付款100万，占用30天
 * const occupation = calculateFundOccupation(1000000, 30)
 * // = 30,000,000 元·天
 * ```
 */
export function calculateFundOccupation(amount: number, days: number): number {
  return amount * days
}
