/**
 * 利润计算模块 - 基础数据计算
 *
 * 提供基础数据的计算功能，如合同金额、货龄、日期等
 *
 * @module calculations/basicData
 */

import { calculateContractAmount, getMinDate, getDaysBetweenInclusive } from '../helpers'
import type { ProfitFormData } from '../types'

/**
 * 基础数据计算结果
 */
export interface BasicDataResult {
  weight: number
  today: Date
  warehouseDate: Date
  settlementDate: Date
  contractAmountForeign: number
  ageDays: number
}

/**
 * 计算基础数据
 *
 * @param form - 表单数据
 * @param calculationDate - 计算日期（默认为今天）
 * @returns 基础数据计算结果
 */
export function calculateBasicData(form: ProfitFormData, calculationDate?: Date): BasicDataResult {
  const weight = form.purchase.contractWeight || 0
  const today = calculationDate || new Date()
  const warehouseDate = form.goods.warehouseDate ? new Date(form.goods.warehouseDate) : today
  const settlementDate = form.settlement.date ? new Date(form.settlement.date) : today

  // 日期逻辑校验：防止负占用天数
  if (settlementDate < warehouseDate) {
    throw new Error('结算日期不能早于入库日期')
  }

  // 1. 采购-合同金额（外币）
  const contractAmountForeign = calculateContractAmount(form.purchase.unitPrice || 0, weight)

  // 2. 货物-货龄（天）= max(0, min(结算日期, 今天) - 入库日期)
  // ✅ 修复：使用 getDaysBetweenInclusive 函数，含起始和结束日期
  // 例如：1月1日入库，1月2日计算，货龄应该是2天
  const minDate = getMinDate(settlementDate, today)
  const ageDays = getDaysBetweenInclusive(warehouseDate, minDate)

  return {
    weight,
    today,
    warehouseDate,
    settlementDate,
    contractAmountForeign,
    ageDays
  }
}
