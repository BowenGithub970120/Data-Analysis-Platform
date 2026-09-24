/**
 * 多变量求解器 V3 — 变量空间（搜索范围 / 标准化 / 变量回填表单）
 *
 * 对应原求解器的"建模 + 预处理"阶段。
 */
import type { ProfitFormData, SalesInfo } from '../../types'
import type { ReverseCalculationVariable } from '../../types/reverseTypes'
import type { NormalizationStats, VariableRange, VariableValues } from './solver-types'

/**
 * 获取变量的默认搜索范围
 */
export function getDefaultRange(
  variable: ReverseCalculationVariable,
  formData: Partial<ProfitFormData>
): VariableRange {
  switch (variable) {
    case 'clientServiceFeeRate':
      return { min: 0, max: 10 }

    case 'clientWarehouseUnitPrice': {
      const actualPrice = formData.warehouse?.unitPrice ?? 0
      return {
        min: actualPrice,
        max: Math.max(actualPrice * 3, actualPrice + 10)
      }
    }

    case 'clientInOutFee': {
      const actualFee = formData.warehouse?.inOutFee ?? 0
      return {
        min: actualFee,
        max: Math.max(actualFee * 3, actualFee + 100)
      }
    }

    case 'clientOtherFees': {
      const bankFees =
        formData.payments?.reduce((sum, p) => {
          const fees = (p.otherFees ?? 0) * ((p.ratio ?? 0) / 100)
          return sum + fees
        }, 0) ?? 0
      const customsFees = (formData.customs?.clearanceFee ?? 0) + (formData.customs?.lateFee ?? 0)
      const baseCost = bankFees + customsFees
      return {
        min: baseCost,
        max: baseCost + 50000
      }
    }

    default:
      return { min: 0, max: 100000 }
  }
}

/**
 * 第一阶段：计算标准化统计信息
 */
export function computeNormalizationStats(
  variables: ReverseCalculationVariable[],
  ranges: Map<ReverseCalculationVariable, VariableRange>
): Map<string, NormalizationStats> {
  const stats = new Map<string, NormalizationStats>()

  for (const variable of variables) {
    const range = ranges.get(variable)!
    const mean = (range.min + range.max) / 2
    const std = (range.max - range.min) / 6 // 假设均匀分布，3σ = range

    stats.set(variable, {
      mean,
      std: Math.max(std, 1e-6), // 防止除以0
      min: range.min,
      max: range.max
    })
  }

  return stats
}

/**
 * 标准化变量值
 */
export function _normalizeValues(
  values: VariableValues,
  stats: Map<string, NormalizationStats>
): VariableValues {
  const normalized: VariableValues = {}

  for (const [key, value] of Object.entries(values)) {
    if (value === undefined) continue
    const stat = stats.get(key)
    if (!stat) continue

    normalized[key as keyof VariableValues] = (value - stat.mean) / stat.std
  }

  return normalized
}

/**
 * 反标准化变量值
 */
export function _denormalizeValues(
  normalized: VariableValues,
  stats: Map<string, NormalizationStats>
): VariableValues {
  const denormalized: VariableValues = {}

  for (const [key, value] of Object.entries(normalized)) {
    if (value === undefined) continue
    const stat = stats.get(key)
    if (!stat) continue

    denormalized[key as keyof VariableValues] = value * stat.std + stat.mean
  }

  return denormalized
}

/**
 * 应用变量值到表单数据
 */
export function applyVariablesToForm(
  formData: Partial<ProfitFormData>,
  values: VariableValues
): Partial<ProfitFormData> {
  const updatedForm = { ...formData }

  if (!updatedForm.sales) {
    updatedForm.sales = {
      businessMode: 'agent',
      unitPrice: null,
      category: null,
      origin: null,
      factoryCode: '',
      productName: null,
      customerName: null,
      clientServiceFeeRate: null,
      clientWarehouseUnitPrice: null,
      clientInOutFee: null,
      clientOtherFees: null,
      receipts: []
    } satisfies SalesInfo
  }

  if (values.clientServiceFeeRate !== undefined) {
    updatedForm.sales.clientServiceFeeRate = values.clientServiceFeeRate
  }

  if (values.clientWarehouseUnitPrice !== undefined) {
    updatedForm.sales.clientWarehouseUnitPrice = values.clientWarehouseUnitPrice
  }

  if (values.clientInOutFee !== undefined) {
    updatedForm.sales.clientInOutFee = values.clientInOutFee
  }

  if (values.clientOtherFees !== undefined) {
    updatedForm.sales.clientOtherFees = values.clientOtherFees
  }

  return updatedForm
}
