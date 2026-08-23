import type { StrategyLifecycleStatus } from '@/strategies'
import type { UnifiedTrade } from '@/types/quant-trade'
/**
 * quant-analysis 模块类型定义
 * ================================
 * 包含所有业务类型定义，供 store、composables、views 共用。
 *
 * 与 backtrader.ts 的 BacktestResult 区别：
 *   - backtrader.BacktestResult：回测引擎原始返回值（summary 字段为 string 类型）
 *   - store.BacktestResult（本接口）：持久化格式（指标为 number 类型，含 id/evaluationStatus 等元数据）
 */

// ── 基础枚举类型 ───────────────────────────────────────────────────────────

export type AssetType = 'stock' | 'futures' | 'options'
export type DataSource = 'auto' | 'xtquant' | 'akshare' | 'tushare' | 'csv'
export type XtquantStatus = 'connected' | 'disconnected' | 'checking' | 'unknown'
/** 数据源可用性状态：available/unavailable/unchecked */
export type SourceAvailability = 'available' | 'unavailable' | 'unchecked'

// ── 回测相关类型 ───────────────────────────────────────────────────────────

export interface BacktestResult {
  id: string
  strategyId?: string
  strategyVersion?: string
  strategyName: string
  strategyType: string
  strategyStatus?: StrategyLifecycleStatus
  evaluationStatus?: 'pass' | 'fail' | 'warning'
  evaluationSummary?: string
  evaluationReasons?: string[]
  assetType: AssetType
  stockCode: string
  stockName: string
  startDate: string
  endDate: string
  totalReturn: number
  annualReturn: number
  maxDrawdown: number
  sharpeRatio: number
  winRate: number
  profitLossRatio: number
  calmarRatio: number
  returns: number[]
  equityCurve: number[]
  timestamps: string[]
  createdAt: string
  note?: string
  trades?: UnifiedTrade[]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  meta?: Record<string, any>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  summary?: Record<string, any>
  alpha?: number
  beta?: number
  sortinoRatio?: number
  infoRatio?: number
  volatility?: number
  tailRatio?: number
  omegaRatio?: number
  correlation?: number
  stability?: number
  // P10: 基准对比
  benchmarkSymbol?: string
  benchmarkReturns?: number[]
  relativeReturn?: number // 超额收益 = 策略收益 - 基准收益
}

export interface BacktestTaskRecord {
  id: string
  strategyId: string
  strategyName: string
  strategyVersion?: string
  assetType: AssetType
  symbols: string[]
  dataSource: DataSource
  status: 'queued' | 'running' | 'success' | 'failed' | 'cancelled'
  progress: number
  step?: string
  message?: string
  evaluationStatus?: 'pass' | 'fail' | 'warning'
  createdAt: string
  updatedAt: string
  completedAt?: string
  errorMessage?: string
  currentSymbol?: string
  currentIndex?: number
  totalSymbols?: number
}

export interface UnifiedBacktestRecord {
  id: string
  strategyId: string
  strategyName: string
  strategyType: string
  assetType: AssetType
  stockCode: string
  stockName: string
  startDate: string
  endDate: string
  period: string
  initialCapital: number
  commission: number
  metrics: {
    totalReturn: number
    annualReturn: number
    maxDrawdown: number
    sharpeRatio: number
    sortinoRatio: number
    calmarRatio: number
    winRate: number
    profitLossRatio: number
    volatility: number
    alpha: number
    beta: number
    infoRatio: number
    skewness: number
    kurtosis: number
    var95: number
    cvar95: number
  }
  riskMetrics: {
    var95: number
    var99: number
    cvar95: number
    maxDrawdown: number
    maxDrawdownDuration: number
    volatility: number
    beta: number
    correlation: number
    tailRatio: number
    omegaRatio: number
    stability: number
    maxConsecutiveLoss: number
  }
  returns: number[]
  equityCurve: number[]
  timestamps: string[]
  dailyReturns: { date: string; ret: number; nav: number; bench_nav: number }[]
  trades: UnifiedTrade[]
  createdAt: string
  note?: string
}

// ── 因子相关类型 ───────────────────────────────────────────────────────────

export interface FactorData {
  id: string
  name: string
  description?: string
  assetType: AssetType
  symbol?: string
  period?: string
  forwardDays?: number
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  paramsSnapshot?: Record<string, any>
  linkedStrategyId?: string
  linkedStrategyName?: string
  researchConclusion?: string
  icMean: number
  icIR: number
  icStd: number
  winRate: number
  icSeries: number[]
  timestamps: string[]
  createdAt: string
  isFavorite: boolean
  isTop: boolean
  // v2.0 新增：因子评分 + 选股信号
  qualityScore?: number
  qualityGrade?: string
  topStocks?: string[]
  stockPicks?: Array<{ symbol: string; score: number; rank: number; group: string }>
}

// ── 持仓相关类型 ───────────────────────────────────────────────────────────

export interface PositionData {
  stockCode: string
  stockName: string
  volume: number
  avgCost: number
  currentPrice: number
  marketValue: number
  floatProfit: number
  profitRate: number
}

// ── 评估相关类型 ───────────────────────────────────────────────────────────

export interface EvalData {
  source: 'backtest' | 'manual'
  backtestId?: string
  returns: number[]
  timestamps: string[]
  benchmarkReturns?: number[]
}

// ── 共享回测参数 ───────────────────────────────────────────────────────────

export interface SharedBacktestParams {
  startDate: string
  endDate: string
  initialCapital: number
  commission: number
  period: string
  referencePeriod?: string
  marginRatio?: number
  contractMultiplier?: number
  optionType?: 'call' | 'put'
  expiryDate?: string
  strikePrice?: number
  riskFreeRate?: number
  commissionTemplate?: 'stock_a_share' | 'futures_value' | 'futures_fixed' | 'custom'
  stampDuty?: number
  // P10: 基准对比
  benchmarkSymbol?: string
  minCommission?: number
  futuresFeeMode?: 'value' | 'fixed'
  futuresFeePerLot?: number
  slippageMode?: 'none' | 'percent' | 'fixed'
  slippageValue?: number
  slipOpen?: boolean
  slipMatch?: boolean
  slipOut?: boolean
  slipLimit?: boolean
  liquidityLimitMode?: 'none' | 'fixed_size' | 'bar_percent' | 'bar_point_percent'
  liquidityLimitValue?: number
  liquidityMinmov?: number
  executionMode?: 'default' | 'cheat_on_open' | 'cheat_on_close'
}

// ── 从 strategies 模块 re-export ──────────────────────────────────────────

export type {
  ResearchStrategy,
  StrategyParameterField,
  StrategyLifecycleStatus,
  StrategyResearchLink,
  StrategyVersionRecord
} from '@/strategies'
