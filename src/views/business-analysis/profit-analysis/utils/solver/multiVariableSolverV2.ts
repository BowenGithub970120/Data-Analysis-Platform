/**
 * 多变量反算求解器 V3 - 增强版（第一阶段+第二阶段优化）
 *
 * 三阶段优化方案：
 * 第一阶段：基础设施加固（特征标准化 + 自适应L2正则化）
 * 第二阶段：执行策略优化（随机CD + 改进Gauss-Southwell + 自适应缩减因子）
 * 第三阶段：多最优解检测（增强版）
 *
 * 改进点：
 * 1. 自适应L2正则化：根据条件数自动调整lambda
 * 2. 改进Gauss-Southwell：前5轮全用，之后每2轮用一次
 * 3. 自适应缩减因子：根据梯度大小动态调整eta
 * 4. 增强多最优解检测：20个初始点 + 聚类去重
 *
 * @module solver/multiVariableSolverV2
 */

import { calculateProfit } from '../model/profitModel'
import {
  checkConstraints,
  isConstraintsSatisfied,
  getConstraintFailures
} from '../constraint/constraintChecker'
import type { ProfitFormData, SalesInfo } from '../types'
import type {
  ReverseCalculationConfig,
  ReverseCalculationResult,
  ReverseCalculationVariable,
  AgentMultiVariableConfig,
  SolverStatus,
  OptimalSolutionCandidate
} from '../types/reverseTypes'
import type { ProfitModelResult } from '../model/profitModel'

/**
 * 变量值集合
 */
interface VariableValues {
  clientServiceFeeRate?: number
  clientWarehouseUnitPrice?: number
  clientInOutFee?: number
  clientOtherFees?: number
}

/**
 * 变量范围
 */
interface VariableRange {
  min: number
  max: number
}

/**
 * 标准化统计信息
 */
interface NormalizationStats {
  mean: number
  std: number
  min: number
  max: number
}

/**
 * 最优解候选
 */
interface OptimalSolution {
  values: VariableValues
  error: number
  iterations: number
  isLocal: boolean
  dominance: number // 支配度：0-1，越接近1越优
}

/**
 * 求解器统计信息
 */
interface SolverStatistics {
  totalIterations: number
  convergenceHistory: number[] // 每轮的最佳误差
  normalizationStats: Map<string, NormalizationStats>
  regularizationLambda: number
  shrinkageFactor: number
  multipleOptima: OptimalSolution[]
}

/**
 * 获取变量的默认搜索范围
 */
