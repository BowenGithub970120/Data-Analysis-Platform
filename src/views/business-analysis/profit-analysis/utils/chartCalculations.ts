/**
 * 成本分析图表计算工具
 *
 * @module chartCalculations
 */

import {
  getDaysInYear,
  getDaysBetweenInclusive,
  getDaysBetween,
  getMinDate,
  calculateCrossYearOccupancyDays
} from './helpers'
import { FULL_PERCENTAGE } from './constants'
import type { ProfitFormData } from './types'

interface CostResultBusinessData {
  purchaseCost?: string | number
  otherTaxCost?: string | number
  stampTaxCost?: string | number
  bankFeesCost?: string | number
  _details?: {
    payments?: Array<{
      amountRMB?: string | number
      handlingFee?: string | number
      telegraphFee?: string | number
      feesTotal?: string | number
    }>
  }
}

/**
 * 日期范围信息
 */
interface DateRangeInfo {
  startDate: Date
  endDate: Date
  totalDays: number
  todayIndex: number
}

/**
 * 成本系列数据
 */
interface CostSeries {
  name: string
  data: number[]
  dataPerTon: number[]
  percentages: number[]
  color: string
}

/**
 * 每日成本计算结果
 */
interface DailyCostsResult {
  dates: string[]
  todayIndex: number
  series: CostSeries[]
  totalCosts: number[]
}

/**
 * 固定成本数据
 */
interface FixedCosts {
  purchase: number
  otherTax: number
  stampTax: number
  bankFees: number
  paymentBankFees: Array<{
    amountRMB: number
    handlingFee: number
    telegraphFee: number
    feesTotal: number
  }>
}

/**
 * 仓储参数
 */
interface WarehouseParams {
  warehouseDate: Date | null
  unitPrice: number
  inOutFee: number
  contractWeight: number
  paymentDate: Date | null
}

/**
 * 资金成本参数
 */
interface FundCostParams {
  fundAssessmentRate: number
  settlementDate: Date
}

/**
 * 收集所有相关日期
 *
 * @param formData - 表单数据
 * @returns 日期数组
 */
export function collectAllDates(formData: Partial<ProfitFormData>): Date[] {
  const dates: Date[] = []

  // 采购付款日期
  if (formData.payments) {
    formData.payments.forEach((p) => {
      if (p.time) dates.push(new Date(p.time))
    })
  }

  // 税款支付日期
  if (formData.tax?.paymentDate) {
    dates.push(new Date(formData.tax.paymentDate))
  }

  // 仓储费支付日期
  if (formData.warehouse?.paymentDate) {
    dates.push(new Date(formData.warehouse.paymentDate))
  }

  // 入库日期
  if (formData.goods?.warehouseDate) {
    dates.push(new Date(formData.goods.warehouseDate))
  }

  // 到港日期
  if (formData.goods?.arrivalDate) {
    dates.push(new Date(formData.goods.arrivalDate))
  }

  return dates
}

/**
 * 计算开始日期（最早的日期）
 *
 * @param formData - 表单数据
 * @returns 开始日期，如果没有日期则返回null
 */
export function calculateStartDate(formData: Partial<ProfitFormData>): Date | null {
  const dates = collectAllDates(formData)
  if (dates.length === 0) return null

  return new Date(Math.min(...dates.map((d) => d.getTime())))
}

/**
 * 计算结束日期（结算日期）
 *
 * @param formData - 表单数据
 * @returns 结束日期
 */
export function calculateEndDate(formData: Partial<ProfitFormData>): Date {
  let settlementDate: Date
  if (formData.settlement?.date) {
    settlementDate = new Date(formData.settlement.date)
  } else {
    settlementDate = new Date()
  }

  return settlementDate
}

/**
 * 计算日期范围信息
 *
 * @param formData - 表单数据
 * @returns 日期范围信息
 */
export function calculateDateRange(formData: Partial<ProfitFormData>): DateRangeInfo | null {
  const startDate = calculateStartDate(formData)
  if (!startDate) return null

  const endDate = calculateEndDate(formData)

  // ✅ 优化：使用 getDaysBetweenInclusive 函数
  const totalDays = getDaysBetweenInclusive(startDate, endDate)

  const today = new Date()
  // ✅ 优化：使用 getDaysBetween 函数
  const todayIndex = getDaysBetween(startDate, today)

  return {
    startDate,
    endDate,
    totalDays,
    todayIndex
  }
}

