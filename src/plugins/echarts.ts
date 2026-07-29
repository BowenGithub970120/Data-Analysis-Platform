/**
 * ECharts 插件配置
 *
 * 按需导入 ECharts 图表和组件，减小打包体积。
 * 只注册项目中实际使用的图表类型和组件。
 *
 * @module plugins/echarts
 */

// ECharts 按需导入配置
import * as echarts from 'echarts/core'

// 导入图表类型
import {
  BarChart,
  LineChart,
  PieChart,
  ScatterChart,
  EffectScatterChart,
  RadarChart,
  MapChart,
  CandlestickChart,
  GaugeChart,
  HeatmapChart,
  TreemapChart,
  SankeyChart
} from 'echarts/charts'

// 导入组件
import {
  TitleComponent,
  TooltipComponent,
  GridComponent,
  LegendComponent,
  DataZoomComponent,
  MarkPointComponent,
  MarkLineComponent,
  MarkAreaComponent,
  ToolboxComponent,
  BrushComponent,
  GeoComponent,
  VisualMapComponent,
  VisualMapContinuousComponent,
  CalendarComponent
} from 'echarts/components'

// 导入渲染器
import { CanvasRenderer } from 'echarts/renderers'

// 注册必要的组件
echarts.use([
  // 图表类型
  BarChart,
  LineChart,
  PieChart,
  ScatterChart,
  EffectScatterChart,
  RadarChart,
  MapChart,
  CandlestickChart,
  GaugeChart,
  HeatmapChart,
  TreemapChart,
  SankeyChart,

  // 组件
  TitleComponent,
  TooltipComponent,
  GridComponent,
  LegendComponent,
  DataZoomComponent,
  MarkPointComponent,
  MarkLineComponent,
  MarkAreaComponent,
  ToolboxComponent,
  BrushComponent,
  GeoComponent,
  VisualMapComponent,
  VisualMapContinuousComponent,
  CalendarComponent,

  // 渲染器
  CanvasRenderer
])

// 导出 echarts 实例和类型
export { echarts }
export type { EChartsType } from 'echarts/core'
export type {
  ECharts,
  EChartsCoreOption,
  BarSeriesOption,
  LineSeriesOption,
  PieSeriesOption,
  ScatterSeriesOption,
  CandlestickSeriesOption,
  MarkLineComponentOption,
  MarkPointComponentOption,
  MarkAreaComponentOption
} from 'echarts'

// 为了兼容使用 echarts.SeriesOption 的代码，导出 SeriesOption 类型
export type { SeriesOption } from 'echarts'

// 导出常用的图形工具
export const graphic = echarts.graphic
