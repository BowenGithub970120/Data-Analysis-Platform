/**
 * 绩效分析 — TypeScript 类型定义
 *
 * 回测对比、因子表现、策略归因的类型体系。
 */

/** 绩效摘要指标 */
export interface PerformanceSummary {
  /** 与后端 PerfMetrics 对齐：缺列 / 未测量时为 null，禁止强转为 0（V0.2 失败显式态） */
  /** 总收益率 */
  totalReturn: number | null
  /** 年化收益率 */
  annualReturn: number | null
  /** 夏普比率 */
  sharpeRatio: number | null
  /** 最大回撤（负值） */
  maxDrawdown: number | null
  /** 胜率 */
  winRate: number | null
  /** 盈亏比 */
  profitLossRatio: number | null
  /** 总交易次数 */
  totalTrades: number
}

/** 回测对比项 */
export interface ComparisonItem {
  /** 回测任务 ID */
  id: string
  /** 回测任务名称 */
  name: string
  /** 策略名称 */
  strategyName: string
  /** 标的代码 */
  symbol: string
  /** 回测起始日期 */
  startDate: string
  /** 回测结束日期 */
  endDate: string
  /** 绩效指标 */
  metrics: PerformanceSummary
  /** 资金曲线：后端下发 number[]，历史 {date,value}[] 结构仍兼容 */
  equityCurve?: Array<{ date: string; value: number }> | number[]
}

/** 因子表现 */
export interface FactorPerformance {
  /** 因子名称 */
  factorName: string
  /** IC 均值 */
  icMean: number
  /** IC 标准差 */
  icStd: number
  /** ICIR (IC Information Ratio) */
  icir: number
  /** Rank IC 均值 */
  rankIcMean: number
  /** 累计收益率 */
  cumulativeReturn: number
  /** 分析周期 */
  period: string
}

/** 归因因子项 */
export interface AttributionFactor {
  /** 因子名称 */
  factor: string
  /** 因子暴露度 */
  exposure: number
  /** 收益贡献 (bps) */
  contribution: number
  /** t 统计量 */
  tStat: number
}

/** 策略归因结果 */
export interface AttributionResult {
  /** 策略 ID */
  strategyId: string
  /** 策略名称 */
  strategyName: string
  /** 各因子归因明细 */
  factors: AttributionFactor[]
  /** 超额收益 Alpha (bps) */
  alpha: number
  /** R² 拟合优度 */
  rSquared: number
}

/** 对比请求参数 */
export interface CompareRequest {
  backtestIds: string[]
}

/** 归因请求参数 */
export interface AttributionRequest {
  strategyId: string
  backtestId: string
}

/** API 统一响应格式 */
export interface ApiResponse<T> {
  code: number
  data: T
  message: string
}