/**
 * 提取固定成本数据
 *
 * @param businessData - 业务数据
 * @returns 固定成本
 */
export function extractFixedCosts(businessData: CostResultBusinessData): FixedCosts {
  const parseAmount = (value: string | number | undefined) => {
    if (value === undefined || value === null) return 0
    if (typeof value === 'number') return value
    if (!value) return 0
    return parseFloat(String(value).replace(/,/g, ''))
  }

  return {
    purchase: parseAmount(businessData.purchaseCost),
    otherTax: parseAmount(businessData.otherTaxCost),
    stampTax: parseAmount(businessData.stampTaxCost),
    bankFees: parseAmount(businessData.bankFeesCost),
    paymentBankFees: (businessData._details?.payments || []).map((payment) => ({
      amountRMB: parseAmount(payment.amountRMB),
      handlingFee: parseAmount(payment.handlingFee),
      telegraphFee: parseAmount(payment.telegraphFee),
      feesTotal: parseAmount(payment.feesTotal)
    }))
  }
}

/**
 * 提取仓储参数
 *
 * @param formData - 表单数据
 * @returns 仓储参数
 */
export function extractWarehouseParams(formData: Partial<ProfitFormData>): WarehouseParams {
  return {
    warehouseDate: formData.goods?.warehouseDate ? new Date(formData.goods.warehouseDate) : null,
    unitPrice: formData.warehouse?.unitPrice || 0,
    inOutFee: formData.warehouse?.inOutFee || 0,
    contractWeight: formData.purchase?.contractWeight || 0,
    paymentDate: formData.warehouse?.paymentDate ? new Date(formData.warehouse.paymentDate) : null
  }
}

/**
 * 提取资金成本参数
 *
 * @param formData - 表单数据
 * @returns 资金成本参数
 */
export function extractFundCostParams(formData: Partial<ProfitFormData>): FundCostParams {
  return {
    fundAssessmentRate: (formData.settlement?.fundAssessmentRate || 0) / 100,
    settlementDate: formData.settlement?.date ? new Date(formData.settlement.date) : new Date()
  }
}

/**
 * 计算某一天的采购成本
 *
 * 重构：使用固定成本和付款比例计算，避免重复实现
 *
 * @param currentDate - 当前日期
 * @param formData - 表单数据
 * @param fixedCosts - 固定成本
 * @returns 当天的采购成本
 */
export function calculateDailyPurchaseCost(
  currentDate: Date,
  formData: Partial<ProfitFormData>,
  fixedCosts: FixedCosts
): number {
  let dailyCost = 0

  if (formData.payments) {
    formData.payments.forEach((payment) => {
      const paymentDate = payment.time ? new Date(payment.time) : null
      if (paymentDate && paymentDate.toDateString() === currentDate.toDateString()) {
        const ratio = payment.ratio || 0
        // 使用固定成本按比例分配
        dailyCost += fixedCosts.purchase * (ratio / FULL_PERCENTAGE)
      }
    })
  }

  return dailyCost
}

/**
 * 计算某一天的税费成本
 *
 * @param currentDate - 当前日期
 * @param formData - 表单数据
 * @param fixedCosts - 固定成本
 * @returns { otherTax: 其他税费, stampTax: 印花税 }
 */
export function calculateDailyTaxCost(
  currentDate: Date,
  formData: Partial<ProfitFormData>,
  fixedCosts: FixedCosts
): { otherTax: number; stampTax: number } {
  const taxPaymentDate = formData.tax?.paymentDate ? new Date(formData.tax.paymentDate) : null

  if (taxPaymentDate && taxPaymentDate.toDateString() === currentDate.toDateString()) {
    return {
      otherTax: fixedCosts.otherTax,
      stampTax: fixedCosts.stampTax
    }
  }

  return { otherTax: 0, stampTax: 0 }
}

/**
 * 计算某一天的仓储成本
 *
 * 重构：复用 dateHelpers 中的函数
 *
 * @param currentDate - 当前日期
 * @param warehouseParams - 仓储参数
 * @returns 当天的仓储成本
 */
