// ── composables/index.ts ─────────────────────────────────────────────────────
// 统一导出所有 composable 入口函数及类型（3-Tab 重构版）
// 注意：各域 state/computed 不从此处导出，避免命名冲突；组件直接 import {} from './useXxx'
// =============================================================================

// 页面级共享状态（仅导出 composable 函数）
export { useFactorState } from './core/useFactorState'

// 纯格式化函数（无状态、无副作用）
export { useFactorFormatters } from './core/useFactorFormatters'

// 三个域 composable（仅导出函数）
export { useSingleFactor } from './analysis/useSingleFactor'
export { useMultiFactor } from './analysis/useMultiFactor'
export { useOrthogonal } from './analysis/useOrthogonal'

// 页面级操作（转发层）
export {
  handleSelectFactor,
  switchAsset,
  setupWatchers,
  setupLifecycle
} from './infra/useFactorActions'

// v2.0 新增：全局参数单例 + 因子模型 composable
export { useGlobalParams } from './core/useGlobalParams'
export { useFactorModel } from './analysis/useFactorModel'

// Phase B 新增：持久化 + 自动刷新
export { useFactorPersistence } from './infra/useFactorPersistence'
export { useFactorAutoRefresh } from './infra/useFactorAutoRefresh'

// Phase 3 新增：统一错误处理
export { handleAnalysisError, extractErrorMessage } from './core/useErrorHandler'

// Phase 2 新增：拆分后的子 composable
export { useStockPicker } from './analysis/useStockPicker'
export { useFactorExport } from './analysis/useFactorExport'

// 类型导出：全局量化类型 + 因子模块独有类型
export type {
  AssetType,
  DataSource,
  XtquantStatus,
  BacktestResult,
  BacktestTaskRecord,
  FactorData,
  PositionData,
  EvalData,
  SharedBacktestParams
} from '@/types/quant-analysis'

// 因子模块独有类型（从本地 factor.ts 导出）
export type {
  MultiFactorSourceType,
  MultiFactorSelectionItem,
  SymbolOption,
  FactorStatRow,
  BatchICResultRow,
  MultiFactorICRow,
  SeriesPoint,
  ModuleTab,
  OrthogonalParams,
  OrthogonalResult
} from '../types/factor'

// v2.0 新增类型
export type { ResearchModeKey } from '../constants/factor-ui'
