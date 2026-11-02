export type StrategyAssetType = '股票' | '期货' | '期权'
export type StrategyLifecycleStatus =
  | 'draft'
  | 'ready_for_backtest'
  | 'backtesting'
  | 'backtest_passed'
  | 'backtest_failed'

export interface StrategyParameterField {
  key: string
  label: string
  type: 'number' | 'integer' | 'boolean' | 'select' | 'text'
  defaultValue: string | number | boolean
  min?: number
  max?: number
  step?: number
  options?: Array<{ label: string; value: string | number | boolean }>
  placeholder?: string
  required?: boolean
  description?: string
}

export type StrategyRuntimeType =
  | 'standard'
  | 'signal_adapter'
  | 'demo_strategy'
  | 'single_feed_multi_period'

export type StrategyAssetScope = 'general' | 'stock' | 'bond' | 'futures' | 'crypto'

export interface StrategyLibraryMeta {
  runtimeType?: StrategyRuntimeType
  assetScope?: StrategyAssetScope
  requiresSpecialData?: boolean
  source?: 'library' | 'research'
  readme?: string
  originStrategyId?: string
  originLibraryId?: string
  sourceLabel?: string
}

export interface StrategyAdvancedConfig {
  useMultiTimeframe?: boolean
  referencePeriod?: string
}

export interface StrategyResearchLink {
  factorId: string
  factorName: string
  note?: string
  createdAt: string
}

export interface StrategyVersionRecord {
  /** 后端 quant_strategy_versions 表的 UUID 主键，用于 API 精确匹配 */
  id?: string
  version: string
  date: string
  score?: number
  evaluation?: 'pass' | 'fail' | 'warning'
  summary?: string
  snapshot?: Partial<ResearchStrategy>
}

export interface ResearchStrategy extends StrategyLibraryMeta {
  id: string
  name: string
  category: string
  assetType: StrategyAssetType
  version: string
  summary: string
  params: StrategyParameterField[]
  code: string
  updatedAt: string
  tags?: string[]
  note?: string
  advancedConfig?: StrategyAdvancedConfig
  status?: StrategyLifecycleStatus
  templateSource?: string
  latestBacktestId?: string
  latestBacktestScore?: number
  /** API 评分等级 A/B/C/D/E，由 /api/scoring/evaluate 返回 */
  scoreGrade?: string
  latestEvaluation?: 'pass' | 'fail' | 'warning'
  passReason?: string
  failReason?: string
  factorResearchLinks?: StrategyResearchLink[]
  versionHistory?: StrategyVersionRecord[]
  dataProfile?: string
  requiredColumns?: string[]
  /** 归档状态（不做实盘，作为策略生命周期终态） */
  isArchived?: boolean
  archivedAt?: string
  archivedReason?: string
}
