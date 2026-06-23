// ── useICCharts.ts ─────────────────────────────────────────────────────────
// 单因子图表渲染 composable
// 从 useSingleFactor 拆出：图表 ref + 实例管理 + 3 个渲染器 + resize + dispose
// =============================================================================

import { ref, nextTick } from 'vue'
import { type echarts } from '@/plugins/echarts'
import { safeInitChart } from '../core/useFactorFormatters'
import { COLORS } from '../../constants/factor-ui'

// ── 图表 ref ─────────────────────────────────────────────────────────
export const klineChartRef = ref<HTMLElement>()
export const icChartRef = ref<HTMLElement>()
export const layerChartRef = ref<HTMLElement>()

// ── 图表实例 ─────────────────────────────────────────────────────────
type ChartInstance = ReturnType<typeof echarts.init>
let klineChart: ChartInstance | null = null
let icChart: ChartInstance | null = null
let layerChart: ChartInstance | null = null

// ── 内部工具 ──────────────────────────────────────────────────────────

/** 格式化日期标签（兼容 "20240101" 和 "2024-01-01" 两种格式） */
function formatDateLabel(d: unknown): string {
  if (!d) return ''
  const s = String(d)
  if (/^\d{8}$/.test(s)) return `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}`
  if (s.length >= 10) return s.slice(0, 10)
  return s
}

// ── Chart Renderers ──────────────────────────────────────────────────

interface KlineChartData {
  klineData: Record<string, unknown>[]
  factorValues: number[]
  factorName: string
}

function renderKlineChart(data: KlineChartData) {
  if (!klineChartRef.value) return
  klineChart = safeInitChart(klineChartRef.value, klineChart)
  if (!klineChart || data.klineData.length === 0) return

  const dates = data.klineData.map((d) => d.date)
  const opens = data.klineData.map((d) => d.open)
  const highs = data.klineData.map((d) => d.high)
  const lows = data.klineData.map((d) => d.low)
  const closes = data.klineData.map((d) => d.close)
  const dateLabels = dates.map(formatDateLabel)

  klineChart.setOption({
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: 'rgba(15,23,42,0.92)',
      borderColor: 'rgba(148,163,184,0.2)',
      borderWidth: 1,
      padding: [10, 14],
      textStyle: { color: '#e2e8f0', fontSize: 12 },
      formatter: (params: unknown) => {
        const arr = params as Array<{
          axisValueLabel?: string
          value?: unknown
          seriesName?: string
          color?: string
        }>
        if (!arr?.length) return ''
        const date = arr[0]?.axisValueLabel ?? ''
        let html = `<div style="font-size:12px;font-weight:600;color:#f1f5f9;margin-bottom:8px;border-bottom:1px solid rgba(148,163,184,0.2);padding-bottom:6px">${date}</div>`
        for (const p of arr) {
          if (Array.isArray(p.value)) {
            const [o, c, l, h] = (p.value as number[]).map((v) => Number(v).toFixed(2))
            const isUp = Number(c) >= Number(o)
            const clr = isUp ? COLORS.upColor : COLORS.downColor
            html += `
              <div style="margin-bottom:2px;font-size:11px;font-weight:600;color:${clr}">● K线</div>
              <table style="font-size:11px;line-height:1.7;color:#cbd5e1;margin-left:8px;border-collapse:collapse">
                <tr><td style="padding-right:10px;color:#94a3b8">开盘价</td><td style="color:#f1f5f9;font-weight:500">${o}</td></tr>
                <tr><td style="padding-right:10px;color:#94a3b8">收盘价</td><td style="color:${clr};font-weight:600">${c}</td></tr>
                <tr><td style="padding-right:10px;color:#94a3b8">最低价</td><td style="color:#f1f5f9;font-weight:500">${l}</td></tr>
                <tr><td style="padding-right:10px;color:#94a3b8">最高价</td><td style="color:#f1f5f9;font-weight:500">${h}</td></tr>
              </table>`
          } else {
            const val = typeof p.value === 'number' ? p.value.toFixed(4) : String(p.value ?? '')
            html += `<div style="font-size:11px;margin-top:6px;color:#94a3b8">${p.seriesName}: <span style="color:#a5b4fc;font-weight:600">${val}</span></div>`
          }
        }
        return html
      }
    },
    legend: { data: ['K线', data.factorName], top: 8, textStyle: { fontSize: 12 } },
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: [0, 1],
        start: 0,
        end: 100,
        minValueSpan: 20
      },
      {
        type: 'slider',
        xAxisIndex: [0, 1],
        start: 0,
        end: 100,
        height: 22,
        bottom: 6,
        handleStyle: { color: COLORS.factorColor },
        brushStyle: { color: 'rgba(59,130,246,0.1)' },
        textStyle: { fontSize: 10 },
        borderColor: 'rgba(148,163,184,0.2)',
        showDataShadow: false
      }
    ],
    grid: [
      { left: '8%', right: '4%', top: '14%', height: '44%' },
      { left: '8%', right: '4%', top: '64%', height: '20%' }
    ],
    xAxis: [
      {
        type: 'category',
        data: dateLabels,
        gridIndex: 0,
        boundaryGap: true,
        show: true,
        axisLabel: {
          show: true,
          fontSize: 11,
          interval: 'auto',
          formatter: (val: string) => {
            if (!val) return ''
            return val.length >= 7 ? val.slice(0, 7) : val
          },
          color: '#94a3b8',
          rotate: 0
        },
        axisLine: { show: true, lineStyle: { color: 'rgba(148,163,184,0.25)' } },
        axisTick: { show: true, lineStyle: { color: 'rgba(148,163,184,0.2)' } },
        splitLine: { show: false }
      },
      {
        type: 'category',
        data: dateLabels,
        gridIndex: 1,
        boundaryGap: true,
        show: false,
        axisLabel: { show: false },
        splitLine: { show: false }
      }
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        scale: true,
        axisLabel: { fontSize: 11, color: '#94a3b8' },
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.12)' } }
      },
      {
        type: 'value',
        gridIndex: 1,
        scale: true,
        axisLabel: { fontSize: 11, color: '#94a3b8', formatter: (v: number) => v.toFixed(3) },
        splitLine: { lineStyle: { color: 'rgba(148,163,184,0.12)' } }
      }
    ],
    series: [
      {
        name: 'K线',
        type: 'candlestick',
        data: opens.map((o, i) => [o, closes[i], lows[i], highs[i]]),
        xAxisIndex: 0,
        yAxisIndex: 0,
        itemStyle: {
          color: COLORS.upColor,
          color0: COLORS.downColor,
          borderColor: COLORS.upColor,
          borderColor0: COLORS.downColor
        }
      },
      {
        name: data.factorName,
        type: 'line',
        data: data.factorValues,
        xAxisIndex: 1,
        yAxisIndex: 1,
        smooth: true,
        lineStyle: { color: COLORS.factorColor, width: 1.5 },
        symbol: 'none',
        areaStyle: { color: 'rgba(99,102,241,0.08)' }
      }
    ]
  })
}

