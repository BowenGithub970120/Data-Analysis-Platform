/**
 * 利润计算模块 - 税费计算
 *
 * 提供关税、增值税、印花税、城建税等税费的计算功能
 *
 * @module calculations/taxData
 */

import { getCalcDataPort } from './calc-data-port'
import { STAMP_TAX_RATE, CONSTRUCTION_TAX_RATE, FULL_PERCENTAGE } from '../constants'
import {
  calculateCrossYearOccupancyDays,
  getMinDate,
  validateDateNotAfterSettlement,
  getDaysInYear
} from '../helpers'
import type { BasicDataResult } from './basicData'
import type { ProfitFormData, ReceiptInfo } from '../types'
import type { PurchaseDataResult } from './purchaseData'

/**
 * 税费数据计算结果
 */
export interface TaxDataResult {
  tariffRate: number
  vatRate: number
  salesVatRate: number // 销售税率
  customsDuty: number
  importVAT: number
  stampPurchase: number
  stampSales: number
  salesRevenueExVAT: number
  salesVAT: number
  payableVAT: number
  constructionTax: number
  clearanceFee: number
  lateFee: number
  customsFees: number
  otherTaxCost: number
  stampTaxCost: number
  // 税费资金成本
  customsDutyFundCost: number
  importVATFundCost: number
  customsFeesFundCost: number
  constructionTaxFundCost: number
  stampTaxFundCost: number
}

/**
 * 计算税费数据
 *
 * @param form - 表单数据
 * @param basicData - 基础数据
 * @param purchaseData - 采购数据
 * @returns 税费数据计算结果
 */
