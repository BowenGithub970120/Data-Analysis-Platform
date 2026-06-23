/**
 * 利润计算模块 - 仓储成本计算
 *
 * 提供仓储费、出入库费、仓储资金成本的计算功能
 *
 * @module calculations/warehouseData
 */

import {
  getMinDate,
  calculateCrossYearOccupancyDays,
  getDaysBetweenInclusive,
  getDaysInYear
} from '../helpers'
import { FULL_PERCENTAGE } from '../constants'
import type { BasicDataResult } from './basicData'
import type { ProfitFormData } from '../types'

/**
 * 仓储数据计算结果
 */
export interface WarehouseDataResult {
  storageDays: number
  storageFee: number
  inOutFee: number
  warehouseCost: number
  warehouseFundCost: number
}

/**
 * 计算仓储成本数据
 *
 * @param form - 表单数据
 * @param basicData - 基础数据
 * @returns 仓储数据计算结果
 */
export function calculateWarehouseData(
  form: ProfitFormData,
  basicData: BasicDataResult
): WarehouseDataResult {
  const { weight, today, warehouseDate, settlementDate } = basicData

  // 统一使用 dateHelpers 中的函数，避免重复实现
  // 计算实际仓储天数（用于仓储费计算，按实际天数收费）
  const maxStorageDate = getMinDate(settlementDate, today)
  const actualStorageDays = getDaysBetweenInclusive(warehouseDate, maxStorageDate)

  // 仓储费 = 实际天数 × 仓储单价 × 合同重量
  const storageFee = actualStorageDays * (form.warehouse.unitPrice || 0) * weight

  // 出入库费 = 出入库费单价 × 合同重量
  const inOutFee = (form.warehouse.inOutFee || 0) * weight

  // 仓储费资金成本 = (仓储费 + 出入库费) × (占用天数 / 365) × 资金考核费率
  // 注意：资金成本使用跨年度占用天数，考虑闰年差异
  const warehousePaymentDate = form.warehouse.paymentDate
    ? new Date(form.warehouse.paymentDate)
    : warehouseDate
  const warehouseMaxDate = getMinDate(settlementDate, today)
  const warehouseOccupancyDays = calculateCrossYearOccupancyDays(
    warehousePaymentDate,
    warehouseMaxDate
  )
  const fundAssessmentRate = (form.settlement.fundAssessmentRate || 0) / FULL_PERCENTAGE
  const daysInWarehouseYear = getDaysInYear(warehousePaymentDate.getFullYear())
  // 资金成本 = 金额 × (天数 / 当年天数) × 费率
  const warehouseFundCost =
    ((storageFee + inOutFee) * warehouseOccupancyDays * fundAssessmentRate) / daysInWarehouseYear

  // 仓储成本 = 仓储费 + 出入库费
  const warehouseCost = storageFee + inOutFee

  return {
    storageDays: actualStorageDays,
    storageFee,
    inOutFee,
    warehouseCost,
    warehouseFundCost
  }
}