function renderICChart(icValues: number[]) {
  if (!icChartRef.value) return
  icChart = safeInitChart(icChartRef.value, icChart)
  if (!icChart) return

  if (icValues.length === 0) {
    icChart.setOption({
      graphic: [
        {
          type: 'text',
          left: 'center',
          top: 'middle',
          style: { text: '暂无 IC 数据', fill: '#666', fontSize: 13 }
        }
      ],
      xAxis: { type: 'category', data: [] },
      yAxis: { type: 'value' },
      series: []
    })
    return
  }

  icChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ value?: number }>) => `IC: ${(p[0]?.value ?? 0).toFixed(4)}`
    },
    grid: { left: '10%', right: '8%', top: '10%', bottom: '15%' },
    xAxis: { type: 'category', data: icValues.map((_, i) => i + 1) },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => v.toFixed(2) } },
    series: [
      {
        type: 'line',
        data: icValues,
        smooth: true,
        areaStyle: { color: 'rgba(156,39,176,0.2)' },
        lineStyle: { color: COLORS.icColor, width: 2 },
        symbol: 'none',
        markLine: {
          silent: true,
          data: [
            { yAxis: 0, lineStyle: { color: '#999', type: 'dashed' } },
            { yAxis: 0.03, lineStyle: { color: COLORS.upColor, type: 'dotted' } },
            { yAxis: -0.03, lineStyle: { color: COLORS.downColor, type: 'dotted' } }
          ]
        }
      }
    ]
  })
}

function renderLayerChart(layerReturnsData: number[]) {
  if (!layerChartRef.value) return
  layerChart = safeInitChart(layerChartRef.value, layerChart)
  if (!layerChart) return

  const layerReturns = layerReturnsData.length === 5 ? layerReturnsData : [0, 0, 0, 0, 0]
  const layers = ['Q1(低)', 'Q2', 'Q3', 'Q4', 'Q5(高)']
  const barColors = ['#26a69a', '#66bb6a', '#ffca28', '#ff7043', '#ef5350']

  layerChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ name?: string; value?: number }>) =>
        `${p[0]?.name}: ${(p[0]?.value ?? 0).toFixed(2)}%`
    },
    grid: { left: '15%', right: '10%', top: '10%', bottom: '15%' },
    xAxis: { type: 'category', data: layers },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => `${v.toFixed(2)}%` } },
    series: [
      {
        type: 'bar',
        data: layerReturns,
        itemStyle: { color: (p: { dataIndex: number }) => barColors[p.dataIndex] },
        label: {
          show: true,
          position: 'top',
          formatter: (p: { value?: number }) => `${(p.value ?? 0).toFixed(2)}%`
        }
      }
    ]
  })
}

// ── 公共 API ──────────────────────────────────────────────────────────

export interface ICChartsData {
  klineData: Record<string, unknown>[]
  factorValues: number[]
  icSeries: number[]
  layerReturnsData: number[]
  factorName: string
}

/** 渲染所有单因子图表 */
export function renderAllCharts(data: ICChartsData) {
  nextTick(() => {
    renderKlineChart({
      klineData: data.klineData,
      factorValues: data.factorValues,
      factorName: data.factorName
    })
    renderICChart(data.icSeries)
    renderLayerChart(data.layerReturnsData)
  })
}

/** 响应式 resize 所有图表 */
export function resizeAllCharts() {
  klineChart?.resize()
  icChart?.resize()
  layerChart?.resize()
}

/** 销毁所有图表实例 */
export function disposeAllCharts() {
  klineChart?.dispose()
  icChart?.dispose()
  layerChart?.dispose()
  klineChart = null
  icChart = null
  layerChart = null
}

export function useICCharts() {
  return {
    // chart refs
    klineChartRef,
    icChartRef,
    layerChartRef,
    // actions
    renderAllCharts,
    resizeAllCharts,
    disposeAllCharts
  }
}
