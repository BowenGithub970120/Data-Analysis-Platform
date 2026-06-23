/**
 * 预览计算模块 - 用于表单预览阶段的实时计算
 *
 * 使用场景：
 * - ProfitFormDialog.vue 的预览步骤
 * - 实时显示计算结果
 * - 用户输入时的即时反馈
 *
 * @module previewCalculations
 */

import {
  calculateContractAmount,
  calculateActualExchangeRate,
  calculatePaymentAmount,
  calculateBankFee,
  calculateReceiptAmount,
  calculateCrossYearOccupancyDays,
  getMinDate,
  getDaysBetweenInclusive,
  formatAmount,
  formatExchangeRate
} from './helpers'
import { FULL_PERCENTAGE } from './constants'
import { getBankFeeInfo } from './matchingData'
import type { BankFeeInfo, ProfitFormData, PaymentInfo, ReceiptInfo } from './types'

/**
 * 预览：计算合同金额（外币）
 */
export function previewContractAmount(form: Partial<ProfitFormData>): string {
  const unitPrice = form.purchase?.unitPrice || 0
  const weight = form.purchase?.contractWeight || 0
  return formatAmount(calculateContractAmount(unitPrice, weight))
}

/**
 * 预览：计算实际汇率
 */
export function previewActualExchangeRate(
  payment: Partial<PaymentInfo>,
  bankFeeInfo?: BankFeeInfo
): string {
  const baseRate = payment.exchangeRate || 0
  const discountSpread = bankFeeInfo?.优惠点差 || 0
  const useDiscount = payment.useDiscountSpread || false

  const actualRate = calculateActualExchangeRate(baseRate, discountSpread, useDiscount)
  return formatExchangeRate(actualRate)
}

/**
 * 预览：计算付款金额（RMB）
 */
export function previewPaymentAmount(
  form: Partial<ProfitFormData>,
  payment: Partial<PaymentInfo>,
  bankFeeInfo?: BankFeeInfo
): string {
  // 直接用精确合同金额，避免 formatAmount 格式化截断精度
  const unitPrice = form.purchase?.unitPrice || 0
  const weight = form.purchase?.contractWeight || 0
  const contractAmount = calculateContractAmount(unitPrice, weight)
  const ratio = payment.ratio || 0
  const baseRate = payment.exchangeRate || 0
  const discountSpread = bankFeeInfo?.优惠点差 || 0
  const useDiscount = payment.useDiscountSpread || false

  const actualRate = calculateActualExchangeRate(baseRate, discountSpread, useDiscount)
  const amountForeign = (contractAmount * ratio) / FULL_PERCENTAGE
  const amount = amountForeign * actualRate

  return formatAmount(amount)
}

/**
 * 预览：计算付款资金成本
 */
export function previewPaymentFundCost(
  form: Partial<ProfitFormData>,
  payment: Partial<PaymentInfo>,
  paymentAmount: number,
  calculationDate: Date = new Date()
): string {
  if (!payment.time || !form.settlement?.date) {
    return '0.00'
  }

  const paymentDate = new Date(payment.time)
  const settlementDate = new Date(form.settlement.date)
  const fundRate = (form.settlement?.fundAssessmentRate || 0) / FULL_PERCENTAGE

  const paymentMaxDate = getMinDate(settlementDate, calculationDate)

  if (paymentDate > paymentMaxDate) {
    return '0.00'
  }

  // 使用跨年度加权计算
  const weightedDays = calculateCrossYearOccupancyDays(paymentDate, paymentMaxDate)

  // 资金成本 = 金额 × 加权天数 × 费率
  const fundCost = paymentAmount * weightedDays * fundRate

  return formatAmount(fundCost)
}

/**
 * 预览：计算银行手续费
 */
export function previewBankHandlingFee(paymentAmount: number, bankFeeInfo?: BankFeeInfo): string {
  const rate = bankFeeInfo?.费率 || 0
  const minFee = bankFeeInfo?.最低 || 0
  const maxFee = bankFeeInfo?.最高 || 0

  const fee = calculateBankFee(paymentAmount, rate, minFee, maxFee)
  return formatAmount(fee)
}

/**
 * 预览：计算总银行费用
 */
export function previewTotalBankFee(
  paymentAmount: number,
  bankFeeInfo?: BankFeeInfo,
  otherFees: number = 0,
  handlingFeeOverride?: number,
  telegramFeeOverride?: number
): string {
  const handlingFee =
    handlingFeeOverride ?? parseFloat(previewBankHandlingFee(paymentAmount, bankFeeInfo))
  const telegramFee = telegramFeeOverride ?? (bankFeeInfo?.电报费 || 0)

  const total = handlingFee + telegramFee + otherFees
  return formatAmount(total)
}

