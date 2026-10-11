// ── useAlphaCharts.ts ──────────────────────────────────────────────────────
// 多因子/截面分析图表渲染 composable
// 从 useMultiFactor 拆出：8 个图表 ref + 实例管理 + 渲染器 + resize + dispose
// =============================================================================

import { getCssVar } from '@/utils/ui/colors'
import { ref, nextTick } from 'vue'
import { echarts } from '@/plugins/echarts'
import { safeInitChart } from '../core/useFactorFormatters'

// ── 图表 ref ─────────────────────────────────────────────────────────
export const multiReturnsChartEl = ref<HTMLElement | null>(null)
export const alphaIcChartRef = ref<HTMLElement>()
export const alphaQuantileRetRef = ref<HTMLElement>()
export const alphaCumRetRef = ref<HTMLElement>()
export const alphaTurnoverRef = ref<HTMLElement>()
export const alphaEventStudyRef = ref<HTMLElement>()
export const alphaFACRef = ref<HTMLElement>()
export const correlationMatrixRef = ref<HTMLElement>()

// ── 图表实例 ─────────────────────────────────────────────────────────
type ChartInstance = ReturnType<typeof echarts.init>
let multiReturnsChartInst: ChartInstance | null = null
let alphaIcChart: ChartInstance | null = null
let alphaQuantileRetChart: ChartInstance | null = null
let alphaCumRetChart: ChartInstance | null = null
let alphaTurnoverChart: ChartInstance | null = null
let alphaEventStudyChart: ChartInstance | null = null
let alphaFACChart: ChartInstance | null = null
let correlationMatrixChart: ChartInstance | null = null

// ── Chart Renderers ──────────────────────────────────────────────────

/** 多因子组合收益柱状图 */
export function renderMultiReturnsChart(opt: Record<string, unknown> | null) {
  if (!opt || !multiReturnsChartEl.value) return
  if (!multiReturnsChartInst) {
    const { clientWidth, clientHeight } = multiReturnsChartEl.value
    if (clientWidth > 0 && clientHeight > 0) {
      multiReturnsChartInst = echarts.init(multiReturnsChartEl.value)
    } else {
      return
    }
  }
  multiReturnsChartInst.setOption(opt, true)
}

/** Alphalens IC 时序图 */
export function renderAlphaIcChart(
  icTs: Record<string, Array<{ date: string; value: number }>> | undefined
) {
  if (!alphaIcChartRef.value) return
  alphaIcChart = safeInitChart(alphaIcChartRef.value, alphaIcChart)
  if (!alphaIcChart || !icTs) return

  const firstPeriod = Object.keys(icTs)[0]
  const data = icTs[firstPeriod] || []

  alphaIcChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ value?: number }>) => `IC: ${(p[0]?.value ?? 0).toFixed(4)}`
    },
    grid: { left: '8%', right: '4%', top: '10%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: data.map((d) => d.date),
      axisLabel: { fontSize: 11, rotate: 30, formatter: (v: string) => v.slice(5) },
      boundaryGap: false
    },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}' } },
    series: [
      {
        type: 'line',
        data: data.map((d) => d.value),
        smooth: true,
        areaStyle: { color: 'rgba(99,102,241,0.2)' },
        lineStyle: { color: getCssVar('--chart-8') || '#6366f1', width: 1.5 },
        symbol: 'none',
        markLine: {
          silent: true,
          data: [{ yAxis: 0, lineStyle: { color: '#999', type: 'dashed' } }]
        }
      }
    ]
  })
}

