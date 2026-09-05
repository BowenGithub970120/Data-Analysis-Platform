/**
 * ECharts 图表构造器 — Barrel Re-export
 * ======================================
 * 原 echarts-builder.ts (2335行) 已按图表类型拆分为独立子模块。
 * 本文件保持向后兼容的 re-export，所有现有 import 路径无需修改。
 *
 * 子模块:
 *   common.ts     - 共享常量、类型、辅助函数
 *   generic.ts    - buildEChartsOption / buildMiniChartOption / extractTableData
 *   line.ts       - 折线图/面积图
 *   bar.ts        - 柱状图
 *   dual-axis.ts  - 双Y轴图表
 *   candlestick.ts - K线图/B3连续合约图
 *   heatmap.ts    - 热力图
 *   treemap.ts    - 矩形树图
 */

// ── 类型 ──
export type { B3ContractGroup } from './common'
export type { EChartsBuilderInput } from './generic'

// ── 共享工具（保持向后兼容的导出） ──
export { metaToSubtext, parseDateValue, formatTooltipDate } from './common'

// ── 通用图表 ──
export { buildEChartsOption, buildMiniChartOption, extractTableData } from './generic'

// ── 折线图 / 面积图 ──
export {
  buildAreaChart,
  buildMultiLineChart,
  buildDualLineChart,
  buildStackedLineChart,
  buildCumulativeLineChart,
  buildSimpleLineChart
} from './line'

// ── 柱状图 ──
export {
  buildStackedBarChart,
  buildDivergingBarChart,
  buildGlobalBarOption,
  buildSignedBarChart,
  buildBarChart,
  buildGroupedBarChart
} from './bar'

// ── 双Y轴 ──
export {
  buildDualAxisChart,
  buildDualAxisLineChart,
  buildDualAxisMultiLineChart
} from './dual-axis'

// ── K线图 ──
export {
  buildCandlestickChart,
  buildB3ContinuousChart,
  buildB3ContinuousDualChart,
  buildRenkoChart,
  buildRenkoBricks,
  calcRenkoBrickSize,
  computeFuturesSpread,
  buildFuturesSpreadChart,
  getFuturesMatrixDates,
  buildFuturesMatrixHeatmap,
  buildB3TermStructureChart,
  buildSeasonalityChart,
  type TermStructurePoint,
  type RenkoBrick
} from './candlestick'

// ── 热力图 ──
export { buildCalendarHeatmap, buildMonthlyHeatmap, buildLongitudeTimeHeatmap } from './heatmap'

// ── 矩形树图 ──
export { buildTreemapChart } from './treemap'

// ── 地图（保持原有子文件 re-export） ──
export { buildMapChart, type BuildMapChartParams } from '../echarts-builder-map'