export function calculateDailyWarehouseCost(
  currentDate: Date,
  warehouseParams: WarehouseParams
): number {
  const { warehouseDate, unitPrice, inOutFee, contractWeight } = warehouseParams

  if (!warehouseDate || currentDate < warehouseDate) {
    return 0
  }

  // 复用 dateHelpers 中的函数
  const actualStorageDays = getDaysBetweenInclusive(warehouseDate, currentDate)
  const storageFee = actualStorageDays * unitPrice * contractWeight

  return storageFee + inOutFee * contractWeight
}

/**
 * 计算付款产生的资金成本
 *
 * 重构：使用跨年度加权计算
 *
 * @param currentDate - 当前日期
 * @param formData - 表单数据
 * @param fixedCosts - 固定成本
 * @param fundParams - 资金成本参数
 * @returns 付款资金成本
 */
export function calculatePaymentFundCost(
  currentDate: Date,
  formData: Partial<ProfitFormData>,
  fixedCosts: FixedCosts,
  fundParams: FundCostParams
): number {
  let totalFundCost = 0

  if (formData.payments) {
    formData.payments.forEach((payment) => {
      const paymentDate = payment.time ? new Date(payment.time) : null
      if (paymentDate && currentDate >= paymentDate) {
        const paymentAmount = fixedCosts.purchase * ((payment.ratio || 0) / FULL_PERCENTAGE)

        // 使用跨年度加权计算
        const weightedDays = calculateCrossYearOccupancyDays(paymentDate, currentDate)
        // 资金成本 = 金额 × (加权天数 / 当年天数) × 费率（考虑闰年）
        const daysInYear = getDaysInYear(paymentDate.getFullYear())
        totalFundCost += (paymentAmount * weightedDays * fundParams.fundAssessmentRate) / daysInYear
      }
    })
  }

  return totalFundCost
}

/**
 * 计算税款产生的资金成本
 *
 * 重构：使用跨年度加权计算
 *
 * @param currentDate - 当前日期
 * @param formData - 表单数据
 * @param fixedCosts - 固定成本
 * @param fundParams - 资金成本参数
 * @returns 税款资金成本
 */
export function calculateTaxFundCost(
  currentDate: Date,
  formData: Partial<ProfitFormData>,
  fixedCosts: FixedCosts,
  fundParams: FundCostParams
): number {
  const taxPaymentDate = formData.tax?.paymentDate ? new Date(formData.tax.paymentDate) : null

  if (!taxPaymentDate || currentDate < taxPaymentDate) {
    return 0
  }

  const taxAmount = fixedCosts.otherTax

  // 使用跨年度加权计算
  const weightedDays = calculateCrossYearOccupancyDays(taxPaymentDate, currentDate)
  // 资金成本 = 金额 × (加权天数 / 当年天数) × 费率（考虑闰年）
  const daysInYear = getDaysInYear(taxPaymentDate.getFullYear())
  return (taxAmount * weightedDays * fundParams.fundAssessmentRate) / daysInYear
}

/**
 * 计算仓储费产生的资金成本
 *
 * 重构：复用 dateHelpers 中的函数
 *
 * @param currentDate - 当前日期
 * @param warehouseParams - 仓储参数
 * @param fundParams - 资金成本参数
 * @returns 仓储费资金成本
 */
export function calculateWarehouseFundCost(
  currentDate: Date,
  warehouseParams: WarehouseParams,
  fundParams: FundCostParams
): number {
  const { warehouseDate, unitPrice, inOutFee, contractWeight, paymentDate } = warehouseParams

  const effectivePaymentDate = paymentDate || warehouseDate

  if (!effectivePaymentDate || !warehouseDate || currentDate < effectivePaymentDate) {
    return 0
  }

  // ✅ 修复：复用 dateHelpers 中的函数，避免重复实现
  const actualStorageDays = getDaysBetweenInclusive(warehouseDate, currentDate)
  const storageFee = actualStorageDays * unitPrice * contractWeight
  const totalWarehouseCost = storageFee + inOutFee * contractWeight

  // 使用跨年度加权计算资金成本
  const weightedDays = calculateCrossYearOccupancyDays(effectivePaymentDate, currentDate)
  // 资金成本 = 金额 × (加权天数 / 当年天数) × 费率（考虑闰年）
  const daysInYear = getDaysInYear(effectivePaymentDate.getFullYear())
  return (totalWarehouseCost * weightedDays * fundParams.fundAssessmentRate) / daysInYear
}