/**
 * 预览：计算收款金额（RMB）
 */
export function previewReceiptAmount(
  form: Partial<ProfitFormData>,
  receipt: Partial<ReceiptInfo>
): string {
  // ✅ 修复：移除千位分隔符后再解析
  const contractAmount = parseFloat(previewContractAmount(form).replace(/,/g, ''))
  const ratio = receipt.depositRatio || 0
  const exchangeRate = receipt.depositExchangeRate || 0

  const amount = calculateReceiptAmount(contractAmount, ratio, exchangeRate)
  return formatAmount(amount)
}

/**
 * 预览：计算收款资金收益
 */
export function previewReceiptFundRevenue(
  form: Partial<ProfitFormData>,
  receipt: Partial<ReceiptInfo>,
  receiptAmount: number,
  calculationDate: Date = new Date()
): string {
  if (!receipt.depositDate || !form.settlement?.date) {
    return '0.00'
  }

  const receiptDate = new Date(receipt.depositDate)
  const settlementDate = new Date(form.settlement.date)
  const serviceRate = (form.settlement?.serviceFeeRate || 0) / FULL_PERCENTAGE

  const receiptMaxDate = getMinDate(settlementDate, calculationDate)

  if (receiptDate > receiptMaxDate) {
    return '0.00'
  }

  // 使用跨年度加权计算
  const weightedDays = calculateCrossYearOccupancyDays(receiptDate, receiptMaxDate)

  // 资金收益 = 金额 × 加权天数 × 费率
  const fundRevenue = receiptAmount * weightedDays * serviceRate

  return formatAmount(fundRevenue)
}

/**
 * 预览：计算仓储天数
 */
export function previewStorageDays(
  form: Partial<ProfitFormData>,
  calculationDate: Date = new Date()
): number {
  if (!form.goods?.warehouseDate || !form.settlement?.date) {
    return 0
  }

  const warehouseDate = new Date(form.goods.warehouseDate)
  const settlementDate = new Date(form.settlement.date)

  const maxStorageDate = getMinDate(settlementDate, calculationDate)

  if (warehouseDate >= maxStorageDate) {
    return 0
  }

  return getDaysBetweenInclusive(warehouseDate, maxStorageDate)
}

/**
 * 预览：计算仓储费
 */
export function previewStorageFee(
  form: Partial<ProfitFormData>,
  calculationDate: Date = new Date()
): string {
  const storageDays = previewStorageDays(form, calculationDate)
  const unitPrice = form.warehouse?.unitPrice || 0
  const weight = form.purchase?.contractWeight || 0

  const fee = storageDays * unitPrice * weight
  return formatAmount(fee)
}

/**
 * 预览：计算出入库费
 */
export function previewInOutFee(form: Partial<ProfitFormData>): string {
  const unitPrice = form.warehouse?.inOutFee || 0
  const weight = form.purchase?.contractWeight || 0

  const fee = unitPrice * weight
  return formatAmount(fee)
}

/**
 * 预览：计算仓储成本合计
 */
export function previewWarehouseCost(
  form: Partial<ProfitFormData>,
  calculationDate: Date = new Date()
): string {
  const storageFee = parseFloat(previewStorageFee(form, calculationDate))
  const inOutFee = parseFloat(previewInOutFee(form))

  return formatAmount(storageFee + inOutFee)
}

/**
 * 预览：计算仓储费资金成本
 */
export function previewWarehouseFundCost(
  form: Partial<ProfitFormData>,
  calculationDate: Date = new Date()
): string {
  if (!form.warehouse?.paymentDate || !form.settlement?.date) {
    return '0.00'
  }

  const warehouseCost = parseFloat(previewWarehouseCost(form, calculationDate))
  const paymentDate = new Date(form.warehouse.paymentDate)
  const settlementDate = new Date(form.settlement.date)
  const fundRate = (form.settlement?.fundAssessmentRate || 0) / FULL_PERCENTAGE

  const paymentMaxDate = getMinDate(settlementDate, calculationDate)

  if (paymentDate > paymentMaxDate) {
    return '0.00'
  }

  // 使用跨年度加权计算
  const weightedDays = calculateCrossYearOccupancyDays(paymentDate, paymentMaxDate)

  // 资金成本 = 金额 × 加权天数 × 费率
  const fundCost = warehouseCost * weightedDays * fundRate

  return formatAmount(fundCost)
}