/** Alphalens 分层收益柱状图 */
export function renderAlphaQuantileReturnChart(
  quantileReturns: Record<string, Record<string, number>> | undefined
) {
  if (!alphaQuantileRetRef.value) return
  alphaQuantileRetChart = safeInitChart(alphaQuantileRetRef.value, alphaQuantileRetChart)
  if (!alphaQuantileRetChart || !quantileReturns) return

  const firstPeriod = Object.keys(quantileReturns)[0]
  const row = firstPeriod ? quantileReturns[firstPeriod] : null
  if (!row) return

  const categories = Object.keys(row).sort()
  const values = categories.map((k) => (row[k] as number) || 0)
  const barColors = ['#22c55e', '#84cc16', '#eab308', '#f97316', '#ef4444']

  alphaQuantileRetChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ name?: string; value?: number }>) =>
        `${p[0]?.name}: ${(p[0]?.value ?? 0).toFixed(2)}%`
    },
    grid: { left: '12%', right: '6%', top: '10%', bottom: '12%' },
    xAxis: { type: 'category', data: categories, axisLabel: { fontSize: 12 } },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    series: [
      {
        type: 'bar',
        data: values,
        itemStyle: {
          color: (p: { dataIndex: number }) => barColors[p.dataIndex % barColors.length]
        },
        label: {
          show: true,
          position: 'top',
          fontSize: 11,
          formatter: (p: { value?: number }) => `${(p.value ?? 0).toFixed(2)}%`
        }
      }
    ]
  })
}

/** Alphalens 累计收益曲线 */
export function renderAlphaCumulativeReturns(
  cumulativeReturns: Record<string, Array<{ date: string; value: number }>> | undefined
) {
  if (!alphaCumRetRef.value) return
  alphaCumRetChart = safeInitChart(alphaCumRetRef.value, alphaCumRetChart)
  if (!alphaCumRetChart || !cumulativeReturns) return

  const keys = Object.keys(cumulativeReturns)
    .filter((k) => k.includes('_Q'))
    .slice(0, 5)

  const series = keys.map((key) => ({
    name: key.split('_Q')[1] ? `Q${key.split('_Q')[1]}` : key,
    type: 'line' as const,
    data: (cumulativeReturns[key] || []).map((d: { value: number }) => d.value * 100),
    smooth: true,
    symbol: 'none'
  }))

  if (series.length === 0 || !cumulativeReturns[keys[0]]?.length) return
  const dates = (cumulativeReturns[keys[0]] as Array<{ date: string }>).map((d) => d.date)

  alphaCumRetChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { top: 5, textStyle: { fontSize: 11 } },
    grid: { left: '7%', right: '4%', top: '18%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { fontSize: 10, rotate: 30, formatter: (v: string) => v.slice(5) },
      boundaryGap: false
    },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    series
  })
}

/** Alphalens 换手率图 */
export function renderAlphaTurnoverChart(
  quantileTurnover:
    | Record<string, Array<{ quantile: number; values: Array<{ date: string; turnover: number }> }>>
    | undefined
) {
  if (!alphaTurnoverRef.value) return
  alphaTurnoverChart = safeInitChart(alphaTurnoverRef.value, alphaTurnoverChart)
  if (!alphaTurnoverChart || !quantileTurnover) return

  const firstPeriod = Object.keys(quantileTurnover)[0]
  const qData = firstPeriod ? quantileTurnover[firstPeriod] : null
  if (!qData?.length) return

  const dates = qData[0].values?.map((d: { date: string }) => d.date) || []
  const series = qData.map((q) => ({
    name: `Q${q.quantile}`,
    type: 'line' as const,
    data: q.values.map((d: { turnover: number }) => d.turnover),
    smooth: true,
    symbol: 'none'
  }))

  alphaTurnoverChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { top: 5, textStyle: { fontSize: 11 } },
    grid: { left: '7%', right: '4%', top: '18%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { fontSize: 10, rotate: 30, formatter: (v: string) => v.slice(5) },
      boundaryGap: false
    },
    yAxis: { type: 'value', min: 0, max: 1, axisLabel: { formatter: '{value}' } },
    series
  })
}

/** Alphalens 因子自相关图 */
export function renderAlphaFACChart(
  factorAutocorrelation:
    | Record<string, { timeseries: Array<{ date: string; autocorr: number }>; mean: number }>
    | undefined
) {
  if (!alphaFACRef.value) return
  alphaFACChart = safeInitChart(alphaFACRef.value, alphaFACChart)
  if (!alphaFACChart || !factorAutocorrelation) return

  const firstPeriod = Object.keys(factorAutocorrelation)[0]
  const data = firstPeriod ? factorAutocorrelation[firstPeriod] : null
  if (!data?.timeseries?.length) return

  alphaFACChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ value?: number }>) => `FAC: ${(p[0]?.value ?? 0).toFixed(4)}`
    },
    grid: { left: '8%', right: '4%', top: '10%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: data.timeseries.map((d: { date: string }) => d.date),
      axisLabel: { fontSize: 10, rotate: 30, formatter: (v: string) => v.slice(5) },
      boundaryGap: false
    },
    yAxis: { type: 'value' },
    series: [
      {
        type: 'line',
        data: data.timeseries.map((d: { autocorr: number }) => d.autocorr),
        smooth: true,
        areaStyle: { color: 'rgba(236,72,153,0.15)' },
        lineStyle: { color: getCssVar('--chart-7') || '#ec4899', width: 1.5 },
        symbol: 'none',
        markLine: {
          silent: true,
          data: [{ yAxis: 0, lineStyle: { color: '#999', type: 'dashed' } }]
        }
      }
    ]
  })
}

