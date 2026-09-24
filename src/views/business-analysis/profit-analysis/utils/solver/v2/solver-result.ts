/**
 * 多变量求解器 V3 — 结果装配与诊断
 *
 * 负责：失败结果构造、结果为 0 时的诊断信息。
 */
import type { ProfitFormData } from '../../types'
import type { ReverseCalculationResult, SolverStatus } from '../../types/reverseTypes'
import type { ProfitModelResult } from '../../model/profitModel'

/**
 * 诊断结果为0的原因
 */
export function diagnoseZeroResult(
  formData: Partial<ProfitFormData>,
  result: ProfitModelResult | null
): string[] {
  const issues: string[] = []

  // 检查基础数据
  if (!formData.purchase?.contractWeight || formData.purchase.contractWeight === 0) {
    issues.push('❌ 采购重量为0或未设置')
  }

  if (!formData.sales?.unitPrice || formData.sales.unitPrice === 0) {
    issues.push('❌ 销售单价为0或未设置')
  }

  if (result?.weight === 0) {
    issues.push('❌ 计算重量为0')
  }

  if (result?.totalCost === 0) {
    issues.push('❌ 总成本为0 - 检查采购成本、税费、仓储费等')
  }

  if (result?.salesRevenueExVAT === 0) {
    issues.push('❌ 销售收入为0 - 检查销售单价和重量')
  }

  if (!formData.warehouse?.unitPrice && !formData.warehouse?.inOutFee) {
    issues.push('⚠️ 仓储信息不完整')
  }

  if (!formData.purchase?.unitPrice) {
    issues.push('⚠️ 采购单价未设置')
  }

  if (!formData.customs?.clearanceFee && !formData.customs?.lateFee) {
    issues.push('⚠️ 海关费用未设置')
  }

  return issues.length > 0 ? issues : ['✓ 数据完整，但计算结果为0']
}

/**
 * 创建失败结果
 */
export function createFailureResult(
  status: SolverStatus,
  message: string,
  diagnostics?: string[]
): ReverseCalculationResult {
  const fullMessage =
    diagnostics && diagnostics.length > 0
      ? `${message}\n\n诊断信息：\n${diagnostics.join('\n')}`
      : message

  return {
    status,
    success: false,
    message: fullMessage,
    verification: {
      netProfit: 0,
      profitRate: 0,
      fundProfitRate: 0,
      profitPerTon: 0,
      salesRevenueExVAT: 0,
      totalCost: 0
    },
    constraintChecks: [],
    solverInfo: {
      iterations: 0,
      convergenceError: 0,
      pricePrecision: 0,
      elapsedTime: 0,
      initialRange: [0, 0],
      finalRange: [0, 0]
    }
  }
}
