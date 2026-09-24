/**
 * 多变量求解器 V3 — 坐标下降迭代
 *
 * 改进点：
 * 1. 自适应L2正则化：根据条件数自动调整lambda
 * 2. 改进Gauss-Southwell：前3轮全用，之后每3轮用一次
 * 3. 自适应缩减因子：在单变量优化中自动计算
 * 4. 动态迭代次数：根据条件数调整
 * 5. 梯度缓存：减少重复计算
 * 6. 动量法加速：加快收敛
 */
import type { ProfitFormData } from '../../types'
import type { ReverseCalculationVariable, SolverStatus } from '../../types/reverseTypes'
import {
  computeGradient,
  estimateConditionNumber,
  computeAdaptiveLambda,
  evaluateObjective
} from './solver-objective'
import type { NormalizationStats, VariableRange, VariableValues } from './solver-types'

/**
 * 单变量二分法优化（带自适应缩减因子和动量法）
 *
 * 改进点：
 * 1. 根据梯度大小自适应调整缩减因子eta
 * 2. 添加动量项加速收敛
 * 3. 防止数值溢出
 */
export async function optimizeSingleVariable(
  formData: Partial<ProfitFormData>,
  currentValues: VariableValues,
  variable: ReverseCalculationVariable,
  range: VariableRange,
  mode: 'netProfit' | 'profitRate' | 'fundProfitRate',
  targetValue: number,
  ranges: Map<ReverseCalculationVariable, VariableRange>,
  maxIterations: number = 30, // 减少从50→30
  tolerance: number = 1e-6,
  momentum: number = 0.5,
  prevValue?: number
): Promise<{ value: number; error: number; iterations: number; gradient: number }> {
  let left = range.min
  let right = range.max
  let iterations = 0

  const objectiveFunction = async (value: number): Promise<number> => {
    const testValues = { ...currentValues, [variable]: value }
    return await evaluateObjective(formData, testValues, mode, targetValue, 0.01, ranges)
  }

  const fLeft = await objectiveFunction(left)
  const fRight = await objectiveFunction(right)

  if (!isFinite(fLeft) || !isFinite(fRight)) {
    return { value: (left + right) / 2, error: Infinity, iterations: 0, gradient: 0 }
  }

  if (fLeft * fRight > 0) {
    const value = Math.abs(fLeft) < Math.abs(fRight) ? left : right
    const error = Math.min(Math.abs(fLeft), Math.abs(fRight))
    return { value, error, iterations: 0, gradient: 0 }
  }

  // 缓存左端点函数值，避免每轮重复计算
  let fLeftCached = fLeft

  // 二分法找到最优值
  let optimalValue = (left + right) / 2
  while (iterations < maxIterations) {
    iterations++

    const mid = (left + right) / 2
    const fMid = await objectiveFunction(mid)

    if (!isFinite(fMid)) {
      return { value: mid, error: Infinity, iterations, gradient: 0 }
    }

    // 目标函数值满足容差，或区间相对精度达到浮点极限
    const initialWidth = range.max - range.min
    const relPrecision = initialWidth > 0 ? (right - left) / initialWidth : right - left
    if (Math.abs(fMid) < tolerance || relPrecision < 1e-10) {
      optimalValue = mid
      break
    }

    // 复用缓存的左端点函数值，无需重新计算
    if (fLeftCached * fMid < 0) {
      right = mid
      // left 不变，fLeftCached 不变
    } else {
      left = mid
      fLeftCached = fMid // 新左端点函数值就是刚算的 fMid
    }

    optimalValue = mid
  }

  // 计算梯度用于自适应缩减因子
  const gradientCache = new Map<string, number>()
  const gradient = await computeGradient(
    formData,
    currentValues,
    variable,
    mode,
    targetValue,
    ranges,
    gradientCache
  )

  // 自适应缩减因子：梯度越大，步长越保守
  const eta = Math.min(0.8, 0.1 / (1 + Math.abs(gradient)))

  // 应用缩减因子：w_new = w_old + η * (w_optimal - w_old)
  const oldValue = currentValues[variable as keyof VariableValues] ?? 0
  let newValue = oldValue + eta * (optimalValue - oldValue)

  // 添加动量项加速收敛
  if (prevValue !== undefined && momentum > 0) {
    const momentumTerm = momentum * (oldValue - prevValue)
    newValue = newValue + momentumTerm * 0.1 // 动量权重较小
  }

  // 确保在范围内
  const clampedValue = Math.max(range.min, Math.min(range.max, newValue))

  const testValues = { ...currentValues, [variable]: clampedValue }
  const error = Math.abs(
    await evaluateObjective(formData, testValues, mode, targetValue, 0.01, ranges)
  )

  return {
    value: clampedValue,
    error,
    iterations,
    gradient
  }
}

/**
 * 计算动态最大迭代次数
 * 优化：根据条件数动态调整，但限制上限以加速
 */
export function computeDynamicMaxIterations(
  conditionNumber: number,
  baseIterations: number = 15
): number {
  // 条件数越大，需要更多迭代
  // 公式：max_iter = base * log(condition_number + 1)
  const dynamicIter = baseIterations * Math.log(conditionNumber + 1)

  // 限制范围：3-30 轮（加速）
  return Math.min(30, Math.max(3, Math.ceil(dynamicIter)))
}

