// ── useCostAnalysisCharts.ts ─────────────────────────────────────────────────
// CostAnalysisPanel 图表渲染 composable
// 从 CostAnalysisPanel.vue 拆出：5 个图表 ref + 实例 + 渲染器 + resize + dispose
// =============================================================================

import { getCssVar } from '@/utils/ui/colors'
import { ref, nextTick } from 'vue'
import { echarts } from '@/plugins/echarts'
import type { factorApi } from '@/api/quant/factor'

type CostResult = Awaited<ReturnType<typeof factorApi.costAnalysis>>
type ChartInst = ReturnType<typeof echarts.init>

// ── 图表 ref ──────────────────────────────────────────────────────────
export const turnoverRef = ref<HTMLDivElement | null>(null)
export const netReturnRef = ref<HTMLDivElement | null>(null)
export const sensitivityRef = ref<HTMLDivElement | null>(null)
export const rebalanceRef = ref<HTMLDivElement | null>(null)
export const capacityRef = ref<HTMLDivElement | null>(null)

// ── 图表实例 ──────────────────────────────────────────────────────────
let turnoverChart: ChartInst | null = null
let netReturnChart: ChartInst | null = null
let sensitivityChart: ChartInst | null = null
let rebalanceChart: ChartInst | null = null
let capacityChart: ChartInst | null = null

/** 安全初始化 ECharts */
function safeInit(
  el: HTMLElement | null | undefined,
  existing: ChartInst | null
): ChartInst | null {
  if (!el) return existing
  if (existing) existing.dispose()
  const { clientWidth, clientHeight } = el
  if (clientWidth > 0 && clientHeight > 0) {
    return echarts.init(el)
  }
  return existing
}

// ── 图表渲染器 ────────────────────────────────────────────────────────

function renderTurnoverChart(result: CostResult) {
  if (!turnoverRef.value) return
  turnoverChart = safeInit(turnoverRef.value, turnoverChart)
  if (!turnoverChart) return

  const series = result.turnover_series
  turnoverChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ name?: string; value?: number }>) =>
        `第 ${p[0]?.name} 期: ${((p[0]?.value ?? 0) * 100).toFixed(2)}%`
    },
    grid: { left: '10%', right: '4%', top: '10%', bottom: '15%' },
    xAxis: { type: 'category', data: series.map((_, i) => i + 1), name: '期数' },
    yAxis: {
      type: 'value',
      name: '换手率',
      axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%` }
    },
    series: [
      {
        type: 'bar',
        data: series,
        itemStyle: { color: getCssVar('--art-info') || '#3b82f6', borderRadius: [3, 3, 0, 0] }
      }
    ]
  })
}

function renderNetReturnChart(result: CostResult) {
  if (!netReturnRef.value) return
  netReturnChart = safeInit(netReturnRef.value, netReturnChart)
  if (!netReturnChart) return

  const gross = result.gross_return_annualized
  const net = result.net_return_annualized
  const cost = gross - net

  netReturnChart.setOption({
    tooltip: {
      trigger: 'axis',
      formatter: (p: Array<{ seriesName?: string; value?: number }>) =>
        `${p[0]?.seriesName}: ${((p[0]?.value ?? 0) * 100).toFixed(2)}%`
    },
    grid: { left: '12%', right: '4%', top: '10%', bottom: '15%' },
    xAxis: { type: 'category', data: ['毛收益', '交易成本', '净收益'] },
    yAxis: {
      type: 'value',
      name: '年化收益',
      axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%` }
    },
    series: [
      {
        type: 'bar',
        data: [
          { value: gross, itemStyle: { color: getCssVar('--chart-8') || '#6366f1' } },
          { value: cost, itemStyle: { color: getCssVar('--art-error') || '#ef4444' } },
          { value: net, itemStyle: { color: net >= 0 ? '#22c55e' : '#ef4444' } }
        ],
        barWidth: '40%',
        label: {
          show: true,
          position: 'top',
          formatter: (p: { value: number }) => `${(p.value * 100).toFixed(2)}%`,
          fontSize: 11
        }
      }
    ]
  })
}

function renderSensitivityChart(result: CostResult) {
  if (!sensitivityRef.value) return
  sensitivityChart = safeInit(sensitivityRef.value, sensitivityChart)
  if (!sensitivityChart) return

  const sens = result.cost_sensitivity
  if (!sens) return

  const heatData: [number, number, number][] = []
  for (let i = 0; i < sens.slippages.length; i++) {
    for (let j = 0; j < sens.commissions.length; j++) {
      heatData.push([j, i, sens.net_returns[i][j]])
    }
  }

  sensitivityChart.setOption({
    tooltip: {
      position: 'top',
      formatter: (p: { value: [number, number, number] }) =>
        `手续费 ${sens.commissions[p.value[0]]} × 滑点 ${sens.slippages[p.value[1]]}: 净收益 ${(p.value[2] * 100).toFixed(2)}%`
    },
    grid: { left: '15%', right: '12%', top: '8%', bottom: '20%' },
    xAxis: {
      type: 'category',
      data: sens.commissions,
      name: '手续费',
      nameLocation: 'middle',
      nameGap: 28
    },
    yAxis: {
      type: 'category',
      data: sens.slippages,
      name: '滑点',
      nameLocation: 'middle',
      nameGap: 50
    },
    visualMap: {
      min: -0.3,
      max: 0.3,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      inRange: { color: ['#ef4444', '#fef2f2', '#22c55e'] }
    },
    series: [
      {
        type: 'heatmap',
        data: heatData,
        label: {
          show: true,
          fontSize: 10,
          formatter: (p: { value: [number, number, number] }) => `${(p.value[2] * 100).toFixed(1)}%`
        }
      }
    ]
  })
}

