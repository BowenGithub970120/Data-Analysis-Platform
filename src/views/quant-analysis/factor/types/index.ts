// ── types/index.ts ────────────────────────────────────────────────────────
// 因子模块类型统一出口
// 所有因子相关类型统一从此 barrel 导出，禁止在其他文件重复定义
// =============================================================================

// 从通用量化类型入口 re-export（AssetType 等已消重）
export type {
  AssetType,
  FactorData,
  DataSource,
  XtquantStatus,
  BacktestResult,
  BacktestTaskRecord,
  UnifiedBacktestRecord,
  PositionData,
  EvalData,
  SharedBacktestParams
} from '@/types/quant-analysis'

// 因子模块独有类型
export type { MultiFactorSourceType, MultiFactorSelectionItem, SeriesPoint } from './factor'

export type {
  SymbolOption,
  FactorStatRow,
  BatchICResultRow,
  MultiFactorICRow,
  StockPickRow,
  FactorRankRow,
  DecayAlertItem
} from './factor'