/**
 * 计算某一天的总资金成本
 *
 * @param currentDate - 当前日期
 * @param formData - 表单数据
 * @param fixedCosts - 固定成本
 * @param warehouseParams - 仓储参数
 * @param fundParams - 资金成本参数
 * @returns 当天的总资金成本
 */
export function calculateDailyFundCost(
  currentDate: Date,
  formData: Partial<ProfitFormData>,
  fixedCosts: FixedCosts,
  warehouseParams: WarehouseParams,
  fundParams: FundCostParams
): number {
  const paymentFundCost = calculatePaymentFundCost(currentDate, formData, fixedCosts, fundParams)
  const taxFundCost = calculateTaxFundCost(currentDate, formData, fixedCosts, fundParams)
  const warehouseFundCost = calculateWarehouseFundCost(currentDate, warehouseParams, fundParams)

  return paymentFundCost + taxFundCost + warehouseFundCost
}

/**
 * 计算某一天的银行费用
 *
 * 重构：使用常量 FULL_PERCENTAGE
 *
 * @param currentDate - 当前日期
 * @param formData - 表单数据
 * @param fixedCosts - 固定成本
 * @returns 当天的银行费用
 */
export function calculateDailyBankFees(
  currentDate: Date,
  formData: Partial<ProfitFormData>,
  fixedCosts: FixedCosts
): number {
  let dailyCost = 0

  if (formData.payments) {
    formData.payments.forEach((payment, index) => {
      const paymentDate = payment.time ? new Date(payment.time) : null
      if (paymentDate && paymentDate.toDateString() === currentDate.toDateString()) {
        const detail = fixedCosts.paymentBankFees[index]
        if (detail) {
          dailyCost += detail.feesTotal
          return
        }

        const ratio = payment.ratio || 0
        dailyCost += fixedCosts.bankFees * (ratio / FULL_PERCENTAGE)
      }
    })
  }

  return dailyCost
}

/**
 * 将成本数组转换为单吨成本
 *
 * @param costs - 成本数组
 * @param weight - 合同重量
 * @returns 单吨成本数组
 */
export function convertToPerTonCosts(costs: number[], weight: number): number[] {
  const effectiveWeight = weight || 1
  return costs.map((v) => v / effectiveWeight)
}

/**
 * 计算成本占比
 *
 * @param costs - 成本数组
 * @param totalCosts - 总成本数组
 * @returns 占比数组（百分比）
 */
export function calculateCostPercentages(costs: number[], totalCosts: number[]): number[] {
  return costs.map((v, i) => (totalCosts[i] > 0 ? (v / totalCosts[i]) * 100 : 0))
}

/**
 * 生成日期标签数组
 *
 * @param startDate - 开始日期
 * @param days - 天数
 * @returns 日期标签数组
 */
