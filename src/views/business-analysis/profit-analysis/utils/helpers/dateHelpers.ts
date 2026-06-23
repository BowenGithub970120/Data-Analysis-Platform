/**
 * 日期处理相关工具函数
 *
 * 提供日期计算、格式化、天数计算等功能
 *
 * @module dateHelpers
 */

import { DAYS_IN_LEAP_YEAR, DAYS_IN_COMMON_YEAR } from '../constants'
import type { DateValue } from '../types'

/**
 * 计算默认支付日期
 *
 * 返回今天和结算日期中较早的日期，用于自动填充支付日期字段
 * 这样可以确保支付日期不会晚于结算日期
 *
 * @param settlementDate - 结算日期，可以为null
 * @returns 默认支付日期（今天或结算日期中较早的）
 *
 * @example
 * ```typescript
 * const settlement = new Date('2026-12-31')
 * const defaultDate = calculateDefaultPaymentDate(settlement)
 * // 如果今天是2026-03-07，返回2026-03-07
 * // 如果今天是2027-01-01，返回2026-12-31
 * ```
 */
export function calculateDefaultPaymentDate(settlementDate: Date | null): Date {
  const today = new Date()

  if (!settlementDate) {
    return today
  }

  return today < settlementDate ? today : settlementDate
}

/**
 * 格式化日期为 YYYY/MM/DD 格式
 *
 * 将各种格式的日期统一转换为 YYYY/MM/DD 字符串格式
 * 支持 Date 对象、日期字符串、null 和 undefined
 *
 * @param date - 日期值（Date对象、字符串、null或undefined）
 * @returns 格式化后的日期字符串，无效值返回 '-'
 *
 * @example
 * ```typescript
 * formatDate(new Date('2026-03-07')) // '2026/03/07'
 * formatDate('2026-03-07')           // '2026/03/07'
 * formatDate(null)                   // '-'
 * formatDate(undefined)              // '-'
 * ```
 */
export function formatDate(date: DateValue): string {
  if (!date) return '-'

  let dateObj: Date
  if (typeof date === 'string') {
    dateObj = new Date(date)
  } else if (date instanceof Date) {
    dateObj = date
  } else {
    return '-'
  }

  const year = dateObj.getFullYear()
  const month = String(dateObj.getMonth() + 1).padStart(2, '0')
  const day = String(dateObj.getDate()).padStart(2, '0')
  return `${year}/${month}/${day}`
}

/**
 * 判断是否为闰年
 *
 * 闰年规则：
 * 1. 能被4整除但不能被100整除的年份是闰年
 * 2. 能被400整除的年份是闰年
 *
 * @param year - 年份（如 2024）
 * @returns true表示闰年，false表示平年
 *
 * @example
 * ```typescript
 * isLeapYear(2024) // true  (能被4整除但不能被100整除)
 * isLeapYear(2000) // true  (能被400整除)
 * isLeapYear(1900) // false (能被100整除但不能被400整除)
 * isLeapYear(2023) // false (不能被4整除)
 * ```
 */
export function isLeapYear(year: number): boolean {
  return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0
}

/**
 * 获取指定年份的日历天数
 *
 * 根据是否为闰年返回365天或366天
 * 用于资金成本计算中的年化处理
 *
 * @param year - 年份（如 2024）
 * @returns 365（平年）或 366（闰年）
 *
 * @example
 * ```typescript
 * getDaysInYear(2024) // 366 (闰年)
 * getDaysInYear(2023) // 365 (平年)
 * ```
 */
export function getDaysInYear(year: number): number {
  return isLeapYear(year) ? DAYS_IN_LEAP_YEAR : DAYS_IN_COMMON_YEAR
}

/**
 * 获取两个日期中较小的日期
 *
 * 用于确定资金占用的结束日期（取今天和结算日期中较早的）
 *
 * @param date1 - 第一个日期
 * @param date2 - 第二个日期
 * @returns 较小的日期
 *
 * @example
 * ```typescript
 * const date1 = new Date('2026-03-01')
 * const date2 = new Date('2026-03-07')
 * getMinDate(date1, date2) // 返回 2026-03-01
 * ```
 */
export function getMinDate(date1: Date, date2: Date): Date {
  return date1 < date2 ? date1 : date2
}

