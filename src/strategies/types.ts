import type { StrategyStatus } from './lifecycle'

export type StrategyAssetType = '股票' | '期货' | '期权'

/**
 * 策略生命周期状态。
 *
 * ⚠️ 2026-11-02：此处**不再**自定义状态词汇，统一采用后端状态机的 9 态
 * （见 `lifecycle.ts`）。历史前端词汇 `ready_for_backtest` /
 * `backtest_passed` / `backtest_failed` 已降级为**输入别名**，
 * 由 `normalizeStrategyStatus()` 归一，不再作为类型取值出现。
 */
export type StrategyLifecycleStatus = StrategyStatus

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