export async function calculateTaxData(
  form: ProfitFormData,
  basicData: BasicDataResult,
  purchaseData: PurchaseDataResult
): Promise<TaxDataResult> {
  const { weight, today, settlementDate } = basicData
  const { totalPaymentRMB } = purchaseData

  // 获取税率（从API）- 先校验再解构
  const taxInfo = await getCalcDataPort().getTaxRates(
    form.supplier.country ?? '',
    form.goods.category ?? ''
  )

  // 强制校验：关键税率必须匹配成功（必须在解构之前进行）
  if (!taxInfo || taxInfo.tariff_rate === undefined || taxInfo.vat_rate === undefined) {
    throw new Error(
      `无法获取【${form.supplier.country} + ${form.goods.category}】的税率信息，请联系管理员维护基础数据`
    )
  }

  const tariffRate = taxInfo.tariff_rate
  const vatRate = taxInfo.vat_rate

  // 关税金额 = 采购成本 × 关税率
  const customsDuty = totalPaymentRMB * tariffRate

  // 进口增值税金额 = (采购成本 + 关税) × 增值税率
  const importVAT = (totalPaymentRMB + customsDuty) * vatRate

  // 印花税（采购）- 不管是否由我司承担，始终计入成本
  const stampPurchase = totalPaymentRMB * STAMP_TAX_RATE

  // 获取销售税率
  const salesCategory = form.sales.category ?? form.goods.category ?? ''
  const salesVatRate = await getCalcDataPort().getVatRateByCategory(salesCategory)

  // 强制校验：销售税率必须匹配成功
  if (salesVatRate === undefined) {
    throw new Error(`无法获取【${salesCategory}】的销售税率，请联系管理员维护基础数据`)
  }

  // 印花税（销售）- 不管是否由我司承担，始终计入成本
  const stampSales = ((form.sales.unitPrice || 0) / (1 + salesVatRate)) * weight * STAMP_TAX_RATE

  // 代理模式：印花税不由我司承担时，加到不含税销售收入中（仅用于展示，代理净利润不依赖此值）
  // 自营模式：始终由我司承担，salesRevenueExVAT 不加印花税
  const isAgentMode = form.sales.businessMode === 'agent'
  const stampPurchasePassThrough = isAgentMode && !form.tax.stampPurchasePaid ? stampPurchase : 0
  const stampSalesPassThrough = isAgentMode && !form.tax.stampSalesPaid ? stampSales : 0

  // 销售收入（不含税）
  // 自营：净利润 = salesRevenueExVAT - totalCost（印花税含在 totalCost 中）
  // 代理：净利润不依赖此值，由服务费收益驱动
  const salesRevenueExVAT =
    ((form.sales.unitPrice || 0) / (1 + salesVatRate)) * weight +
    stampPurchasePassThrough +
    stampSalesPassThrough

  // 销项增值税
  const salesVAT = salesRevenueExVAT * salesVatRate

  // 应缴增值税
  const payableVAT = salesVAT - importVAT

  // 城建税及附加（只有在应缴增值税>0时才计算）
  const constructionTax = payableVAT > 0 ? payableVAT * CONSTRUCTION_TAX_RATE : 0

  // 清关费和滞纳金
  const clearanceFee = form.customs?.clearanceFee || 0
  const lateFee = form.customs?.lateFee || 0
  const customsFees = clearanceFee + lateFee

  // 税款支付日期（用于所有税费的资金成本计算）
  const taxPaymentDate = form.tax.paymentDate ? new Date(form.tax.paymentDate) : today

  // 校验税款支付日期不能晚于结算日期
  validateDateNotAfterSettlement(taxPaymentDate, settlementDate, '税款支付日期')

  // 计算资金成本时，使用 min(结算日期, 计算日期) 作为截止日期
  const taxMaxDate = getMinDate(settlementDate, today)

  const taxOccupancyDays = calculateCrossYearOccupancyDays(taxPaymentDate, taxMaxDate)
  const fundAssessmentRate = (form.settlement.fundAssessmentRate || 0) / FULL_PERCENTAGE

  // 使用付款年份的实际天数（考虑闰年）
  const taxYear = taxPaymentDate.getFullYear()
  const daysInTaxYear = getDaysInYear(taxYear)

  // 资金成本 = 金额 × (天数 / 当年天数) × 费率
  // 1. 关税资金成本
  const customsDutyFundCost = (customsDuty * taxOccupancyDays * fundAssessmentRate) / daysInTaxYear

  // 2. 进口增值税资金成本
  const importVATFundCost = (importVAT * taxOccupancyDays * fundAssessmentRate) / daysInTaxYear

  // 3. 清关费和滞纳金资金成本
  const customsFeesFundCost = (customsFees * taxOccupancyDays * fundAssessmentRate) / daysInTaxYear

  // 4. 城建税资金成本
  // 优先使用用户填写的城建税实际支付日期
  // 如果未填写，则使用最后一笔收款日期（业务逻辑：城建税在收款后产生）
  let constructionTaxPaymentDate = settlementDate

  if (form.tax.constructionTaxPaymentDate) {
    // 用户显式填写了城建税支付日期
    constructionTaxPaymentDate = new Date(form.tax.constructionTaxPaymentDate)
  } else if (form.sales.receipts && form.sales.receipts.length > 0) {
    // 未填写时，使用最后一笔收款日期
    const receiptDates = form.sales.receipts
      .map((r: ReceiptInfo) => (r.depositDate ? new Date(r.depositDate) : null))
      .filter((d: Date | null) => d !== null)
      .sort((a: Date, b: Date) => b.getTime() - a.getTime())

    if (receiptDates.length > 0) {
      constructionTaxPaymentDate = receiptDates[0]
    }
  }

  const constructionTaxMaxDate = getMinDate(settlementDate, today)
  const constructionTaxOccupancyDays = calculateCrossYearOccupancyDays(
    constructionTaxPaymentDate,
    constructionTaxMaxDate
  )
  const constructionTaxYear = constructionTaxPaymentDate.getFullYear()
  const daysInConstructionTaxYear = getDaysInYear(constructionTaxYear)
  const constructionTaxFundCost =
    (constructionTax * constructionTaxOccupancyDays * fundAssessmentRate) /
    daysInConstructionTaxYear

  // 5. 印花税资金成本（按第一次付款时间计息）
  let stampTaxFundCost = 0
  if (form.payments && form.payments.length > 0) {
    const firstPaymentDate = form.payments[0].time ? new Date(form.payments[0].time) : today
    const firstPaymentMaxDate = getMinDate(settlementDate, today)
    const stampTaxOccupancyDays = calculateCrossYearOccupancyDays(
      firstPaymentDate,
      firstPaymentMaxDate
    )
    const daysInStampTaxYear = getDaysInYear(firstPaymentDate.getFullYear())
    stampTaxFundCost =
      ((stampPurchase + stampSales) * stampTaxOccupancyDays * fundAssessmentRate) /
      daysInStampTaxYear
  }

  // 其他税费成本 = 城建税及教育费附加
  const otherTaxCost = constructionTax

  // 印花税成本
  const stampTaxCost = stampPurchase + stampSales

  return {
    tariffRate,
    vatRate,
    salesVatRate, // 销售税率（原 invoiceVatRate）
    customsDuty,
    importVAT,
    stampPurchase,
    stampSales,
    salesRevenueExVAT,
    salesVAT,
    payableVAT,
    constructionTax,
    clearanceFee,
    lateFee,
    customsFees,
    otherTaxCost,
    stampTaxCost,
    customsDutyFundCost,
    importVATFundCost,
    customsFeesFundCost,
    constructionTaxFundCost,
    stampTaxFundCost
  }
}
