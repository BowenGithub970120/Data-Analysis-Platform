/**
 * 利润计算模块 - 采购成本计算
 *
 * 提供付款信息、银行费用、付款资金成本的计算功能
 *
 * @module calculations/purchaseData
 */

import {
  calculateActualExchangeRate,
  calculateBankFee,
  calculateCrossYearOccupancyDays,
  formatAmount,
  getMinDate,
  validateDateNotAfterSettlement,
  getDaysInYear
} from '../helpers'
import { FULL_PERCENTAGE } from '../constants'
import { getBankFeeInfoBatch } from '../matchingData'
import type { BasicDataResult } from './basicData'
import type { ProfitFormData, PaymentInfo } from '../types'

/**
 * 付款明细（内部计算使用数字类型）
 */
export interface PaymentDetail {
  index: number
  amountForeign: number
  amountRMB: number
  fundCost: number
  handlingFee: number
  telegraphFee: number
  feesTotal: number
  exchangeRateBenefit: number
}

/**
 * 采购数据计算结果
 */
export interface PurchaseDataResult {
  totalPaymentRMB: number
  paymentsDetails: PaymentDetail[]
  bankFeesCost: number
  totalExchangeRateBenefit: number // 新增：总汇率优惠收益
}

/**
 * 计算采购成本数据
 *
 * @param form - 表单数据
 * @param basicData - 基础数据
 * @returns 采购数据计算结果
 */
export async function calculatePurchaseData(
  form: ProfitFormData,
  basicData: BasicDataResult
): Promise<PurchaseDataResult> {
  const { contractAmountForeign, today, settlementDate } = basicData

  let totalPaymentRMB = 0
  let totalExchangeRateBenefit = 0 // 新增：汇率优惠收益总额

  // ✅ 优化：批量查询银行费率，避免重复查询
  const banks = [
    ...new Set(
      form.payments
        .map((p: PaymentInfo) => p.bank)
        .filter((b): b is string => typeof b === 'string' && b.length > 0)
    )
  ]
  const bankInfoMap = await getBankFeeInfoBatch(banks)

  const paymentsDetails = form.payments.map((payment: PaymentInfo, index: number) => {
    const paymentDate = payment.time ? new Date(payment.time) : today

    // 校验付款日期不能晚于结算日期
    validateDateNotAfterSettlement(paymentDate, settlementDate, `第${index + 1}次付款日期`)

    // 计算资金成本时，使用 min(结算日期, 计算日期) 作为截止日期
    const paymentMaxDate = getMinDate(settlementDate, today)

    // 付款金额（外币）
    const amountForeign = (contractAmountForeign * (payment.ratio || 0)) / FULL_PERCENTAGE

    // ✅ 优化：从批量查询结果中获取银行信息
    const bankInfo = bankInfoMap[payment.bank ?? ''] || {
      费率: 0,
      最低: 0,
      最高: 0,
      电报费: 0,
      优惠点差: 0
    }

    // ✅ 强制校验：银行费率必须匹配成功
    if (!bankInfo || bankInfo.费率 === undefined) {
      throw new Error(`无法获取【${payment.bank}】的银行费率信息，请联系管理员维护基础数据`)
    }

    // 基础汇率（用户输入的汇率）
    const baseRate = payment.exchangeRate || 0
    const discountSpread = bankInfo.优惠点差 || 0

    // 使用的汇率（根据是否使用优惠汇率）
    const exchangeRate = calculateActualExchangeRate(
      baseRate,
      discountSpread,
      payment.useDiscountSpread || false
    )

    // 付款金额（RMB）
    const amountRMB = amountForeign * exchangeRate
    totalPaymentRMB += amountRMB

    // 计算汇率优惠收益
    // 如果不勾选"使用优惠汇率"，但银行实际给了优惠，差额就是公司的收益
    let exchangeRateBenefit = 0
    if (!payment.useDiscountSpread && discountSpread > 0) {
      // 汇率优惠收益 = 外币金额 × 优惠点差
      exchangeRateBenefit = amountForeign * discountSpread
      totalExchangeRateBenefit += exchangeRateBenefit
    }

    // 付款资金成本（跨年度计算，考虑闰年）
    const occupancyDays = calculateCrossYearOccupancyDays(paymentDate, paymentMaxDate)
    const fundAssessmentRate = (form.settlement.fundAssessmentRate || 0) / FULL_PERCENTAGE
    const daysInPaymentYear = getDaysInYear(paymentDate.getFullYear())
    // 资金成本 = 金额 × (天数 / 当年天数) × 费率
    const fundCost = (amountRMB * occupancyDays * fundAssessmentRate) / daysInPaymentYear

    // 手续费、电报费（从API获取）
    const rawHandlingFee = calculateBankFee(
      amountRMB,
      bankInfo.费率 || 0,
      bankInfo.最低 || 0,
      bankInfo.最高 || 0
    )
    const rawTelegraphFee = bankInfo.电报费 || 0

    const handlingFee = payment.handlingFeePaid === false ? 0 : rawHandlingFee
    const telegraphFee = payment.telegramFeePaid === false ? 0 : rawTelegraphFee

    // 费用合计
    const feesTotal = handlingFee + telegraphFee + (payment.otherFees || 0)

    return {
      index,
      amountForeign,
      amountRMB,
      fundCost,
      handlingFee,
      telegraphFee,
      feesTotal,
      exchangeRateBenefit
    }
  })

  // 银行费用成本
  const bankFeesCost = paymentsDetails.reduce(
    (sum: number, p: PaymentDetail) => sum + p.feesTotal,
    0
  )

  return {
    totalPaymentRMB,
    paymentsDetails,
    bankFeesCost,
    totalExchangeRateBenefit // 新增：总汇率优惠收益
  }
}
