// ── types/factor.ts ────────────────────────────────────────────────────────
// 因子研究模块类型定义
// 从 useFactorState.ts 提取，便于跨文件共享
// =============================================================================

import type { AssetType } from '@/types/quant-analysis'

/**
 * 多因子来源类型
 * 'builtin': 系统内置因子
 * 'library': 用户保存的因子库
 */
export type MultiFactorSourceType = 'builtin' | 'library'

/**
 * 多因子选择项
 * 用于组合分析中的因子多选
 */
export interface MultiFactorSelectionItem {
  id: string
  label: string
  value: string
  sourceType: MultiFactorSourceType
  sourceId?: string
  assetType?: AssetType
  description?: string
  symbol?: string
}

/**
 * 标的选项
 * 用于下拉框
 */
export interface SymbolOption {
  label: string
  value: string
}

/**
 * 因子统计行
 * 用于单因子描述统计表格
 */
export interface FactorStatRow {
  name: string
  value: string | number
}

/**
 * 批量 IC 结果行
 * 用于批量 IC 检测结果表格
 */
export interface BatchICResultRow {
  name: string
  factorName?: string
  icMean: number
  icir: number
  icWinRate: number
}

/**
 * 多因子 IC 行
 * 用于组合分析 IC 统计表格
 */
export interface MultiFactorICRow {
  factor: string
  period: string
  mean: number
  ir: number
  positive_rate: number
  n_obs: number
}

/**
 * 系列数据点
 * 通用类型，用于图表数据
 */
export type SeriesPoint = Record<string, unknown>

/**
 * 模块 Tab 类型
 * 用于主 Tab 栏切换（3Tab 布局）
 */
export interface ModuleTab {
  key: 'single' | 'multi' | 'orthogonal'
  label: string
  icon: string
}

/**
 * 因子正交化请求参数
 */
export interface OrthogonalParams {
  targetFactor: string
  controlFactors: string[]
  symbols: string[]
  period: string
  count: number
  source?: string
  method: 'ols' | 'gruca'
  quantiles: number
}

/**
 * 正交化分析结果
 */
export interface OrthogonalResult {
  target_factor: string
  control_factors: string[]
  method: string
  residual_stats: {
    ic_mean: number
    icir: number
    ic_win_rate: number
    data_points: number
  }
  residual_chart: {
    type: string
    dates: string[]
    values: number[]
    title: string
  }
  incremental_info: {
    incremental_ic: number
    incremental_icir: number
    explained_ratio: number
  }
  redundancy_test: {
    vif: number
    tolerance: number
    is_redundant: boolean
  }
}

// ── v2.0 新增类型 ──────────────────────────────────────────────────────────

/**
 * 选股输出行
 * 用于展示因子选股的 Top/Bottom N 股票
 */
export interface StockPickRow {
  symbol: string
  score: number
  rank: number
  group: 'top' | 'bottom' | 'middle'
}

/**
 * 因子排行行
 * 用于因子排行榜面板
 */
export interface FactorRankRow {
  factorName: string
  label: string
  category: string
  qualityScore: number
  qualityGrade: string
  icMean: number
  icir: number
  icWinRate: number
}

/**
 * 衰减预警条目
 * 用于衰减预警看板
 */
export interface DecayAlertItem {
  factorName: string
  symbol: string
  currentPhase: 'stable' | 'declining' | 'recovering' | 'unknown'
  rollingICTrend: 'up' | 'down' | 'flat'
  lastICMean: number
  turnoverSpike: boolean
  alertLevel: 'critical' | 'warning' | 'info'
  detectedAt: string
}

/**
 * 多周期对比结果行
 * 用于多周期对比面板
 */
export interface MultiPeriodRow {
  forwardDays: number
  icMean: number
  icir: number
  icWinRate: number
  qualityScore: number
  grade: string
}

/**
 * Barra 风格因子对比行
 * 用于 Barra 基准面板
 */
export interface BarraCompareRow {
  name: string
  key: string
  icMean: number | null
  icir: number | null
  grade: string | null
  comparison: string | null
}
