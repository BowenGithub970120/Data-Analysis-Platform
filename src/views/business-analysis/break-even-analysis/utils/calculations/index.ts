/**
 * break-even-analysis 计算工具函数
 */

import type { BreakEvenFormData, CalculationResults } from './types'

export function performCalculations(formData: BreakEvenFormData): CalculationResults {
  const { goodsInfo, baseParams, costParams } = formData
  const totalValue = goodsInfo.unitPrice * goodsInfo.quantity
  const supplierAdvance = totalValue * baseParams.supplierAdvanceRatio
  const finalPayment = totalValue - supplierAdvance
  const taxAmount = totalValue * baseParams.taxRate
  const storageCost = costParams.storageUnitCost * goodsInfo.quantity * baseParams.storageDays
  const dailyRate = costParams.dailyInterestRate / 100
  const advanceFundCost = supplierAdvance * dailyRate * baseParams.advancePaymentDays
  const finalFundCost = finalPayment * dailyRate * baseParams.finalPaymentDays
  const taxFundCost = taxAmount * dailyRate * baseParams.taxDays
  const totalFundCost = advanceFundCost + finalFundCost + taxFundCost
  const jointMargin = totalValue * baseParams.jointMarginRatio
  const marginIncome = jointMargin * baseParams.jointVentureRate
  const totalCost = storageCost + totalFundCost + costParams.customsFee + costParams.otherFees
  const operatingIncome = marginIncome - totalCost
  const companyProfit = operatingIncome * baseParams.dividendRatio
  const partnerProfit = operatingIncome * (1 - baseParams.dividendRatio)
  const netProfit = companyProfit + partnerProfit
  const breakEvenRate = totalValue > 0 ? totalCost / totalValue : 0
  const entrustedIncome = totalValue * baseParams.entrustedRate
  const entrustedMargin = entrustedIncome * baseParams.entrustedMarginRatio
  const entrustedMarginIncome = entrustedIncome - entrustedMargin

  return {
    intermediate: { totalValue, supplierAdvance, finalPayment, taxAmount, storageCost },
    fundCost: { advanceFundCost, finalFundCost, taxFundCost, totalFundCost },
    margin: { jointMargin, marginIncome },
    totalCost,
    profitAnalysis: { breakEvenRate, operatingIncome, companyProfit, partnerProfit, netProfit },
    entrusted: { entrustedIncome, entrustedMargin, entrustedMarginIncome }
  }
}

export function formatMoney(value: number): string {
  return value.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

export function formatPercent(value: number): string {
  return `${(value * 100).toFixed(2)}%`
}