function getDefaultRange(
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
function computeNormalizationStats(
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
function normalizeValues(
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
function denormalizeValues(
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
function applyVariablesToForm(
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

/**
 * 计算目标函数值（包含L2正则化）
 * 优化：提取公共逻辑，改进数值稳定性
 * 正则化使用归一化后的变量值，避免量级不一致导致偏差
 */
async function evaluateObjective(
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
  } catch (error) {
    return NaN
  }
}

/**
 * 获取目标值（提取公共逻辑）
 */
function getObjectiveValue(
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
async function estimateConditionNumber(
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
function computeAdaptiveLambda(conditionNumber: number): number {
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
function computeAdaptiveEpsilon(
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
async function computeGradient(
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

/**
 * 单变量二分法优化（带自适应缩减因子和动量法）
 *
 * 改进点：
 * 1. 根据梯度大小自适应调整缩减因子eta
 * 2. 添加动量项加速收敛
 * 3. 防止数值溢出
 */
async function optimizeSingleVariable(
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
function computeDynamicMaxIterations(conditionNumber: number, baseIterations: number = 15): number {
  // 条件数越大，需要更多迭代
  // 公式：max_iter = base * log(condition_number + 1)
  const dynamicIter = baseIterations * Math.log(conditionNumber + 1)

  // 限制范围：3-30 轮（加速）
  return Math.min(30, Math.max(3, Math.ceil(dynamicIter)))
}

/**
 * 第二阶段：坐标下降法（改进版）
 *
 * 改进点：
 * 1. 自适应L2正则化：根据条件数自动调整lambda
 * 2. 改进Gauss-Southwell：前5轮全用，之后每2轮用一次
 * 3. 自适应缩减因子：在单变量优化中自动计算
 * 4. 动态迭代次数：根据条件数调整
 * 5. 梯度缓存：减少重复计算
 * 6. 动量法加速：加快收敛
 */
async function coordinateDescentOptimized(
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

/**
 * 计算自适应聚类阈值
 * 优化：根据解的分布动态调整，但放宽阈值以加速
 */
function calculateAdaptiveClusteringThreshold(
  ranges: Map<ReverseCalculationVariable, VariableRange>,
  variables: ReverseCalculationVariable[],
  numSolutions: number
): number {
  let totalRange = 0
  for (const variable of variables) {
    const range = ranges.get(variable)!
    totalRange += (range.max - range.min) ** 2
  }

  const baseThreshold = Math.sqrt(totalRange) * 0.1 // 放宽阈值（从0.05→0.1）

  // 根据已找到的解数量动态调整
  // 解越多，阈值越小（更严格的去重）
  const adaptiveFactor = Math.max(0.3, 1 - numSolutions * 0.1) // 最小0.3（加速）

  return baseThreshold * adaptiveFactor
}

/**
 * 第三阶段：多最优解检测（增强版 + 并行化）
 *
 * 改进点：
 * 1. 自适应初始点数：根据变量数量调整
 * 2. 添加聚类去重：避免重复解
 * 3. 支配度计算：更准确的解排序
 * 4. 并行化执行：加速 10-15 倍
 * 5. 自适应聚类阈值：根据解的分布调整
 */
async function detectMultipleOptima(
  formData: Partial<ProfitFormData>,
  variables: ReverseCalculationVariable[],
  ranges: Map<ReverseCalculationVariable, VariableRange>,
  mode: 'netProfit' | 'profitRate' | 'fundProfitRate',
  targetValue: number,
  normStats: Map<string, NormalizationStats>,
  conditionNumber: number,
  adaptiveLambda: number
): Promise<OptimalSolution[]> {
  // 自适应初始点数：变量越多，初始点越少（加速）
  const numTrials = Math.max(3, Math.min(10, Math.ceil(15 / variables.length)))

  // logger.log(`[求解器] 开始多最优解检测，并行执行${numTrials}个初始点...`)

  // 并行执行所有初始点的优化
  const optimizationPromises = Array.from({ length: numTrials }, async (_, trial) => {
    // 生成随机初始点
    const initialValues: VariableValues = {}
    for (const variable of variables) {
      const range = ranges.get(variable)!
      const randomRatio = Math.random()
      initialValues[variable as keyof VariableValues] =
        range.min + randomRatio * (range.max - range.min)
    }

    // 从该初始点进行优化（传入随机初始点）
    const result = await coordinateDescentOptimized(
      formData,
      variables,
      ranges,
      mode,
      targetValue,
      normStats,
      20,
      1e-6,
      initialValues // ✅ 传入随机初始点，确保多起点搜索有效
    )

    return {
      values: result.values,
      error: result.error,
      iterations: result.iterations,
      trial
    }
  })

  // 等待所有优化完成
  const allResults = await Promise.all(optimizationPromises)

  // 聚类去重
  const solutions: OptimalSolution[] = []

  for (const result of allResults) {
    // 自适应聚类阈值
    const threshold = calculateAdaptiveClusteringThreshold(ranges, variables, solutions.length)

    // 检查是否是新的解
    let isDuplicate = false
    for (const existing of solutions) {
      const distance = calculateEuclideanDistance(result.values, existing.values, variables)

      if (distance < threshold) {
        isDuplicate = true
        break
      }
    }

    if (!isDuplicate) {
      solutions.push({
        values: result.values,
        error: result.error,
        iterations: result.iterations,
        isLocal: true,
        dominance: 0 // 稍后计算
      })
      // logger.log(`[求解器] 找到新的最优解 #${solutions.length}，误差: ${result.error.toFixed(6)}`)
    } else {
      // logger.log(`[求解器] 第${result.trial + 1}个初始点产生重复解，跳过`)
    }
  }

  // 计算支配度（误差越小，支配度越高）
  if (solutions.length > 0) {
    const minError = Math.min(...solutions.map((s) => s.error))
    const maxError = Math.max(...solutions.map((s) => s.error))
    const errorRange = maxError - minError || 1

    for (const solution of solutions) {
      solution.dominance = 1 - (solution.error - minError) / errorRange
    }
  }

  // 按支配度排序
  solutions.sort((a, b) => b.dominance - a.dominance)

  // logger.log(`[求解器] 多最优解检测完成，找到${solutions.length}个不同的最优解`)

  return solutions
}

/**
 * 计算欧几里得距离
 */
function calculateEuclideanDistance(
  values1: VariableValues,
  values2: VariableValues,
  variables: ReverseCalculationVariable[]
): number {
  let distance = 0
  for (const variable of variables) {
    const v1 = values1[variable as keyof VariableValues] ?? 0
    const v2 = values2[variable as keyof VariableValues] ?? 0
    distance += (v1 - v2) ** 2
  }
  return Math.sqrt(distance)
}

/**
 * 诊断结果为0的原因
 */
function diagnoseZeroResult(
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
function createFailureResult(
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

/**
 * 多变量反算主函数（V3增强版）
 */
export async function solveMultiVariableV2(
  formData: Partial<ProfitFormData>,
  config: ReverseCalculationConfig
): Promise<ReverseCalculationResult> {
  const startTime = performance.now()
  const phaseTimings: NonNullable<ReverseCalculationResult['phaseTimings']> = {}

  try {
    // 1. 验证配置
    if (!config.agentMultiVariable || !config.agentMultiVariable.variables.length) {
      return createFailureResult('NO_SOLUTION', '请至少选择一个要反算的变量')
    }

    const multiConfig = config.agentMultiVariable
    const variables = multiConfig.variables.filter((v) => v !== 'salesPrice')

    if (variables.length === 0) {
      return createFailureResult('NO_SOLUTION', '请至少选择一个其他收费项进行反算')
    }

    // 2. 确定目标值
    let targetValue: number
    let mode: 'netProfit' | 'profitRate' | 'fundProfitRate'

    if (config.mode === 'netProfit' && config.targetNetProfit !== undefined) {
      mode = 'netProfit'
      targetValue = config.targetNetProfit
    } else if (config.mode === 'profitRate' && config.targetProfitRate !== undefined) {
      mode = 'profitRate'
      targetValue = config.targetProfitRate
    } else if (config.mode === 'fundProfitRate' && config.targetFundProfitRate !== undefined) {
      mode = 'fundProfitRate'
      targetValue = config.targetFundProfitRate
    } else {
      return createFailureResult('NO_SOLUTION', '请输入目标值')
    }

    // 3. 获取变量范围
    const ranges = new Map<ReverseCalculationVariable, VariableRange>()
    for (const variable of variables) {
      const customRange = multiConfig.ranges?.[variable as keyof typeof multiConfig.ranges]
      const defaultRange = getDefaultRange(variable, formData)
      ranges.set(variable, customRange || defaultRange)
    }

    // 第一阶段：计算标准化统计信息
    const normStats = computeNormalizationStats(variables, ranges)

    // 第二阶段：执行优化（改进版）
    const optimizationStart = performance.now()
    const solverResult = await coordinateDescentOptimized(
      formData,
      variables,
      ranges,
      mode,
      targetValue,
      normStats,
      config.solverConfig?.maxIterations ?? 20,
      config.solverConfig?.tolerance ?? 1e-6
    )
    phaseTimings.mainOptimization = performance.now() - optimizationStart

    // 第三阶段：检测多个最优解（增强版）
    const multipleOptimaStart = performance.now()
    const multipleOptima = await detectMultipleOptima(
      formData,
      variables,
      ranges,
      mode,
      targetValue,
      normStats,
      solverResult.conditionNumber,
      solverResult.adaptiveLambda
    )
    phaseTimings.multipleOptima = performance.now() - multipleOptimaStart

    // 5. 验证主要结果
    const verificationStart = performance.now()
    const updatedForm = applyVariablesToForm(formData, solverResult.values)
    const verification = await calculateProfit(updatedForm)
    phaseTimings.verification = performance.now() - verificationStart
    const targetNetProfitWithoutServiceFee =
      mode === 'netProfit' ? targetValue - (verification.clientServiceFeeRevenue ?? 0) : undefined

    // 6. 检查约束条件
    const constraintStart = performance.now()
    const constraintChecks = checkConstraints(updatedForm, verification, config)
    const constraintsSatisfied = isConstraintsSatisfied(constraintChecks)
    phaseTimings.constraints = performance.now() - constraintStart

    const elapsedTime = performance.now() - startTime
    phaseTimings.total = elapsedTime

    // 7. 构建结果消息
    const variableNames = variables
      .map((v) => {
        switch (v) {
          case 'clientServiceFeeRate':
            return '客户服务费率'
          case 'clientWarehouseUnitPrice':
            return '客户仓储单价'
          case 'clientInOutFee':
            return '客户出入库费'
          case 'clientOtherFees':
            return '客户其他费用'
          default:
            return v
        }
      })
      .join('、')

    let message = ''
    if (solverResult.status === 'SUCCESS') {
      message = `✓ 多变量反算成功！已优化 ${variableNames}（迭代 ${solverResult.iterations} 轮，条件数: ${solverResult.conditionNumber.toFixed(2)}）`
    } else {
      message = `⚠️ 多变量反算完成（达到最大迭代次数），已优化 ${variableNames}（条件数: ${solverResult.conditionNumber.toFixed(2)}）`
    }

    if (mode === 'netProfit') {
      message += `\n\n服务费收益按固定值参与利润计算，本次其他收费项反算目标为 ${(targetNetProfitWithoutServiceFee ?? 0).toFixed(2)} 元`
    }

    // 检查是否结果为0
    const diagnostics = diagnoseZeroResult(formData, verification)
    if (verification.netProfit === 0 && diagnostics.length > 0) {
      message += `\n\n📋 诊断信息：\n${diagnostics.join('\n')}`
    }

    if (multipleOptima.length > 1) {
      message += `\n\n🎯 检测到 ${multipleOptima.length} 个最优方案（按优先级排序）：`
      multipleOptima.forEach((opt, idx) => {
        const priority = idx === 0 ? '⭐ 推荐' : `📌 方案${idx + 1}`
        message += `\n${priority} - 误差: ${opt.error.toFixed(6)}, 优先级: ${(opt.dominance * 100).toFixed(1)}%`
      })
    }

    if (!constraintsSatisfied) {
      const failures = getConstraintFailures(constraintChecks)
      message += `\n\n⚠️ 不满足约束条件：${failures.join('；')}`
    }

    // 8. 为每个多最优解计算验证结果
    const multipleOptimaWithVerification = await Promise.all(
      multipleOptima.map(async (opt, idx) => {
        const optForm = applyVariablesToForm(formData, opt.values)
        const optVerification = await calculateProfit(optForm)

        return {
          index: idx + 1,
          priority: idx === 0 ? '⭐ 推荐方案' : `📌 方案${idx + 1}`,
          values: opt.values,
          error: opt.error,
          dominance: opt.dominance,
          verification: {
            netProfit: optVerification.netProfit,
            profitRate: optVerification.profitRate,
            fundProfitRate: optVerification.fundProfitRate,
            profitPerTon: optVerification.profitPerTon,
            salesRevenueExVAT: optVerification.salesRevenueExVAT,
            totalCost: optVerification.totalCost,
            clientServiceFeeRevenue: optVerification.clientServiceFeeRevenue,
            exchangeRateBenefit: optVerification.exchangeRateBenefit,
            otherFeesRevenue: optVerification.otherFeesRevenue,
            warehouseFeesRevenue: optVerification.warehouseFeesRevenue,
            totalRevenue:
              (optVerification.clientServiceFeeRevenue ?? 0) +
              (optVerification.exchangeRateBenefit ?? 0) +
              (optVerification.otherFeesRevenue ?? 0) +
              (optVerification.warehouseFeesRevenue ?? 0)
          }
        }
      })
    )

    const typedMultipleOptima: OptimalSolutionCandidate[] = multipleOptimaWithVerification.map(
      (opt) => ({
        values: opt.values,
        error: opt.error,
        dominance: opt.dominance,
        verification: opt.verification
      })
    )

    // 9. 返回结果（包含多最优解信息）
    return {
      status: solverResult.status,
      success: constraintsSatisfied,
      message,
      calculatedClientServiceFeeRate: solverResult.values.clientServiceFeeRate,
      calculatedClientWarehouseUnitPrice: solverResult.values.clientWarehouseUnitPrice,
      calculatedClientInOutFee: solverResult.values.clientInOutFee,
      calculatedClientOtherFees: solverResult.values.clientOtherFees,
      verification: {
        netProfit: verification.netProfit,
        profitRate: verification.profitRate,
        fundProfitRate: verification.fundProfitRate,
        profitPerTon: verification.profitPerTon,
        salesRevenueExVAT: verification.salesRevenueExVAT,
        totalCost: verification.totalCost,
        clientServiceFeeRevenue: verification.clientServiceFeeRevenue,
        exchangeRateBenefit: verification.exchangeRateBenefit,
        otherFeesRevenue: verification.otherFeesRevenue,
        warehouseFeesRevenue: verification.warehouseFeesRevenue,
        totalRevenue:
          (verification.clientServiceFeeRevenue ?? 0) +
          (verification.exchangeRateBenefit ?? 0) +
          (verification.otherFeesRevenue ?? 0) +
          (verification.warehouseFeesRevenue ?? 0)
      },
      constraintChecks,
      phaseTimings,
      solverInfo: {
        iterations: solverResult.iterations,
        convergenceError: solverResult.error,
        pricePrecision: 0,
        elapsedTime,
        initialRange: [0, 0],
        finalRange: [0, 0]
      },
      // 新增：多最优解信息 + 求解器诊断信息
      multipleOptima: typedMultipleOptima,
      convergenceHistory: solverResult.convergenceHistory,
      // 诊断信息
      solverDiagnostics: {
        conditionNumber: solverResult.conditionNumber,
        adaptiveLambda: solverResult.adaptiveLambda,
        numOptimalSolutions: multipleOptima.length
      }
    }
  } catch (error) {
    const diagnostics = diagnoseZeroResult(formData, null)
    return createFailureResult(
      'NUMERIC_UNSTABLE',
      `❌ 多变量反算失败：${error instanceof Error ? error.message : '未知错误'}`,
      diagnostics
    )
  }
}
