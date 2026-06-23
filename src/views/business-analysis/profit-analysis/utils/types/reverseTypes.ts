/**
 * 反算系统类型定义
 *
 * 统一管理所有反算相关的类型
 */

/**
 * 反算模式
 */
export type ReverseCalculationMode = 'netProfit' | 'profitRate' | 'fundProfitRate'

/**
 * 反算变量
 * - salesPrice: 销售单价（自营模式）
 * - clientServiceFeeRate: 客户服务费率（代理模式）
 * - clientWarehouseUnitPrice: 客户仓储单价（代理模式）
 * - clientInOutFee: 客户出入库费（代理模式）
 * - clientOtherFees: 客户其他费用（代理模式）
 */
export type ReverseCalculationVariable =
  | 'salesPrice'
  | 'clientServiceFeeRate'
  | 'clientWarehouseUnitPrice'
  | 'clientInOutFee'
  | 'clientOtherFees'

/**
 * 代理模式多变量反算配置
 */
export interface AgentMultiVariableConfig {
  /** 要反算的变量列表（至少选择一个） */
  variables: ReverseCalculationVariable[]

  /** 各变量的权重（用于分配目标利润） */
  weights?: {
    clientServiceFeeRate?: number // 默认 0.6 (60%)
    clientWarehouseUnitPrice?: number // 默认 0.2 (20%)
    clientInOutFee?: number // 默认 0.1 (10%)
    clientOtherFees?: number // 默认 0.1 (10%)
  }

  /** 各变量的搜索范围 */
  ranges?: {
    clientServiceFeeRate?: { min: number; max: number } // 默认 [0, 30]
    clientWarehouseUnitPrice?: { min: number; max: number } // 默认 [实际成本, 实际成本*3]
    clientInOutFee?: { min: number; max: number } // 默认 [实际成本, 实际成本*3]
    clientOtherFees?: { min: number; max: number } // 默认 [0, 100000]
  }
}

/**
 * 约束类型
 */
export type ConstraintType = 'hard' | 'soft'

/**
 * 约束状态
 */
export type ConstraintStatus = 'pass' | 'warning' | 'fail'

/**
 * 约束配置
 */
export interface ConstraintConfig {
  /** 是否启用 */
  enabled: boolean
  /** 最小值 */
  min?: number
  /** 最大值 */
  max?: number
  /** 约束类型：hard=硬约束（必须满足），soft=软约束（尽量满足） */
  type: ConstraintType
  /** 约束名称 */
  name: string
  /** 约束描述 */
  description?: string
}

/**
 * 约束检查结果
 */
export interface ConstraintCheckResult {
  /** 约束名称 */
  name: string
  /** 实际值 */
  value: number
  /** 限制值（min 或 max） */
  limit?: number
  /** 检查状态 */
  status: ConstraintStatus
  /** 提示信息 */
  message: string
  /** 约束类型 */
  type: ConstraintType
}

/**
 * 反算配置
 */
export interface ReverseCalculationConfig {
  /** 反算模式 */
  mode: ReverseCalculationMode

  /** 反算变量（单变量模式） */
  variable?: ReverseCalculationVariable

  /** 代理模式多变量反算配置 */
  agentMultiVariable?: AgentMultiVariableConfig

  /** 目标净利润（元） */
  targetNetProfit?: number

  /** 目标净利率（%） */
  targetProfitRate?: number

  /** 目标资金利润率（年化%） */
  targetFundProfitRate?: number

  /** 约束条件 */
  constraints: {
    /** 销售单价范围 */
    salesPrice?: ConstraintConfig
    /** 单吨仓储费上限（元/吨/天） */
    warehouseUnitPrice?: ConstraintConfig
    /** 单吨出入库费上限（元/吨） */
    inOutFee?: ConstraintConfig
    /** 单吨其他费用上限（元/吨） */
    otherFeesPerTon?: ConstraintConfig
    /** 汇率优惠幅度上限（元） */
    exchangeRateSpread?: ConstraintConfig
    /** 客户服务费率范围（%） */
    clientServiceFeeRate?: ConstraintConfig
    /** 客户仓储单价范围（元/吨/天） */
    clientWarehouseUnitPrice?: ConstraintConfig
    /** 客户出入库费范围（元/吨） */
    clientInOutFee?: ConstraintConfig
    /** 客户其他费用范围（元） */
    clientOtherFees?: ConstraintConfig
    /** 单吨利润范围（元/吨） */
    profitPerTon?: ConstraintConfig
    /** 总收益范围（元） */
    totalRevenue?: ConstraintConfig
    /** 汇率优惠收益范围（元） */
    exchangeRateBenefit?: ConstraintConfig
    /** 其他费用收益范围（元） */
    otherFeesRevenue?: ConstraintConfig
    /** 仓储费用收益范围（元） */
    warehouseFeesRevenue?: ConstraintConfig
  }

  /** 求解器配置 */
  solverConfig?: {
    /** 最大迭代次数（默认100） */
    maxIterations?: number
    /** 目标函数收敛误差（默认1e-6） */
    tolerance?: number
    /** 价格精度（默认1e-6） */
    pricePrecision?: number
    /** 价格搜索下限 */
    priceMin?: number
    /** 价格搜索上限 */
    priceMax?: number
  }
}

