/**
 * 比例计算相关工具函数
 *
 * 用于处理付款比例、收款比例等百分比计算
 *
 * @module ratioHelpers
 */

import { FULL_PERCENTAGE } from '../constants'

/**
 * 通用项目类型（包含比例字段）
 */
interface ItemWithRatio {
  [key: string]: unknown
  ratio?: number | null
}

/**
 * 计算剩余比例
 *
 * 用于计算付款或收款比例的剩余部分，确保总和不超过100%
 *
 * @param items - 包含比例字段的项目数组
 * @param ratioKey - 比例字段的键名，默认为 'ratio'
 * @returns 剩余比例（0-100），如果已超过100%则返回0
 *
 * @example
 * ```typescript
 * const payments = [{ ratio: 30 }, { ratio: 40 }]
 * const remaining = calculateRemainingRatio(payments, 'ratio')
 * console.log(remaining) // 输出: 30
 * ```
 *
 * @example
 * ```typescript
 * // 比例超过100%的情况
 * const payments = [{ ratio: 60 }, { ratio: 50 }]
 * const remaining = calculateRemainingRatio(payments, 'ratio')
 * console.log(remaining) // 输出: 0
 * ```
 */
export function calculateRemainingRatio(
  items: ItemWithRatio[],
  ratioKey: string = 'ratio'
): number {
  const totalRatio = items.reduce((sum, item) => {
    const ratioValue = item[ratioKey]
    return sum + (typeof ratioValue === 'number' ? ratioValue : 0)
  }, 0)
  const remaining = FULL_PERCENTAGE - totalRatio
  return remaining > 0 ? remaining : 0
}

/**
 * 计算默认比例（用于新增项）
 *
 * 当添加新的付款或收款项时，自动计算应该填入的默认比例
 * 如果剩余比例为0或负数，则返回null表示无法自动填充
 *
 * @param items - 现有项目数组
 * @param ratioKey - 比例字段的键名，默认为 'ratio'
 * @returns 默认比例（0-100）或null（如果没有剩余比例）
 *
 * @example
 * ```typescript
 * const payments = [{ ratio: 30 }, { ratio: 40 }]
 * const defaultRatio = calculateDefaultRatio(payments, 'ratio')
 * console.log(defaultRatio) // 输出: 30
 * ```
 *
 * @example
 * ```typescript
 * // 没有剩余比例的情况
 * const payments = [{ ratio: 60 }, { ratio: 40 }]
 * const defaultRatio = calculateDefaultRatio(payments, 'ratio')
 * console.log(defaultRatio) // 输出: null
 * ```
 */
export function calculateDefaultRatio(
  items: ItemWithRatio[],
  ratioKey: string = 'ratio'
): number | null {
  const remaining = calculateRemainingRatio(items, ratioKey)
  return remaining > 0 ? remaining : null
}