/**
 * 第二阶段：坐标下降法（改进版）
 */
export async function coordinateDescentOptimized(
  formData: Partial<ProfitFormData>,
  variables: ReverseCalculationVariable[],
  ranges: Map<ReverseCalculationVariable, VariableRange>,
  mode: 'netProfit' | 'profitRate' | 'fundProfitRate',
  targetValue: number,
  normStats: Map<string, NormalizationStats>,
  maxOuterIterations: number = 20,
  tolerance: number = 1e-6,
  initialValues?: VariableValues // 新增：支持传入初始点
): Promise<{
  values: VariableValues
  error: number
  iterations: number
  status: SolverStatus
  convergenceHistory: number[]
  conditionNumber: number
  adaptiveLambda: number
}> {
  // 初始化：优先使用传入的初始点，否则使用区间中点
  const currentValues: VariableValues = {}
  const prevValues: Map<ReverseCalculationVariable, number> = new Map()

  for (const variable of variables) {
    const range = ranges.get(variable)!
    // 如果提供了初始点且在范围内，使用初始点；否则使用中点
    const providedValue = initialValues?.[variable as keyof VariableValues]
    const value =
      providedValue !== undefined && providedValue >= range.min && providedValue <= range.max
        ? providedValue
        : (range.min + range.max) / 2
    currentValues[variable as keyof VariableValues] = value
    prevValues.set(variable, value)
  }

  let outerIterations = 0
  let bestError = Infinity
  let bestValues = { ...currentValues }
  const convergenceHistory: number[] = []

  // 第一阶段：估计条件数并计算自适应lambda
  const conditionNumber = await estimateConditionNumber(
    formData,
    variables,
    currentValues,
    mode,
    targetValue,
    ranges
  )
  const adaptiveLambda = computeAdaptiveLambda(conditionNumber)

  // 动态计算最大迭代次数
  const dynamicMaxIterations = computeDynamicMaxIterations(conditionNumber, maxOuterIterations)

  const gradientCache = new Map<string, number>()
  let lastGradients: Map<ReverseCalculationVariable, number> | null = null

  while (outerIterations < dynamicMaxIterations) {
    outerIterations++
    let improved = false

    // 选择更新顺序（改进的Gauss-Southwell策略）
    let updateOrder: ReverseCalculationVariable[]

    if (outerIterations <= 3) {
      // 前3轮：总是用Gauss-Southwell规则
      const gradients = new Map<ReverseCalculationVariable, number>()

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
        gradients.set(variable, grad)
      }

      lastGradients = gradients

      // 按梯度降序排列（梯度最大的维度优先更新）
      updateOrder = [...variables].sort((a, b) => {
        return (gradients.get(b) ?? 0) - (gradients.get(a) ?? 0)
      })

      // logger.log(`[求解器] 第${outerIterations}轮: 使用Gauss-Southwell规则`)
    } else if (outerIterations % 3 === 0 && lastGradients) {
      // 之后每3轮用一次Gauss-Southwell（减少梯度计算）
      const gradients = new Map<ReverseCalculationVariable, number>()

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
        gradients.set(variable, grad)
      }

      lastGradients = gradients

      updateOrder = [...variables].sort((a, b) => {
        return (gradients.get(b) ?? 0) - (gradients.get(a) ?? 0)
      })

      // logger.log(`[求解器] 第${outerIterations}轮: 使用Gauss-Southwell规则`)
    } else {
      // 其他轮用随机顺序（跳过梯度计算）
      updateOrder = [...variables].sort(() => Math.random() - 0.5)
    }

    // 更新每个变量
    for (const variable of updateOrder) {
      const range = ranges.get(variable)!
      const prevValue = prevValues.get(variable)

      const result = await optimizeSingleVariable(
        formData,
        currentValues,
        variable,
        range,
        mode,
        targetValue,
        ranges,
        20,
        tolerance,
        0.5, // momentum
        prevValue
      )

      // 保存前一个值用于动量计算
      prevValues.set(variable, currentValues[variable as keyof VariableValues] ?? 0)
      currentValues[variable as keyof VariableValues] = result.value

      if (result.error < bestError) {
        bestError = result.error
        bestValues = { ...currentValues }
        improved = true
      }
    }

    convergenceHistory.push(bestError)

    // 检查收敛（更宽松的条件以加速）
    if (bestError < tolerance * 10) {
      // 容差放宽10倍
      // logger.log(`[求解器] 收敛成功！误差: ${bestError.toFixed(6)}`)
      return {
        values: bestValues,
        error: bestError,
        iterations: outerIterations,
        status: 'SUCCESS',
        convergenceHistory,
        conditionNumber,
        adaptiveLambda
      }
    }

    // 如果本轮没有改进，提前退出（更激进）
    if (!improved && outerIterations > 3) {
      // logger.log(`[求解器] 第${outerIterations}轮无改进，提前退出`)
      break
    }
  }

  const status: SolverStatus = bestError < tolerance * 100 ? 'SUCCESS' : 'MAX_ITERATION_REACHED'
  // logger.log(`[求解器] 达到最大迭代次数，最终误差: ${bestError.toFixed(6)}`)

  return {
    values: bestValues,
    error: bestError,
    iterations: outerIterations,
    status,
    convergenceHistory,
    conditionNumber,
    adaptiveLambda
  }
}