/**
 * 获取两个日期中较大的日期
 *
 * @param date1 - 第一个日期
 * @param date2 - 第二个日期
 * @returns 较大的日期
 *
 * @example
 * ```typescript
 * const date1 = new Date('2026-03-01')
 * const date2 = new Date('2026-03-07')
 * getMaxDate(date1, date2) // 返回 2026-03-07
 * ```
 */
export function getMaxDate(date1: Date, date2: Date): Date {
  return date1 > date2 ? date1 : date2
}

/**
 * 日期输入类型（支持多种格式）
 */
export type DateInput = Date | string | number | null | undefined

/**
 * 日期计算选项
 */
export interface DateCalculationOptions {
  /** 是否包含结束日期（默认 true） */
  inclusive?: boolean
  /** 是否限制到今天（如果结束日期晚于今天，使用今天）*/
  clampToToday?: boolean
  /** 如果日期无效或开始日期晚于结束日期，返回的默认值（默认 0）*/
  defaultValue?: number
}

/**
 * 标准化日期输入
 *
 * 将各种格式的日期输入转换为 Date 对象
 *
 * @param date - 日期输入（Date、字符串、时间戳、null、undefined）
 * @returns Date 对象，如果输入无效返回 null
 */
export function normalizeDate(date: DateInput): Date | null {
  if (!date) return null

  if (date instanceof Date) {
    return isNaN(date.getTime()) ? null : date
  }

  if (typeof date === 'string' || typeof date === 'number') {
    const parsed = new Date(date)
    return isNaN(parsed.getTime()) ? null : parsed
  }

  return null
}

/**
 * 计算两个日期之间的天数（统一接口）
 *
 * 这是整个系统中计算日期差的标准函数，统一处理：
 * - 多种日期输入格式（Date、字符串、时间戳）
 * - 含头含尾选项（inclusive）
 * - 限制到今天选项（clampToToday）
 * - 无效输入的默认值
 *
 * @param start - 起始日期
 * @param end - 结束日期
 * @param options - 计算选项
 * @returns 天数
 *
 * @example
 * ```typescript
 * // 基本用法（含结束日期）
 * daysBetween('2026-03-01', '2026-03-07') // 7
 *
 * // 不含结束日期
 * daysBetween('2026-03-01', '2026-03-07', { inclusive: false }) // 6
 *
 * // 限制到今天
 * daysBetween('2026-03-01', '2027-01-01', { clampToToday: true })
 * // 如果今天是 2026-03-07，返回 7
 *
 * // 无效输入返回默认值
 * daysBetween(null, '2026-03-07', { defaultValue: 0 }) // 0
 * ```
 */
export function daysBetween(
  start: DateInput,
  end: DateInput,
  options: DateCalculationOptions = {}
): number {
  const { inclusive = true, clampToToday = false, defaultValue = 0 } = options

  const startDate = normalizeDate(start)
  let endDate = normalizeDate(end)

  if (!startDate || !endDate) {
    return defaultValue
  }

  // 如果需要限制到今天
  if (clampToToday) {
    const today = new Date()
    if (endDate > today) {
      endDate = today
    }
  }

  // 如果开始日期晚于结束日期
  if (startDate >= endDate) {
    return defaultValue
  }

  // 计算天数差
  const msPerDay = 1000 * 60 * 60 * 24
  const diffMs = endDate.getTime() - startDate.getTime()
  const days = Math.floor(diffMs / msPerDay)

  // 是否包含结束日期
  return inclusive ? days + 1 : days
}

/**
 * 计算两个日期之间的天数（不含结束日期）
 *
 * 兼容旧代码的函数，内部调用 daysBetween
 *
 * @param startDate - 起始日期
 * @param endDate - 结束日期
 * @returns 天数（不含结束日期）
 *
 * @example
 * ```typescript
 * const start = new Date('2026-03-01')
 * const end = new Date('2026-03-07')
 * getDaysBetween(start, end) // 6 (不含3月7日)
 * ```
 */
export function getDaysBetween(startDate: Date, endDate: Date): number {
  return daysBetween(startDate, endDate, { inclusive: false })
}

