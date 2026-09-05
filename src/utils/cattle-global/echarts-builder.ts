/**
 * ECharts Option 构造器（Barrel Re-export）
 * ==========================================
 *
 * 原 2335 行巨石文件已按图表类型拆分为 echarts/ 目录下的独立子模块。
 * 本文件保持向后兼容的 re-export，所有现有 import 路径无需修改。
 *
 * v2.5 更新：
 *   - 拆分为 echarts/common.ts, echarts/generic.ts, echarts/line.ts,
 *     echarts/bar.ts, echarts/dual-axis.ts, echarts/candlestick.ts,
 *     echarts/heatmap.ts, echarts/treemap.ts
 *   - 本文件改为纯 barrel re-export
 *
 * v2.4 更新（合并 echarts-builder-brazil.ts）：
 *   - 合并 8 个 Brazil Dashboard 专用函数
 *   - 删除 echarts-builder-brazil.ts，所有消费者统一从本文件导入
 */

// Re-export everything from the echarts/ index module
export {
  type B3ContractGroup,
  type EChartsBuilderInput,
  metaToSubtext,
  parseDateValue,
  formatTooltipDate,
  buildEChartsOption,
  buildMiniChartOption,
  extractTableData,
  buildAreaChart,
  buildMultiLineChart,
  buildDualLineChart,
  buildStackedLineChart,
  buildCumulativeLineChart,
  buildSimpleLineChart,
  buildStackedBarChart,
  buildDivergingBarChart,
  buildGlobalBarOption,
  buildSignedBarChart,
  buildBarChart,
  buildGroupedBarChart,
  buildDualAxisChart,
  buildDualAxisLineChart,
  buildDualAxisMultiLineChart,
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
  buildCalendarHeatmap,
  buildMonthlyHeatmap,
  buildLongitudeTimeHeatmap,
  buildTreemapChart,
  buildMapChart,
  type BuildMapChartParams
} from './echarts'
