/**
 * 业务数据映射工具函数
 *
 * @module businessHelpers
 */
import type { BusinessRecord, CalculationResult } from '../types'
import type { ProfitFormData } from '../types'
import { performCalculations } from '../calculations'

type AnalysisRow = BusinessRecord & CalculationResult

/**
 * 对单行 AnalysisRow 执行计算，并将计算结果合并回该行
 *
 * @param item - 原始行数据
 * @param date - 计算基准日期
 * @returns 合并了最新计算结果的行
 */
export async function recalculateRow(item: AnalysisRow, date: Date): Promise<AnalysisRow> {
  if (!item._formData) return item
  try {
    const calc = await performCalculations(item._formData, date)
    return {
      ...item,
      purchaseCost: calc.purchaseCost,
      otherTaxCost: calc.otherTaxCost,
      stampTaxCost: calc.stampTaxCost,
      warehouseCost: calc.warehouseCost,
      fundCost: calc.fundCost,
      bankFeesCost: calc.bankFeesCost,
      totalCost: calc.totalCost,
      salesRevenueExVAT: calc.salesRevenueExVAT,
      minSalesPrice: calc.minSalesPrice,
      fundRevenue: calc.fundRevenue,
      netProfit: calc.netProfit,
      profitRate: calc.profitRate,
      fundProfitRate: calc.fundProfitRate,
      calculationDate: calc.calculationDate,
      calculationDateDisplay: calc.calculationDateDisplay,
      holdingPeriodDays: calc.holdingPeriodDays
    }
  } catch (err) {
    console.error('计算失败:', err)
    return item
  }
}

/** 后端返回的原始业务条目类型 */
interface RawBusinessItem {
  id?: number | string | null
  userId?: number | string | null
  userEmail?: string | null
  userName?: string | null
  createTime?: string | null
  updateTime?: string | null
  businessData: Record<string, unknown>
}

/** 映射后的业务行类型（含兼容旧字段） */
type MappedBusinessRow = BusinessRecord & {
  id: number
  userId: string
  userEmail: string
  userName: string
  updateTime: string
  taxCost?: string
  financeCost?: string
  fundAssessmentCost?: string
}

/**
 * 将后端原始业务条目映射为前端所需的 AnalysisRow 基础结构
 *
 * 同时处理旧字段名的兼容（taxCost → otherTaxCost 等）
 *
 * @param item - 后端返回的原始业务条目
 * @returns 映射后并兼容旧字段的业务行数据
 */
export function mapBusinessRow(item: RawBusinessItem | BusinessRecord): MappedBusinessRow {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const businessData = ((item as any).businessData ?? item) as Record<string, unknown>
  const createTime = item.createTime ? new Date(item.createTime).toLocaleDateString('zh-CN') : ''
  const updateTime = item.updateTime ? new Date(item.updateTime).toLocaleDateString('zh-CN') : ''

  const mappedData = {
    id: Number(item.id ?? 0),
    userId: String(item.userId ?? ''),
    userEmail: String(item.userEmail ?? ''),
    userName: item.userName || '未知用户',
    ...Object.fromEntries(Object.entries(businessData).filter(([key]) => key !== 'id')),
    _formData: (businessData.formData || businessData._formData) as ProfitFormData,
    createTime,
    updateTime
  } as MappedBusinessRow

  // 兼容旧字段名：如果新字段不存在，使用旧字段或默认值
  if (!mappedData.otherTaxCost) mappedData.otherTaxCost = mappedData.taxCost || '0.00'
  if (!mappedData.stampTaxCost) mappedData.stampTaxCost = '0.00'
  if (!mappedData.fundCost) {
    const old1 = parseFloat(mappedData.financeCost || '0')
    const old2 = parseFloat(mappedData.fundAssessmentCost || '0')
    mappedData.fundCost = (old1 + old2).toFixed(2)
  }
  if (!mappedData.bankFeesCost) mappedData.bankFeesCost = '0.00'
  if (!mappedData.fundRevenue) mappedData.fundRevenue = '0.00'
  if (!mappedData.minSalesPrice) mappedData.minSalesPrice = '0.00'

  return mappedData
}