/**
 * 计算两个日期之间的天数（含结束日期）
 *
 * 兼容旧代码的函数，内部调用 daysBetween
 *
 * @param startDate - 起始日期
 * @param endDate - 结束日期
 * @returns 天数（含结束日期）
 *
 * @example
 * ```typescript
 * const start = new Date('2026-03-01')
 * const end = new Date('2026-03-07')
 * getDaysBetweenInclusive(start, end) // 7 (含3月7日)
 * ```
 */
export function getDaysBetweenInclusive(startDate: Date, endDate: Date): number {
  return daysBetween(startDate, endDate, { inclusive: true })
}

/**
 * 计算资金占用天数（跨年度加权）
 *
 * 标准计算公式：使用跨年度加权计算，考虑闰年差异
 *
 * 这个函数用于计算资金成本时的占用天数：
 * - 如果结算日期还未到，使用计算日期（通常是今天）
 * - 如果结算日期已过，使用结算日期
 * - 使用跨年度加权计算，精确考虑闰年/平年差异
 *
 * @param startDate - 开始日期（如付款日期、税款支付日期）
 * @param settlementDate - 结算日期
 * @param calculationDate - 计算日期（默认为今天）
 * @returns 加权占用天数，如果参数无效返回0
 *
 * @example
 * ```typescript
 * const start = new Date('2026-03-01')
 * const settlement = new Date('2026-12-31')
 * const today = new Date('2026-03-07')
 *
 * // 使用跨年度加权计算
 * calculateOccupancyDays(start, settlement, today) // 返回加权天数
 * ```
 *
 * @example
 * ```typescript
 * // 结算日期早于计算日期的情况
 * const start = new Date('2026-03-01')
 * const settlement = new Date('2026-03-05')
 * const today = new Date('2026-03-07')
 *
 * // 使用跨年度加权计算
 * calculateOccupancyDays(start, settlement, today) // 返回加权天数
 * ```
 */
export function calculateOccupancyDays(
  startDate: Date | null,
  settlementDate: Date | null,
  calculationDate: Date = new Date()
): number {
  if (!startDate || !settlementDate) return 0

  const start = new Date(startDate)
  const settlement = new Date(settlementDate)
  const today = new Date(calculationDate)

  // 取今天和结算日期中较早的那个
  const endDate = today < settlement ? today : settlement

  // 使用跨年度加权计算
  return calculateCrossYearOccupancyDays(start, endDate)
}

/**
 * 计算跨年度资金占用（处理闰年/平年）
 *
 * 返回实际天数（含结束日期），用于计算资金占用额和资金成本
 *
 * 用于计算：
 * - 资金占用额 = 金额 × 实际天数
 * - 资金成本 = 金额 × (实际天数 / 365) × 费率
 *
 * @param startDate - 起始日期
 * @param endDate - 结束日期
 * @returns 实际天数（含结束日期）
 *
 * @example
 * ```typescript
 * // 同一年内的占用
 * const start = new Date('2023-03-01')
 * const end = new Date('2023-03-31')
 * calculateCrossYearOccupancyDays(start, end) // 31天
 * ```
 *
 * @example
 * ```typescript
 * // 跨年度占用
 * const start = new Date('2023-12-01')
 * const end = new Date('2024-01-31')
 * calculateCrossYearOccupancyDays(start, end) // 62天
 * ```
 */
export function calculateCrossYearOccupancyDays(startDate: Date, endDate: Date): number {
  if (startDate >= endDate) return 0

  // 直接返回实际天数（含结束日期）
  return getDaysBetweenInclusive(startDate, endDate)
}

/**
 * 校验日期不能晚于结算日期
 *
 * @param date - 要校验的日期
 * @param settlementDate - 结算日期
 * @param fieldName - 字段名称（用于错误提示）
 * @throws 如果日期晚于结算日期，抛出错误
 *
 * @example
 * ```typescript
 * validateDateNotAfterSettlement(paymentDate, settlementDate, '付款日期')
 * // 如果 paymentDate > settlementDate，抛出错误："付款日期不能晚于结算日期"
 * ```
 */
export function validateDateNotAfterSettlement(
  date: Date,
  settlementDate: Date,
  fieldName: string
): void {
  if (date > settlementDate) {
    throw new Error(`${fieldName}不能晚于结算日期`)
  }
}
