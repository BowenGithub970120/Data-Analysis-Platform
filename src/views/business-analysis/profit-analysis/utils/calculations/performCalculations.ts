/**
 * 利润计算模块 - 主计算函数
 *
 * @module calculations/performCalculations
 */

import { calculateBasicData } from './basicData'
import { calculatePurchaseData } from './purchaseData'
import { calculateTaxData } from './taxData'
import { calculateWarehouseData } from './warehouseData'
import { CONSTRUCTION_TAX_RATE } from '../constants'
import { calculateFundData } from './fundData'
import { calculateProfitData } from './profitData'
import { assembleCalculationResult } from './assembleResult'
import type { ProfitFormData } from '../types'

/**
 * 执行利润计算（重构版）
 *
 * 重构后的主函数，将计算逻辑拆分为6个步骤：
 * 1. 基础数据计算
 * 2. 采购成本计算
 * 3. 税费计算
 * 4. 仓储成本计算
 * 5. 资金成本计算
 * 6. 利润计算
 * 7. 结果组装
 *
 * 代理模式特殊处理（迭代法求解循环依赖）：
 * - 最终单价依赖于总成本（包含城建税）
 * - 城建税依赖于销售价格（即最终单价）
 * - 使用迭代法求解：初始假设单价 -> 计算税费 -> 计算新单价 -> 重复直到收敛
 *
 * @param form - 表单数据
 * @param calculationDate - 计算日期（默认为今天）
 * @returns 计算结果
 */
export const performCalculations = async (form: ProfitFormData, calculationDate?: Date) => {
  const isAgentMode = form.sales.businessMode === 'agent'

  try {
    // 1. 基础数据计算
    const basicData = calculateBasicData(form, calculationDate)

    // 2. 采购成本计算
    const purchaseData = await calculatePurchaseData(form, basicData)

    // 3. 税费计算
    let taxData = await calculateTaxData(form, basicData, purchaseData)

    // 4. 仓储成本计算
    const warehouseData = calculateWarehouseData(form, basicData)

    // 5. 资金成本计算
    let fundData = calculateFundData(form, basicData, purchaseData, taxData, warehouseData)

    // 代理模式：迭代法求解最终单价（考虑城建税循环依赖）
    // finalForm 在代理模式下为迭代收敛后含最终单价的表单，自营模式与 form 相同
    let finalForm: ProfitFormData = form

    if (isAgentMode) {
      const MAX_ITERATIONS = 10
      const TOLERANCE = 0.01 // 收敛容差：0.01元

      let currentUnitPrice = 0
      let iteration = 0

      // 初始估算：不考虑城建税的单价
      // 保本价公式：P = [(C₀ - V_in·t + S) × (1+v)] / [W × (1 - v·t)]
      // 其中 C₀=固定成本(不含城建税/印花税), S=印花税, v=增值税率, t=城建税率
      const purchaseCost = purchaseData.totalPaymentRMB + taxData.customsDuty
      // adjustedOtherTaxCost = otherTaxCost（城建税）+ customsFees（清关费），与 profitData.ts 口径一致
      const adjustedOtherTaxCost = taxData.otherTaxCost + taxData.customsFees
      const fixedCostExStamp =
        purchaseCost +
        adjustedOtherTaxCost +
        warehouseData.warehouseCost +
        purchaseData.bankFeesCost +
        fundData.totalFundCost
      const salesVatRate = taxData.salesVatRate
      const importVAT = taxData.importVAT
      currentUnitPrice =
        ((fixedCostExStamp - importVAT * CONSTRUCTION_TAX_RATE + taxData.stampTaxCost) *
          (1 + salesVatRate)) /
        (basicData.weight * (1 - salesVatRate * CONSTRUCTION_TAX_RATE))

      // 迭代求解
      while (iteration < MAX_ITERATIONS) {
        // 使用当前含税单价重新计算税费
        const formWithPrice = {
          ...form,
          sales: {
            ...form.sales,
            unitPrice: currentUnitPrice
          }
        }

        taxData = await calculateTaxData(formWithPrice, basicData, purchaseData)
        fundData = calculateFundData(formWithPrice, basicData, purchaseData, taxData, warehouseData)

        // 重新计算新单价：P = [(C₀ - V_in·t + S) × (1+v)] / [W × (1 - v·t)]
        const newPurchaseCost = purchaseData.totalPaymentRMB + taxData.customsDuty
        // adjustedOtherTaxCost = otherTaxCost（城建税）+ customsFees（清关费），与 profitData.ts 口径一致
        const newAdjustedOtherTaxCost = taxData.otherTaxCost + taxData.customsFees
        const newFixedCostExStamp =
          newPurchaseCost +
          newAdjustedOtherTaxCost +
          warehouseData.warehouseCost +
          purchaseData.bankFeesCost +
          fundData.totalFundCost
        const newUnitPrice =
          ((newFixedCostExStamp -
            taxData.importVAT * CONSTRUCTION_TAX_RATE +
            taxData.stampTaxCost) *
            (1 + taxData.salesVatRate)) /
          (basicData.weight * (1 - taxData.salesVatRate * CONSTRUCTION_TAX_RATE))
        // 检查是否收敛
        if (Math.abs(newUnitPrice - currentUnitPrice) < TOLERANCE) {
          currentUnitPrice = newUnitPrice
          break
        }

        currentUnitPrice = newUnitPrice
        iteration++
      }

      // 最终确定单价后，构建最终表单并重新计算一次（确保所有数据一致）
      finalForm = {
        ...form,
        sales: {
          ...form.sales,
          unitPrice: currentUnitPrice
        }
      }

      taxData = await calculateTaxData(finalForm, basicData, purchaseData)
      fundData = calculateFundData(finalForm, basicData, purchaseData, taxData, warehouseData)
    }

    // 6. 利润计算
    // 代理模式使用 finalForm（含迭代收敛后的最终单价），自营模式使用原始 form
    const profitData = calculateProfitData(
      finalForm,
      basicData,
      purchaseData,
      taxData,
      warehouseData,
      fundData
    )

    // 7. 组装结果
    return assembleCalculationResult(
      finalForm,
      basicData,
      purchaseData,
      taxData,
      warehouseData,
      fundData,
      profitData
    )
  } catch (error) {
    // 将底层错误（如日期校验、税率查询失败等）转为含业务描述的错误向上抛出
    // 调用方（index.vue、profitModel.ts）可捕获并展示给用户
    const message = error instanceof Error ? error.message : '未知错误'
    throw new Error(`利润计算失败：${message}`)
  }
}