/** Alphalens 事件研究图 */
export function renderAlphaEventStudyChart(
  eventCurves: Record<string, Record<string, Array<{ date: string; value: number }>>> | undefined
) {
  if (!alphaEventStudyRef.value) return
  alphaEventStudyChart = safeInitChart(alphaEventStudyRef.value, alphaEventStudyChart)
  if (!alphaEventStudyChart || !eventCurves) return

  const firstPeriod = Object.keys(eventCurves)[0]
  const bucket = firstPeriod ? eventCurves[firstPeriod] : null
  if (!bucket) return

  const quantiles = Object.keys(bucket).sort((a, b) => Number(a) - Number(b))
  if (!quantiles.length) return
  const firstSeries = bucket[quantiles[0]] || []
  const dates = firstSeries.map((item) => item.date)
  const palette = ['#22c55e', '#84cc16', '#eab308', '#f97316', '#ef4444', '#a855f7']

  alphaEventStudyChart.setOption({
    tooltip: { trigger: 'axis' },
    legend: { top: 5 },
    grid: { left: '7%', right: '4%', top: '18%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { fontSize: 10, rotate: 30, formatter: (v: string) => v.slice(5) },
      boundaryGap: false
    },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    series: quantiles.map((quantile, index) => ({
      name: `Q${quantile}`,
      type: 'line',
      smooth: true,
      symbol: 'none',
      data: (bucket[quantile] || []).map((item: { value?: number }) =>
        Number((item.value || 0) * 100)
      ),
      lineStyle: { color: palette[index % palette.length], width: 1.8 }
    }))
  })
}

/** 相关性热力图 */
export function renderCorrelationHeatmap(matrix: number[][] | undefined, labels: string[]) {
  if (!correlationMatrixRef.value || !matrix || !matrix.length) return

  if (correlationMatrixChart) correlationMatrixChart.dispose()
  const { clientWidth, clientHeight } = correlationMatrixRef.value
  if (clientWidth <= 0 || clientHeight <= 0) return
  correlationMatrixChart = echarts.init(correlationMatrixRef.value)

  const heatmapData: [number, number, number][] = []
  matrix.forEach((row, rowIndex) => {
    row.forEach((value, colIndex) => heatmapData.push([colIndex, rowIndex, value]))
  })

  correlationMatrixChart.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      formatter: (params: { value: number[] }) => {
        const [x, y, value] = params.value
        const formatted = value >= 0 ? `+${value.toFixed(3)}` : value.toFixed(3)
        const tip = value > 0.7 ? '可能存在冗余暴露' : value < -0.5 ? '适合对冲搭配' : '相关性中性'
        return `<strong>${labels[y]}</strong> × <strong>${labels[x]}</strong><br/>相关性：${formatted}<br/>提示：${tip}`
      }
    },
    grid: { top: 24, right: 16, bottom: 56, left: 120 },
    xAxis: {
      type: 'category',
      data: labels,
      position: 'top',
      axisLabel: { color: '#94a3b8', rotate: 28 }
    },
    yAxis: {
      type: 'category',
      data: labels,
      axisLabel: { color: '#94a3b8' }
    },
    visualMap: {
      min: -1,
      max: 1,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      text: ['强正相关', '强负相关'],
      textStyle: { color: '#94a3b8' },
      inRange: {
        color: ['#2563eb', '#1f2937', '#f59e0b', '#ef4444']
      }
    },
    series: [
      {
        type: 'heatmap',
        data: heatmapData,
        label: {
          show: true,
          formatter: (params: { value: number[] }) => Number(params.value[2]).toFixed(2),
          color: '#e2e8f0'
        },
        emphasis: {
          itemStyle: {
            borderColor: getCssVar('--art-gray-900') || '#fff',
            borderWidth: 1
          }
        }
      }
    ]
  })
}