function renderRebalanceChart(result: CostResult) {
  if (!rebalanceRef.value) return
  rebalanceChart = safeInit(rebalanceRef.value, rebalanceChart)
  if (!rebalanceChart) return

  const opt = result.rebalance_optimization
  if (!opt) return

  const labels = opt.frequencies.map((f) => f.label)
  const grossData = opt.frequencies.map((f) => f.gross)
  const costData = opt.frequencies.map((f) => f.cost)
  const netData = opt.frequencies.map((f) => f.net)

  rebalanceChart.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { data: ['毛收益', '成本', '净收益'], top: 0 },
    grid: { left: '10%', right: '4%', top: '14%', bottom: '12%' },
    xAxis: { type: 'category', data: labels },
    yAxis: { type: 'value', axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%` } },
    series: [
      {
        name: '毛收益',
        type: 'bar',
        data: grossData,
        itemStyle: { color: getCssVar('--chart-8') || '#6366f1' }
      },
      {
        name: '成本',
        type: 'bar',
        data: costData,
        itemStyle: { color: getCssVar('--art-error') || '#ef4444' }
      },
      {
        name: '净收益',
        type: 'bar',
        data: netData,
        itemStyle: { color: getCssVar('--art-success') || '#22c55e' },
        label: {
          show: true,
          position: 'top',
          formatter: (p: { value: number }) => `${(p.value * 100).toFixed(1)}%`,
          fontSize: 10
        }
      }
    ]
  })
}

function renderCapacityChart(result: CostResult) {
  if (!capacityRef.value) return
  capacityChart = safeInit(capacityRef.value, capacityChart)
  if (!capacityChart) return

  const capital = result.capital
  const capacity = result.capacity_rmb

  capacityChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: '15%', right: '4%', top: '10%', bottom: '15%' },
    xAxis: { type: 'category', data: ['当前资金', '策略容量'] },
    yAxis: {
      type: 'value',
      axisLabel: {
        formatter: (v: number) =>
          v >= 1e8 ? `${(v / 1e8).toFixed(1)}亿` : v >= 1e4 ? `${(v / 1e4).toFixed(0)}万` : `${v}`
      }
    },
    series: [
      {
        type: 'bar',
        data: [
          { value: capital, itemStyle: { color: getCssVar('--art-info') || '#3b82f6' } },
          { value: capacity, itemStyle: { color: '#a855f7' } }
        ],
        barWidth: '35%',
        label: {
          show: true,
          position: 'top',
          formatter: (p: { value: number }) =>
            p.value >= 1e8
              ? `¥${(p.value / 1e8).toFixed(1)}亿`
              : p.value >= 1e4
                ? `¥${(p.value / 1e4).toFixed(0)}万`
                : `¥${p.value}`,
          fontSize: 11
        }
      }
    ]
  })
}

// ── 公开 API ──────────────────────────────────────────────────────────

export function renderAllCharts(result: CostResult | null) {
  if (!result) return
  nextTick(() => {
    renderTurnoverChart(result)
    renderNetReturnChart(result)
  })
}

export function renderCollapseCharts(result: CostResult | null, opened: string[]) {
  if (!result) return
  nextTick(() => {
    if (opened.includes('sensitivity')) renderSensitivityChart(result)
    if (opened.includes('rebalance')) renderRebalanceChart(result)
    if (opened.includes('capacity')) renderCapacityChart(result)
  })
}

// ── ResizeObserver ────────────────────────────────────────────────────
let resizeObserver: ResizeObserver | null = null

export function setupResizeObserver(containerSelector: string) {
  resizeObserver = new ResizeObserver(() => {
    turnoverChart?.resize()
    netReturnChart?.resize()
    sensitivityChart?.resize()
    rebalanceChart?.resize()
    capacityChart?.resize()
  })
  const el = document.querySelector(containerSelector)
  if (el) resizeObserver.observe(el)
}

export function disposeCharts() {
  resizeObserver?.disconnect()
  turnoverChart?.dispose()
  netReturnChart?.dispose()
  sensitivityChart?.dispose()
  rebalanceChart?.dispose()
  capacityChart?.dispose()
}
