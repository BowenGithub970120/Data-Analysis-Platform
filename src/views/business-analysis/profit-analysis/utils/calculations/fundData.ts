/**
 * 利润计算模块 - 资金成本计算
 *
 * 提供资金成本、资金占用额的计算功能
 *
 * @module calculations/fundData
 */

import {
  calculateCrossYearOccupancyDays,
  getMinDate,
  getDaysBetweenInclusive,
  getDaysInYear,
  calculateReceiptAmount,
  calculateReceiptWeightedDays,
  calculateReceiptFundOccupation,
  createFundCostItem,
  calculateFundCostBatch,
  calculateFundRevenue
} from '../helpers'
import type { FundCostItem } from '../helpers'
import { FULL_PERCENTAGE } from '../constants'
import type { BasicDataResult } from './basicData'
import type { PurchaseDataResult, PaymentDetail } from './purchaseData'
import type { TaxDataResult } from './taxData'
import type { WarehouseDataResult } from './warehouseData'
import type { ProfitFormData, ReceiptInfo, PaymentInfo } from '../types'

/**
 * 资金占用明细
 */
export interface FundOccupationDetail {
  purchase: number
  customsDuty: number
  importVAT: number
  customsFees: number
  constructionTax: number
  stampTax: number
  warehouse: number
  bankFees: number
}

/**
 * 资金数据计算结果
 */
export interface FundDataResult {
  totalFundCost: number
  bankFeesFundCost: number
  totalFundOccupation: number
  holdingPeriodDays: number // 简单日历天数（从最早付款日到计算日）
  weightedAvgHoldingDays: number // 加权平均占用天数（考虑每笔金额权重）
  avgFundOccupation: number
  // 新增：详细的资金占用数据
  occupationDetails: FundOccupationDetail
  // 新增：客户服务费收益（代理模式）
  clientServiceFeeRevenue: number
}

/**
 * 计算资金成本数据
 *
 * @param form - 表单数据
 * @param basicData - 基础数据
 * @param purchaseData - 采购数据
 * @param taxData - 税费数据
 * @param warehouseData - 仓储数据
 * @returns 资金数据计算结果
 */