export function generateDateLabels(startDate: Date, days: number): string[] {
  const labels: string[] = []

  for (let i = 0; i < days; i++) {
    const currentDate = new Date(startDate)
    currentDate.setDate(currentDate.getDate() + i)
    labels.push(currentDate.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' }))
  }

  return labels
}

/**
 * 计算每日成本数据（主函数）
 *
 * 这是重构后的主函数，将原来的大函数拆分为多个小函数
 *
 * @param formData - 表单数据
 * @param businessData - 业务数据
 * @returns 每日成本计算结果
 */
export function calculateDailyCosts(
  formData: Partial<ProfitFormData>,
  businessData: CostResultBusinessData
): DailyCostsResult | null {
  // 1. 计算日期范围
  const dateRange = calculateDateRange(formData)
  if (!dateRange) {
    return null
  }

  const { startDate, totalDays, todayIndex } = dateRange

  // 2. 提取参数
  const fixedCosts = extractFixedCosts(businessData)
  const warehouseParams = extractWarehouseParams(formData)
  const fundParams = extractFundCostParams(formData)

  // 3. 初始化数组
  const dates: string[] = []
  const purchaseCosts: number[] = []
  const otherTaxCosts: number[] = []
  const stampTaxCosts: number[] = []
  const warehouseCosts: number[] = []
  const fundCosts: number[] = []
  const bankFeesCosts: number[] = []
  const totalCosts: number[] = []

  // 4. 遍历每一天计算成本
  for (let i = 0; i < totalDays; i++) {
    const currentDate = new Date(startDate)
    currentDate.setDate(currentDate.getDate() + i)

    // 生成日期标签
    dates.push(currentDate.toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit' }))

    // 计算各项成本
    const dailyPurchase = calculateDailyPurchaseCost(currentDate, formData, fixedCosts)
    const dailyTax = calculateDailyTaxCost(currentDate, formData, fixedCosts)
    const dailyWarehouse = calculateDailyWarehouseCost(currentDate, warehouseParams)
    const dailyFund = calculateDailyFundCost(
      currentDate,
      formData,
      fixedCosts,
      warehouseParams,
      fundParams
    )
    const dailyBankFees = calculateDailyBankFees(currentDate, formData, fixedCosts)

    // 累加成本（堆积图需要累加值）
    const cumulativePurchase = (purchaseCosts[i - 1] || 0) + dailyPurchase
    const cumulativeOtherTax = (otherTaxCosts[i - 1] || 0) + dailyTax.otherTax
    const cumulativeStampTax = (stampTaxCosts[i - 1] || 0) + dailyTax.stampTax
    const cumulativeBankFees = (bankFeesCosts[i - 1] || 0) + dailyBankFees

    purchaseCosts.push(cumulativePurchase)
    otherTaxCosts.push(cumulativeOtherTax)
    stampTaxCosts.push(cumulativeStampTax)
    warehouseCosts.push(dailyWarehouse)
    fundCosts.push(dailyFund)
    bankFeesCosts.push(cumulativeBankFees)

    // 计算当天的总成本
    const dailyTotal =
      cumulativePurchase +
      cumulativeOtherTax +
      cumulativeStampTax +
      dailyWarehouse +
      dailyFund +
      cumulativeBankFees
    totalCosts.push(dailyTotal)
  }

  // 5. 转换为单吨成本
  const weight = warehouseParams.contractWeight
  const purchaseCostsPerTon = convertToPerTonCosts(purchaseCosts, weight)
  const otherTaxCostsPerTon = convertToPerTonCosts(otherTaxCosts, weight)
  const stampTaxCostsPerTon = convertToPerTonCosts(stampTaxCosts, weight)
  const warehouseCostsPerTon = convertToPerTonCosts(warehouseCosts, weight)
  const fundCostsPerTon = convertToPerTonCosts(fundCosts, weight)
  const bankFeesCostsPerTon = convertToPerTonCosts(bankFeesCosts, weight)

  // 6. 计算占比
  const purchasePercentages = calculateCostPercentages(purchaseCosts, totalCosts)
  const otherTaxPercentages = calculateCostPercentages(otherTaxCosts, totalCosts)
  const stampTaxPercentages = calculateCostPercentages(stampTaxCosts, totalCosts)
  const warehousePercentages = calculateCostPercentages(warehouseCosts, totalCosts)
  const fundPercentages = calculateCostPercentages(fundCosts, totalCosts)
  const bankFeesPercentages = calculateCostPercentages(bankFeesCosts, totalCosts)

  // 7. 组装结果
  return {
    dates,
    todayIndex,
    series: [
      {
        name: '采购成本',
        data: purchaseCosts,
        dataPerTon: purchaseCostsPerTon,
        percentages: purchasePercentages,
        color: '#5470c6'
      },
      {
        name: '其他税费成本',
        data: otherTaxCosts,
        dataPerTon: otherTaxCostsPerTon,
        percentages: otherTaxPercentages,
        color: '#91cc75'
      },
      {
        name: '印花税成本',
        data: stampTaxCosts,
        dataPerTon: stampTaxCostsPerTon,
        percentages: stampTaxPercentages,
        color: '#fac858'
      },
      {
        name: '仓储成本',
        data: warehouseCosts,
        dataPerTon: warehouseCostsPerTon,
        percentages: warehousePercentages,
        color: '#ee6666'
      },
      {
        name: '资金成本',
        data: fundCosts,
        dataPerTon: fundCostsPerTon,
        percentages: fundPercentages,
        color: '#73c0de'
      },
      {
        name: '银行费用',
        data: bankFeesCosts,
        dataPerTon: bankFeesCostsPerTon,
        percentages: bankFeesPercentages,
        color: '#3ba272'
      }
    ],
    totalCosts
  }
}