// ── 公共 API ──────────────────────────────────────────────────────────

export interface AlphaChartData {
  icTimeseries?: Record<string, Array<{ date: string; value: number }>>
  quantileReturns?: Record<string, Record<string, number>>
  cumulativeReturns?: Record<string, Array<{ date: string; value: number }>>
  quantileTurnover?: Record<
    string,
    Array<{ quantile: number; values: Array<{ date: string; turnover: number }> }>
  >
  factorAutocorrelation?: Record<
    string,
    { timeseries: Array<{ date: string; autocorr: number }>; mean: number }
  >
  eventCurves?: Record<string, Record<string, Array<{ date: string; value: number }>>>
}

/** 渲染所有 Alphalens 图表 */
export function renderAllAlphaCharts(data: AlphaChartData) {
  nextTick(() => {
    if (data.icTimeseries) renderAlphaIcChart(data.icTimeseries)
    if (data.quantileReturns) renderAlphaQuantileReturnChart(data.quantileReturns)
    if (data.cumulativeReturns) renderAlphaCumulativeReturns(data.cumulativeReturns)
    if (data.quantileTurnover) renderAlphaTurnoverChart(data.quantileTurnover)
    if (data.eventCurves) renderAlphaEventStudyChart(data.eventCurves)
    if (data.factorAutocorrelation) renderAlphaFACChart(data.factorAutocorrelation)
  })
}

/** 响应式 resize 所有图表 */
export function resizeAllAlphaCharts() {
  multiReturnsChartInst?.resize()
  alphaIcChart?.resize()
  alphaQuantileRetChart?.resize()
  alphaCumRetChart?.resize()
  alphaTurnoverChart?.resize()
  alphaEventStudyChart?.resize()
  alphaFACChart?.resize()
  correlationMatrixChart?.resize()
}

/** 清理 Alphalens 图表实例 */
export function clearAlphalensCharts() {
  ;[
    alphaIcChart,
    alphaQuantileRetChart,
    alphaCumRetChart,
    alphaTurnoverChart,
    alphaEventStudyChart,
    alphaFACChart
  ].forEach((c) => c?.dispose())
  alphaIcChart =
    alphaQuantileRetChart =
    alphaCumRetChart =
    alphaTurnoverChart =
    alphaEventStudyChart =
    alphaFACChart =
      null
}

/** 清理多因子收益图实例 */
export function clearMultiReturnsChart() {
  multiReturnsChartInst?.dispose()
  multiReturnsChartInst = null
}

/** 清理相关性图表实例 */
export function clearCorrelationChart() {
  correlationMatrixChart?.dispose()
  correlationMatrixChart = null
}

/** 销毁所有图表实例 */
export function disposeAllAlphaCharts() {
  multiReturnsChartInst?.dispose()
  alphaIcChart?.dispose()
  alphaQuantileRetChart?.dispose()
  alphaCumRetChart?.dispose()
  alphaTurnoverChart?.dispose()
  alphaEventStudyChart?.dispose()
  alphaFACChart?.dispose()
  correlationMatrixChart?.dispose()
  multiReturnsChartInst = null
  alphaIcChart =
    alphaQuantileRetChart =
    alphaCumRetChart =
    alphaTurnoverChart =
    alphaEventStudyChart =
    alphaFACChart =
      null
  correlationMatrixChart = null
}

export function useAlphaCharts() {
  return {
    // chart refs
    multiReturnsChartEl,
    alphaIcChartRef,
    alphaQuantileRetRef,
    alphaCumRetRef,
    alphaTurnoverRef,
    alphaEventStudyRef,
    alphaFACRef,
    correlationMatrixRef,
    // actions
    renderAllAlphaCharts,
    renderMultiReturnsChart,
    renderCorrelationHeatmap,
    resizeAllAlphaCharts,
    clearAlphalensCharts,
    clearMultiReturnsChart,
    clearCorrelationChart,
    disposeAllAlphaCharts
  }
}
