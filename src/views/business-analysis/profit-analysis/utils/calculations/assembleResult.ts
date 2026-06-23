/**
 * 利润计算模块 - 结果组装
 *
 * 将各个模块的计算结果组装成最终的计算结果
 *
 * @module calculations/assembleResult
 */

import { formatAmount, formatDate } from '../helpers'
import { MAX_PROFIT_RATE, MIN_PROFIT_RATE } from '../constants'
import type { BasicDataResult } from './basicData'
import type { PurchaseDataResult } from './purchaseData'
import type { TaxDataResult } from './taxData'
import type { WarehouseDataResult } from './warehouseData'
import type { FundDataResult } from './fundData'
import type { ProfitDataResult } from './profitData'
import type { ProfitFormData } from '../types'

/**
 * 格式化资金利润率显示（处理极端值）
 *
 * @param fundProfitRate - 资金利润率
 * @returns 格式化后的显示对象
 */
function formatFundProfitRateDisplay(fundProfitRate: number) {
  if (fundProfitRate >= MAX_PROFIT_RATE) {
    return {
      value: formatAmount(fundProfitRate),
      display: '极高',
      tooltip: '资金占用极小，利润率无法准确计算',
      level: 'extreme-high'
    }
  } else if (fundProfitRate <= MIN_PROFIT_RATE) {
    return {
      value: formatAmount(fundProfitRate),
      display: '亏损超过本金',
      tooltip: '亏损金额超过投入本金',
      level: 'extreme-low'
    }
  } else {
    return {
      value: formatAmount(fundProfitRate),
      display: formatAmount(fundProfitRate),
      tooltip: '年化资金利润率',
      level: fundProfitRate > 0 ? 'positive' : 'negative'
    }
  }
}

/**
 * 组装最终计算结果
 *
 * @param form - 表单数据
 * @param basicData - 基础数据
 * @param purchaseData - 采购数据
 * @param taxData - 税费数据
 * @param warehouseData - 仓储数据
 * @param fundData - 资金数据
 * @param profitData - 利润数据
 * @returns 最终计算结果
 */