/**
 * 求解状态
 */
export type SolverStatus =
  | 'SUCCESS' // 成功找到满足条件的价格
  | 'NO_SOLUTION' // 目标值在当前价格区间内不可实现
  | 'MAX_ITERATION_REACHED' // 达到最大迭代次数但未收敛
  | 'NUMERIC_UNSTABLE' // 数值计算异常（NaN、Infinity等）

/**
 * 最优解候选
 */
export interface OptimalSolutionCandidate {
  /** 变量值 */
  values: {
    clientServiceFeeRate?: number
    clientWarehouseUnitPrice?: number
    clientInOutFee?: number
    clientOtherFees?: number
  }

  /** 目标函数误差 */
  error: number

  /** 支配度（0-1，越接近1越优） */
  dominance: number

  /** 验证结果 */
  verification?: {
    netProfit: number
    profitRate: number
    fundProfitRate: number
    profitPerTon: number
    salesRevenueExVAT: number
    totalCost: number
    clientServiceFeeRevenue?: number
    exchangeRateBenefit?: number
    otherFeesRevenue?: number
    warehouseFeesRevenue?: number
    totalRevenue?: number
  }
}

/**
 * 反算结果
 */
export interface ReverseCalculationResult {
  /** 求解状态 */
  status: SolverStatus

  /** 是否成功（兼容旧版本） */
  success: boolean

  /** 结果信息 */
  message: string

  /** 反算得到的销售单价（含税，元/吨） */
  calculatedSalesPrice?: number

  /** 反算得到的销售单价（不含税，元/吨） */
  calculatedSalesPriceExcludingVAT?: number

  /** 反算得到的客户服务费率（%） */
  calculatedClientServiceFeeRate?: number

  /** 反算得到的客户仓储单价（元/吨/天） */
  calculatedClientWarehouseUnitPrice?: number

  /** 反算得到的客户出入库费（元/吨） */
  calculatedClientInOutFee?: number

  /** 反算得到的客户其他费用（元） */
  calculatedClientOtherFees?: number

  /** 验证结果（使用反算价格重新计算的指标） */
  verification: {
    /** 净利润（元） */
    netProfit: number
    /** 净利率（%） */
    profitRate: number
    /** 资金利润率（年化%） */
    fundProfitRate: number
    /** 单吨利润（元/吨） */
    profitPerTon: number
    /** 销售收入（不含税，元） */
    salesRevenueExVAT: number
    /** 总成本（元） */
    totalCost: number
    /** 客户服务费收益（元） */
    clientServiceFeeRevenue?: number
    /** 汇率优惠收益（元） */
    exchangeRateBenefit?: number
    /** 其他费用收益（元） */
    otherFeesRevenue?: number
    /** 仓储费用收益（元） */
    warehouseFeesRevenue?: number
    /** 总收益（元） */
    totalRevenue?: number
  }

  /** 约束检查结果 */
  constraintChecks: ConstraintCheckResult[]

  /** 求解器分阶段耗时（毫秒） */
  phaseTimings?: {
    setup?: number
    search?: number
    verification?: number
    constraints?: number
    mainOptimization?: number
    multipleOptima?: number
    total?: number
  }

  /** 求解器信息（调试用） */
  solverInfo?: {
    /** 迭代次数 */
    iterations: number
    /** 收敛误差（目标函数值） */
    convergenceError: number
    /** 价格精度（价格误差） */
    pricePrecision: number
    /** 求解耗时（毫秒） */
    elapsedTime: number
    /** 初始价格区间 */
    initialRange: [number, number]
    /** 最终价格区间 */
    finalRange: [number, number]
  }

  /** 多个最优解候选（V2增强版） */
  multipleOptima?: OptimalSolutionCandidate[]

  /** 收敛历史（每轮的最佳误差） */
  convergenceHistory?: number[]

  /** 求解器诊断信息（V3增强版） */
  solverDiagnostics?: {
    /** 条件数估计 */
    conditionNumber: number
    /** 自适应L2正则化系数 */
    adaptiveLambda: number
    /** 检测到的最优解个数 */
    numOptimalSolutions: number
  }
}

/**
 * 敏感性分析配置
 */
export interface SensitivityAnalysisConfig {
  /** 分析变量 */
  variable: 'salesPrice' | 'clientServiceFeeRate' | 'fundAssessmentRate'

  /** 变量范围 */
  range: {
    min: number
    max: number
    step: number
  }

  /** 输出指标 */
  metrics: Array<'netProfit' | 'profitRate' | 'fundProfitRate'>
}

/**
 * 敏感性分析结果
 */
export interface SensitivityAnalysisResult {
  /** 变量名称 */
  variable: string

  /** 数据点 */
  dataPoints: Array<{
    /** 变量值 */
    x: number
    /** 净利润 */
    netProfit?: number
    /** 净利率 */
    profitRate?: number
    /** 资金利润率 */
    fundProfitRate?: number
  }>

  /** 当前值（用户输入的值） */
  currentValue: number

  /** 当前值对应的指标 */
  currentMetrics: {
    netProfit: number
    profitRate: number
    fundProfitRate: number
  }
}
