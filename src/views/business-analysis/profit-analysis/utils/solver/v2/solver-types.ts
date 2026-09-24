/**
 * 多变量求解器 V3 — 内部类型定义
 *
 * 这些类型仅在求解器内部流转（变量取值、搜索范围、标准化统计、最优解候选），
 * 不对外暴露，故集中放在本模块供各阶段子模块共享。
 */

/**
 * 变量值集合
 */
export interface VariableValues {
  clientServiceFeeRate?: number
  clientWarehouseUnitPrice?: number
  clientInOutFee?: number
  clientOtherFees?: number
}

/**
 * 变量范围
 */
export interface VariableRange {
  min: number
  max: number
}

/**
 * 标准化统计信息
 */
export interface NormalizationStats {
  mean: number
  std: number
  min: number
  max: number
}

/**
 * 最优解候选
 */
export interface OptimalSolution {
  values: VariableValues
  error: number
  iterations: number
  isLocal: boolean
  dominance: number // 支配度：0-1，越接近1越优
}

/**
 * 求解器统计信息
 */
export interface _SolverStatistics {
  totalIterations: number
  convergenceHistory: number[] // 每轮的最佳误差
  normalizationStats: Map<string, NormalizationStats>
  regularizationLambda: number
  shrinkageFactor: number
  multipleOptima: OptimalSolution[]
}