export function assembleCalculationResult(
  form: ProfitFormData,
  basicData: BasicDataResult,
  purchaseData: PurchaseDataResult,
  taxData: TaxDataResult,
  warehouseData: WarehouseDataResult,
  fundData: FundDataResult,
  profitData: ProfitDataResult
) {
  const { weight, today, ageDays, contractAmountForeign } = basicData
  const { paymentsDetails, bankFeesCost, totalExchangeRateBenefit } = purchaseData
  const {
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
    otherTaxCost,
    stampTaxCost,
    customsDutyFundCost,
    importVATFundCost,
    customsFeesFundCost,
    constructionTaxFundCost,
    stampTaxFundCost
  } = taxData
  const { storageDays, storageFee, inOutFee, warehouseCost, warehouseFundCost } = warehouseData
  const {
    totalFundCost,
    bankFeesFundCost,
    totalFundOccupation,
    holdingPeriodDays,
    weightedAvgHoldingDays,
    occupationDetails,
    clientServiceFeeRevenue
  } = fundData
  const {
    receiptsDetails,
    totalReceiptRevenue,
    purchaseCost,
    totalCost,
    minSalesPrice,
    netProfit,
    profitRate,
    fundProfitRate,
    clientServiceFeeRevenue: profitClientServiceFeeRevenue,
    exchangeRateBenefit,
    otherFeesRevenue,
    warehouseFeesRevenue,
    agentIncome,
    otherTaxCost: adjustedOtherTaxCost // 使用调整后的其他税费成本（包含清关费用）
  } = profitData

  // 销售收入（含税）
  const salesRevenueIncVAT = (form.sales.unitPrice || 0) * weight

  // 格式化日期
  const calculationDateISO = today.toISOString().split('T')[0] // YYYY-MM-DD 格式
  const calculationDateDisplay = formatDate(today) // YYYY/MM/DD 格式

  // 格式化资金利润率（处理极端值）
  const fundProfitRateDisplay = formatFundProfitRateDisplay(fundProfitRate)

  // 格式化付款明细
  const formattedPayments = paymentsDetails.map((p) => ({
    index: p.index,
    amountForeign: formatAmount(p.amountForeign),
    amountRMB: formatAmount(p.amountRMB),
    fundCost: formatAmount(p.fundCost),
    handlingFee: formatAmount(p.handlingFee),
    telegraphFee: formatAmount(p.telegraphFee),
    feesTotal: formatAmount(p.feesTotal),
    exchangeRateBenefit: formatAmount(p.exchangeRateBenefit)
  }))

  // 格式化收款明细
  const formattedReceipts = receiptsDetails.map((r) => ({
    index: r.index,
    depositRatio: formatAmount(r.depositRatio),
    depositExchangeRate: r.depositExchangeRate.toFixed(4),
    depositAmount: formatAmount(r.depositAmount),
    fundRevenue: formatAmount(r.fundRevenue)
  }))

  return {
    // 基础信息
    createTime: formatDate(new Date()),
    calculationDate: calculationDateISO, // 使用 ISO 格式 YYYY-MM-DD，便于图表匹配
    calculationDateDisplay: calculationDateDisplay, // 用于显示的格式 YYYY/MM/DD
    goodsFactoryNumber: form.goods.factoryNumber,
    goodsCategory: form.goods.category,
    businessMode: form.sales.businessMode,
    purchaseWeight: formatAmount(weight),
    holdingPeriodDays: holdingPeriodDays.toString(),
    weightedAvgHoldingDays: formatAmount(weightedAvgHoldingDays),

    // 成本明细
    purchaseCost: formatAmount(purchaseCost),
    otherTaxCost: formatAmount(adjustedOtherTaxCost), // 其他税费成本 = 城建税及附加 + 清关费（清关费 + 滞纳金）
    stampTaxCost: formatAmount(stampTaxCost),
    warehouseCost: formatAmount(warehouseCost),
    fundCost: formatAmount(totalFundCost),
    bankFeesCost: formatAmount(bankFeesCost),

    // 收入与利润
    totalCost: formatAmount(totalCost),
    salesRevenueExVAT: formatAmount(salesRevenueExVAT),
    agentIncome: formatAmount(agentIncome), // 代理模式营业收入基数（客户实际付出的全额费用，不含税）
    // 统一营业收入字段：代理模式用 agentIncome（客户全额付出），自营模式用 salesRevenueExVAT（不含税销售收入）
    // 注意：此注释描述的是下方 revenueBase 的统一逻辑，而非 agentIncome 本身
    revenueBase: formatAmount(
      form.sales.businessMode === 'agent' ? agentIncome : salesRevenueExVAT
    ),
    minSalesPrice: formatAmount(minSalesPrice),
    fundRevenue: formatAmount(totalReceiptRevenue),
    clientServiceFeeRevenue: formatAmount(clientServiceFeeRevenue), // 新增：客户服务费收益
    exchangeRateBenefit: formatAmount(exchangeRateBenefit), // 新增：汇率优惠收益
    otherFeesRevenue: formatAmount(otherFeesRevenue), // 新增：其他费用收益
    warehouseFeesRevenue: formatAmount(warehouseFeesRevenue), // 新增：仓储费用收益
    netProfit: formatAmount(netProfit),
    profitRate: formatAmount(profitRate),
    fundProfitRate: fundProfitRateDisplay.value, // 格式化的数值
    fundProfitRateDisplay: fundProfitRateDisplay.display, // 显示文本（可能是"极高"等）
    fundProfitRateTooltip: fundProfitRateDisplay.tooltip, // 提示文本
    fundProfitRateLevel: fundProfitRateDisplay.level, // 级别（用于UI着色）

    // 原始数值（用于反算系统）
    _raw: {
      weight,
      netProfit,
      profitRate,
      fundProfitRate,
      salesRevenueExVAT,
      agentIncome,
      revenueBase: form.sales.businessMode === 'agent' ? agentIncome : salesRevenueExVAT,
      totalCost,
      avgFundOccupation: fundData.avgFundOccupation,
      weightedAvgHoldingDays,
      totalFundOccupation,
      // 代理模式收益字段（直接存原始数值，供 profitModel.ts 使用，避免解析格式化字符串）
      clientServiceFeeRevenue: profitClientServiceFeeRevenue,
      exchangeRateBenefit,
      otherFeesRevenue,
      warehouseFeesRevenue
    },

    // 详细计算结果
    _details: {
      contractAmountForeign: formatAmount(contractAmountForeign),
      ageDays: ageDays.toString(),
      storageDays: storageDays.toString(),
      salesRevenueIncVAT: formatAmount(salesRevenueIncVAT),
      salesRevenueExVAT: formatAmount(salesRevenueExVAT),
      salesVAT: formatAmount(salesVAT),
      payableVAT: formatAmount(payableVAT),
      warehouse: {
        storageFee: formatAmount(storageFee),
        inOutFee: formatAmount(inOutFee),
        fundCost: formatAmount(warehouseFundCost)
      },
      payments: formattedPayments,
      receipts: formattedReceipts,
      tax: {
        customsDuty: formatAmount(customsDuty),
        importVAT: formatAmount(importVAT),
        stampPurchase: formatAmount(stampPurchase),
        stampSales: formatAmount(stampSales),
        constructionTax: formatAmount(constructionTax),
        clearanceFee: formatAmount(clearanceFee),
        lateFee: formatAmount(lateFee),
        customsDutyFundCost: formatAmount(customsDutyFundCost),
        importVATFundCost: formatAmount(importVATFundCost),
        customsFeesFundCost: formatAmount(customsFeesFundCost),
        constructionTaxFundCost: formatAmount(constructionTaxFundCost),
        stampTaxFundCost: formatAmount(stampTaxFundCost)
      },
      // 直接使用 fundData 中已计算好的占用数据，避免重复计算
      fundOccupation: {
        purchase: formatAmount(occupationDetails.purchase),
        customsDuty: formatAmount(occupationDetails.customsDuty),
        importVAT: formatAmount(occupationDetails.importVAT),
        customsFees: formatAmount(occupationDetails.customsFees),
        constructionTax: formatAmount(occupationDetails.constructionTax),
        stampTax: formatAmount(occupationDetails.stampTax),
        warehouse: formatAmount(occupationDetails.warehouse),
        bankFees: formatAmount(occupationDetails.bankFees),
        total: formatAmount(totalFundOccupation)
      },
      bankFeesFundCost: formatAmount(bankFeesFundCost)
    },

    // 保存原始表单数据
    _formData: JSON.parse(JSON.stringify(form))
  }
}
