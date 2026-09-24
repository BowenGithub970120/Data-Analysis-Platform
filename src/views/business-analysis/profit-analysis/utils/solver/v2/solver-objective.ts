/**
 * 多变量求解器 V3 — 目标函数与梯度
 *
 * 负责：目标函数取值（含自适应 L2 正则）、自适应 epsilon、有限差分梯度、
 *       条件数估计、自适应正则系数。
 */
import { calculateProfit } from '../../model/profitModel'
import type { ProfitFormData } from '../../types'
import type { ReverseCalculationVariable } from '../../types/reverseTypes'
import type { ProfitModelResult } from '../../model/profitModel'
import { applyVariablesToForm } from './solver-variable-space'
import type { VariableRange, VariableValues } from './solver-types'

/**
 * 计算目标函数值（包含L2正则化）
 * 优化：提取公共逻辑，改进数值稳定性
 * 正则化使用归一化后的变量值，避免量级不一致导致偏差
 */
export async function evaluateObjective(
  formData: Partial<ProfitFormData>,
  values: VariableValues,
  mode: 'netProfit' | 'profitRate' | 'fundProfitRate',
  targetValue: number,
  lambda: number = 0.01, // L2正则化系数
  ranges?: Map<ReverseCalculationVariable, VariableRange> // 用于归一化
): Promise<number> {
  try {
    const updatedForm = applyVariablesToForm(formData, values)
    const result = await calculateProfit(updatedForm)

    const serviceFeeRevenue = result.clientServiceFeeRevenue ?? 0
    const reverseTargetValue = mode === 'netProfit' ? targetValue - serviceFeeRevenue : targetValue

    // 提取公共逻辑：获取目标值
    const objective = getObjectiveValue(result, mode) - reverseTargetValue

    // 防止数值溢出：检查范围
    if (!isFinite(objective)) {
      return NaN
    }

    // 加入L2正则项：对变量归一化到 [0,1] 后再平方，避免量级不一致
    // 若无 ranges 则跳过正则化（退化为纯目标函数）
    let l2Penalty = 0
    if (ranges && lambda > 0) {
      for (const [key, val] of Object.entries(values)) {
        if (val === undefined || val === null) continue
        const range = ranges.get(key as ReverseCalculationVariable)
        if (!range) continue
        const rangeSize = range.max - range.min
        if (rangeSize <= 0) continue
        const normalized = (val - range.min) / rangeSize // [0, 1]
        l2Penalty += lambda * normalized * normalized
      }
    }

    const total = objective + l2Penalty

    // 防止数值溢出
    return isFinite(total) ? total : NaN
  } catch (_error) {
    return NaN
  }
}

/**
 * 获取目标值（提取公共逻辑）
 */
export function getObjectiveValue(
  result: ProfitModelResult,
  mode: 'netProfit' | 'profitRate' | 'fundProfitRate'
): number {
  switch (mode) {
    case 'netProfit':
      return result.netProfit
    case 'profitRate':
      return result.profitRate
    case 'fundProfitRate':
      return result.fundProfitRate
    default:
      return NaN
  }
}

/**
 * 估计条件数（用于自适应L2正则化）
 * 优化：改进估计精度，使用多个点的梯度
 */
export async function estimateConditionNumber(
  formData: Partial<ProfitFormData>,
  variables: ReverseCalculationVariable[],
  currentValues: VariableValues,
  mode: 'netProfit' | 'profitRate' | 'fundProfitRate',
  targetValue: number,
  ranges: Map<ReverseCalculationVariable, VariableRange>
): Promise<number> {
  const gradients: number[] = []
  const gradientCache = new Map<string, number>()

  for (const variable of variables) {
    const grad = await computeGradient(
      formData,
      currentValues,
      variable,
      mode,
      targetValue,
      ranges,
      gradientCache
    )
    if (isFinite(grad) && grad > 0) {
      gradients.push(grad)
    }
  }

  if (gradients.length === 0) return 1

  const maxGrad = Math.max(...gradients)
  const minGrad = Math.min(...gradients)

  // 条件数 = max梯度 / min梯度，加入平滑因子防止极端值
  const conditionNumber = minGrad > 1e-10 ? maxGrad / minGrad : 100

  // 限制条件数范围，防止过度调整
  return Math.min(10000, Math.max(1, conditionNumber))
}

/**
 * 计算自适应L2正则化系数
 *
 * 根据条件数自动调整lambda，使目标函数变得强凸
 * lambda = max(0.01, 0.1 * log(conditionNumber + 1))
 */
export function computeAdaptiveLambda(conditionNumber: number): number {
  // 基础lambda
  const baseLambda = 0.01

  // 根据条件数调整
  const adaptiveLambda = 0.1 * Math.log(conditionNumber + 1)

  // 取较大值，确保强凸性
  return Math.max(baseLambda, adaptiveLambda)
}

/**
 * 计算自适应epsilon
 * 优化：根据变量范围自适应调整epsilon
 */
export function computeAdaptiveEpsilon(
  variable: ReverseCalculationVariable,
  ranges: Map<ReverseCalculationVariable, VariableRange>
): number {
  const range = ranges.get(variable)
  if (!range) return 1e-5

  const rangeSize = range.max - range.min
  // epsilon = 1e-5 * rangeSize，但不超过 1e-3
  return Math.min(1e-3, Math.max(1e-8, 1e-5 * rangeSize))
}

/**
 * 计算梯度（用于Gauss-Southwell规则）
 * 优化：自适应epsilon，支持缓存
 */
export async function computeGradient(
  formData: Partial<ProfitFormData>,
  currentValues: VariableValues,
  variable: ReverseCalculationVariable,
  mode: 'netProfit' | 'profitRate' | 'fundProfitRate',
  targetValue: number,
  ranges?: Map<ReverseCalculationVariable, VariableRange>,
  gradientCache?: Map<string, number>
): Promise<number> {
  // 检查缓存
  const cacheKey = `${variable}_${JSON.stringify(currentValues)}`
  if (gradientCache?.has(cacheKey)) {
    return gradientCache.get(cacheKey)!
  }

  // 自适应epsilon
  const epsilon = ranges ? computeAdaptiveEpsilon(variable, ranges) : 1e-5

  const testValues1 = { ...currentValues }
  const testValues2 = { ...currentValues }

  const oldValue = currentValues[variable as keyof VariableValues] ?? 0
  testValues1[variable as keyof VariableValues] = oldValue + epsilon
  testValues2[variable as keyof VariableValues] = oldValue - epsilon

  const f1 = await evaluateObjective(formData, testValues1, mode, targetValue, 0.01, ranges)
  const f2 = await evaluateObjective(formData, testValues2, mode, targetValue, 0.01, ranges)

  const gradient = Math.abs((f1 - f2) / (2 * epsilon))

  // 缓存结果
  if (gradientCache) {
    gradientCache.set(cacheKey, gradient)
  }

  return gradient
}
