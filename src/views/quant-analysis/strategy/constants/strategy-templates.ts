// ── strategy-templates.ts ────────────────────────────────────────────────────
// 策略模板库常量（T11）
// 15 个经典策略模板，支持一键克隆到用户策略工作区
//
// 模板内容按策略族拆分到 ./templates/*，本文件负责按原始顺序聚合，
// 对外导出面（StrategyCodeTemplate / STRATEGY_CODE_TEMPLATES /
// STRATEGY_CATEGORIES / STRATEGY_DIFFICULTY_LABELS）保持不变。
// =============================================================================

import { getCssVar } from '@/utils/ui/colors'
import type { StrategyCodeTemplate } from './templates/template-types'
import {
  DUAL_MA_TEMPLATE,
  MACD_TEMPLATE,
  ALLIGATOR_TEMPLATE
} from './templates/trend-moving-average'
import {
  TURTLE_TEMPLATE,
  MOMENTUM_BREAKOUT_TEMPLATE,
  KELTNER_CHANNEL_TEMPLATE,
  DONCHIAN_CHANNEL_TEMPLATE,
  ATR_BREAKOUT_TEMPLATE
} from './templates/trend-breakout'
import {
  BOLLINGER_TEMPLATE,
  RSI_TEMPLATE,
  MFI_TEMPLATE,
  WILLIAMS_R_TEMPLATE
} from './templates/mean-reversion'
import { GRID_TEMPLATE } from './templates/arbitrage'
import { MULTI_FACTOR_TEMPLATE, MOMENTUM_ROTATION_TEMPLATE } from './templates/multi-factor'

export type { StrategyCodeTemplate } from './templates/template-types'

export const STRATEGY_CODE_TEMPLATES: StrategyCodeTemplate[] = [
  DUAL_MA_TEMPLATE,
  TURTLE_TEMPLATE,
  BOLLINGER_TEMPLATE,
  GRID_TEMPLATE,
  MACD_TEMPLATE,
  MULTI_FACTOR_TEMPLATE,
  RSI_TEMPLATE,
  MOMENTUM_BREAKOUT_TEMPLATE,
  KELTNER_CHANNEL_TEMPLATE,
  DONCHIAN_CHANNEL_TEMPLATE,
  ATR_BREAKOUT_TEMPLATE,
  MFI_TEMPLATE,
  WILLIAMS_R_TEMPLATE,
  ALLIGATOR_TEMPLATE,
  MOMENTUM_ROTATION_TEMPLATE
]

/** 分类标签 */
export const STRATEGY_CATEGORIES = [
  { value: 'trend', label: '趋势跟踪', color: getCssVar('--art-info') || '#3b82f6' },
  { value: 'mean-reversion', label: '均值回归', color: getCssVar('--art-success') || '#22c55e' },
  { value: 'arbitrage', label: '套利/网格', color: getCssVar('--art-warning') || '#f59e0b' },
  { value: 'multi-factor', label: '多因子', color: '#a855f7' }
] as const

/** 难度标签 */
export const STRATEGY_DIFFICULTY_LABELS: Record<string, { label: string; color: string }> = {
  beginner: { label: '入门', color: getCssVar('--art-success') || '#22c55e' },
  intermediate: { label: '进阶', color: getCssVar('--art-info') || '#3b82f6' },
  advanced: { label: '高级', color: getCssVar('--art-error') || '#ef4444' }
}
