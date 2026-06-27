/**
 * useDiagnosticCharts
 * 诊断图表 ECharts option 构建器 + Q-Q 图前端计算
 *
 * Barrel re-export — 实现已拆分到 charts/ 子目录：
 *   - charts/diagnosticUtils.ts: 共享常量、类型、工具函数
 *   - charts/diagnosticOptions.ts: 单模型图表构建器（9个）
 *   - charts/diagnosticMultiOptions.ts: 多模型叠加图表构建器（9个）
 *
 * 所有函数均为纯函数，无副作用，不依赖 Pinia Store。
 * 导入路径保持不变，现有引用无需修改。
 */

// ── 工具函数 + 常量 ──────────────────────────────────────────────────
export {
  SHARED_GRID,
  sharedTooltip,
  ACCENT,
  ACCENT_WARM,
  NEUTRAL,
  DANGER,
  CATEGORY_COLORS,
  normalQuantile,
  computeQQData,
  buildLegend,
  buildMultiLagBar
} from './charts/diagnosticUtils'
export type { QQRawData } from './charts/diagnosticUtils'

// ── 单模型图表构建器 ──────────────────────────────────────────────────
export {
  buildResidualHistogramOption,
  buildResidualTimelineOption,
  buildACFBarOption,
  buildRollingAELineOption,
  buildACFPACFDualOption,
  buildPhaseSpaceScatterOption,
  buildQQPlotOption,
  buildBootstrapBandOption,
  buildLagCoefBarOption
} from './charts/diagnosticOptions'

// ── 多模型叠加图表构建器 ──────────────────────────────────────────────
export {
  buildMultiResidualHistogramOption,
  buildMultiResidualTimelineOption,
  buildMultiACFOption,
  buildMultiRollingAEOption,
  buildMultiACFPACFOption,
  buildMultiPhaseSpaceOption,
  buildMultiQQOption,
  buildMultiLagCoefOption,
  buildMultiBootstrapBandOption
} from './charts/diagnosticMultiOptions'