export function calculateFundData(
  form: ProfitFormData,
  basicData: BasicDataResult,
  purchaseData: PurchaseDataResult,
  taxData: TaxDataResult,
  warehouseData: WarehouseDataResult
): FundDataResult {
  const { today, settlementDate, warehouseDate } = basicData
  const { paymentsDetails } = purchaseData
  const {
    customsDutyFundCost,
    importVATFundCost,
    customsFeesFundCost,
    constructionTaxFundCost,
    stampTaxFundCost,
    customsDuty,
    importVAT,
    customsFees,
    constructionTax,
    stampTaxCost
  } = taxData
  const { warehouseCost, warehouseFundCost } = warehouseData

  // 付款资金成本
  const paymentFundCost = paymentsDetails.reduce(
    (sum: number, p: PaymentDetail) => sum + p.fundCost,
    0
  )

  // 银行费用资金成本（按每次付款时间计息）
  const fundAssessmentRatePercent = form.settlement.fundAssessmentRate || 0
  const bankFeesCostItems: FundCostItem[] = paymentsDetails.map((p: PaymentDetail) => {
    const paymentDate = form.payments[p.index].time ? new Date(form.payments[p.index].time!) : today
    return createFundCostItem(
      `银行费用-付款${p.index + 1}`,
      p.feesTotal,
      paymentDate,
      settlementDate,
      today,
      fundAssessmentRatePercent
    )
  })
  const bankFeesFundCost = calculateFundCostBatch(bankFeesCostItems).cost

  // 资金成本汇总
  const totalFundCost =
    customsDutyFundCost +
    importVATFundCost +
    customsFeesFundCost +
    constructionTaxFundCost +
    stampTaxFundCost +
    paymentFundCost +
    warehouseFundCost +
    bankFeesFundCost

  // 计算资金占用额（使用统一的计算器）
  const purchaseFundOccupationItems: FundCostItem[] = paymentsDetails.map((p: PaymentDetail) => {
    const paymentDate = form.payments[p.index].time ? new Date(form.payments[p.index].time!) : today
    return createFundCostItem(
      `采购付款-${p.index + 1}`,
      p.amountRMB,
      paymentDate,
      settlementDate,
      today,
      0 // 只计算占用额，不计算成本
    )
  })
  const purchaseFundOccupation = calculateFundCostBatch(purchaseFundOccupationItems).occupation

  const taxPaymentDate = form.tax.paymentDate ? new Date(form.tax.paymentDate) : today
  const taxOccupancyDays = calculateCrossYearOccupancyDays(
    taxPaymentDate,
    getMinDate(settlementDate, today)
  )

  const customsDutyFundOccupation = customsDuty * taxOccupancyDays
  const importVATFundOccupation = importVAT * taxOccupancyDays
  const customsFeesFundOccupation = customsFees * taxOccupancyDays

  // 城建税资金占用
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
      .filter((d: Date | null): d is Date => d !== null)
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
  const constructionTaxFundOccupation = constructionTax * constructionTaxOccupancyDays

  let stampTaxFundOccupation = 0
  if (form.payments && form.payments.length > 0) {
    const firstPaymentDate = form.payments[0].time ? new Date(form.payments[0].time) : today
    const firstPaymentMaxDate = getMinDate(settlementDate, today)
    const stampTaxOccupancyDays = calculateCrossYearOccupancyDays(
      firstPaymentDate,
      firstPaymentMaxDate
    )
    stampTaxFundOccupation = stampTaxCost * stampTaxOccupancyDays
  }

  // 仓储资金占用应该使用总成本 × 占用天数
  // 与 warehouseData.ts 中的资金成本计算逻辑保持一致
  // warehouseCost 是总仓储成本（仓储费 + 出入库费）
  const warehousePaymentDate = form.warehouse.paymentDate
    ? new Date(form.warehouse.paymentDate)
    : warehouseDate
  const warehouseMaxDate = getMinDate(settlementDate, today)
  const warehouseOccupancyDays = calculateCrossYearOccupancyDays(
    warehousePaymentDate,
    warehouseMaxDate
  )
  // 直接使用 warehouseData 中计算好的总成本
  const warehouseFundOccupation = warehouseCost * warehouseOccupancyDays

  const bankFeesFundOccupation = calculateFundCostBatch(bankFeesCostItems).occupation

  // 资金占用额（单位：元·天）
  // 不扣除收款资金占用，因为：
  // 1. 资金占用表示"公司投入的资金"
  // 2. 如果收款 > 付款，不会出现负值，会产生利润收益
  // 3. 资金利润率分母使用不扣除收款的值
  const totalFundOccupation =
    purchaseFundOccupation +
    customsDutyFundOccupation +
    importVATFundOccupation +
    customsFeesFundOccupation +
    constructionTaxFundOccupation +
    stampTaxFundOccupation +
    warehouseFundOccupation +
    bankFeesFundOccupation

  // 计算总投入金额（用于加权平均天数计算）
  const totalPaymentAmount = paymentsDetails.reduce(
    (sum: number, p: PaymentDetail) => sum + p.amountRMB,
    0
  )
  const totalInvestment =
    totalPaymentAmount +
    customsDuty +
    importVAT +
    customsFees +
    constructionTax +
    stampTaxCost +
    warehouseCost +
    paymentsDetails.reduce((sum: number, p: PaymentDetail) => sum + p.feesTotal, 0)

  // 净投入金额 = 总投入金额（不减去收款）
  const netInvestment = totalInvestment

  // 计算持有期实际天数（简单日历天数）
  const earliestPaymentDate =
    form.payments
      .map((p: PaymentInfo) => (p.time ? new Date(p.time) : null))
      .filter((d: Date | null): d is Date => d !== null)
      .sort((a: Date, b: Date) => a.getTime() - b.getTime())[0] || today

  const holdingPeriodDays = Math.max(1, getDaysBetweenInclusive(earliestPaymentDate, today))

  // 计算加权平均占用天数（精确计算，考虑每笔金额的权重）
  // 公式：加权平均天数 = Σ(金额 × 天数) / Σ(金额) = 总资金占用额 / 净投入金额
  const weightedAvgHoldingDays =
    netInvestment > 0 ? totalFundOccupation / netInvestment : holdingPeriodDays

  // 平均资金占用(元) = 总资金占用额(元·天) / 加权平均占用天数(天)
  // 使用 weightedAvgHoldingDays 而非 holdingPeriodDays，确保与 totalFundOccupation 的截止点一致
  // 当已过结算日时，fundOccupation 按结算日截止，而 holdingPeriodDays 按今天计算，会产生逻辑矛盾
  const avgFundOccupation =
    weightedAvgHoldingDays > 0 ? totalFundOccupation / weightedAvgHoldingDays : 0

  // 计算客户服务费收益（代理模式）
  // 使用统一的资金成本计算器，避免代码重复
  let clientServiceFeeRevenue = 0
  if (form.sales.businessMode === 'agent') {
    const clientServiceFeeRatePercent = form.sales.clientServiceFeeRate ?? 0

    // 构建服务费成本项列表
    const serviceFeeItems: FundCostItem[] = []

    // 1. 货款服务费（必选）
    paymentsDetails.forEach((p: PaymentDetail) => {
      const paymentDate = form.payments[p.index].time
        ? new Date(form.payments[p.index].time!)
        : today
      serviceFeeItems.push(
        createFundCostItem(
          `货款服务费-付款${p.index + 1}`,
          p.amountRMB,
          paymentDate,
          settlementDate,
          today,
          clientServiceFeeRatePercent
        )
      )
    })

    // 2. 关税服务费（必选）
    serviceFeeItems.push(
      createFundCostItem(
        '关税服务费',
        customsDuty,
        taxPaymentDate,
        settlementDate,
        today,
        clientServiceFeeRatePercent
      )
    )

    // 3. 进口增值税服务费（必选）
    serviceFeeItems.push(
      createFundCostItem(
        '进口增值税服务费',
        importVAT,
        taxPaymentDate,
        settlementDate,
        today,
        clientServiceFeeRatePercent
      )
    )

    // 获取服务费计算配置（默认全选）
    const serviceFeeIncludes = form.sales?.serviceFeeIncludes || [
      'customsFees',
      'constructionTax',
      'warehouse',
      'bankFees',
      'stampTax'
    ]

    // 4. 海关费用服务费（可选）
    if (serviceFeeIncludes.includes('customsFees')) {
      serviceFeeItems.push(
        createFundCostItem(
          '海关费用服务费',
          customsFees,
          taxPaymentDate,
          settlementDate,
          today,
          clientServiceFeeRatePercent
        )
      )
    }

    // 5. 城建税服务费（可选）
    if (serviceFeeIncludes.includes('constructionTax')) {
      serviceFeeItems.push(
        createFundCostItem(
          '城建税服务费',
          constructionTax,
          constructionTaxPaymentDate,
          settlementDate,
          today,
          clientServiceFeeRatePercent
        )
      )
    }

    // 6. 印花税服务费（可选）
    if (serviceFeeIncludes.includes('stampTax') && form.payments && form.payments.length > 0) {
      const firstPaymentDate = form.payments[0].time ? new Date(form.payments[0].time) : today
      serviceFeeItems.push(
        createFundCostItem(
          '印花税服务费',
          stampTaxCost,
          firstPaymentDate,
          settlementDate,
          today,
          clientServiceFeeRatePercent
        )
      )
    }

    // 7. 仓储费用服务费（可选）
    if (serviceFeeIncludes.includes('warehouse')) {
      const warehousePaymentDate = form.warehouse.paymentDate
        ? new Date(form.warehouse.paymentDate)
        : warehouseDate
      serviceFeeItems.push(
        createFundCostItem(
          '仓储费用服务费',
          warehouseCost,
          warehousePaymentDate,
          settlementDate,
          today,
          clientServiceFeeRatePercent
        )
      )
    }

    // 8. 银行费用服务费（可选）
    if (serviceFeeIncludes.includes('bankFees')) {
      paymentsDetails.forEach((p: PaymentDetail) => {
        const paymentDate = form.payments[p.index].time
          ? new Date(form.payments[p.index].time!)
          : today
        serviceFeeItems.push(
          createFundCostItem(
            `银行费用服务费-付款${p.index + 1}`,
            p.feesTotal,
            paymentDate,
            settlementDate,
            today,
            clientServiceFeeRatePercent
          )
        )
      })
    }

    // 汇总服务费收益
    clientServiceFeeRevenue = calculateFundCostBatch(serviceFeeItems).cost
  }

  return {
    totalFundCost,
    bankFeesFundCost,
    totalFundOccupation,
    holdingPeriodDays,
    weightedAvgHoldingDays,
    avgFundOccupation,
    // 返回详细的资金占用数据，供 assembleResult 使用
    occupationDetails: {
      purchase: purchaseFundOccupation,
      customsDuty: customsDutyFundOccupation,
      importVAT: importVATFundOccupation,
      customsFees: customsFeesFundOccupation,
      constructionTax: constructionTaxFundOccupation,
      stampTax: stampTaxFundOccupation,
      warehouse: warehouseFundOccupation,
      bankFees: bankFeesFundOccupation
    },
    clientServiceFeeRevenue
  }
}
