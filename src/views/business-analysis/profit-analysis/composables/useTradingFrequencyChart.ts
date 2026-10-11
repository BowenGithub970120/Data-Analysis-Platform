/**
 * useTradingFrequencyChart.ts — 交易频次分析图表 composable
 */

import { getCssVar } from '@/utils/ui/colors'
import { ref, computed, watch, type ComputedRef } from 'vue'
import { echarts } from '@/plugins/echarts'
import {
  parseAmount,
  type BusinessTableRow,
  type EChartSeries,
  type TooltipSeriesParam,
  type FrequencyMetricPoint,
  type FrequencyMetricKey
} from './sharedChartTypes'

interface FreqParams {
  clientServiceFeeRate: number
  fundAssessmentRate: number
  avgFundOccupation: number
  annualSpreadIncome: number
  breakEvenN: number
  baseNetProfit: number
  baseRevenue: number
  baseTotalCost: number
  baseFundProfitRate: number
  c: number
}

export function useTradingFrequencyChart(
  businessData: ComputedRef<BusinessTableRow>,
  activeTab: ReturnType<typeof ref<string>>
) {
  // ─── 状态 ──────────────────────────────────────────────────

  const freqChartRef = ref<HTMLElement>()
  let freqChartInstance: echarts.ECharts | null = null

  const freqCostPerTrade = ref(500)
  const freqMaxN = ref(100)
  const freqSelectedMetrics = ref<FrequencyMetricKey[]>([
    'netProfitRate',
    'fundProfitRate',
    'grossMargin',
    'revenue'
  ])

  // ─── 计算属性 ──────────────────────────────────────────────

  const isAgentModeForFreq = computed(() => {
    return businessData.value?._formData?.sales?.businessMode === 'agent'
  })

  const freqParams = computed<FreqParams>(() => {
    const data = businessData.value
    const formData = data?._formData

    const clientServiceFeeRate = isAgentModeForFreq.value
      ? (formData?.sales?.clientServiceFeeRate ?? 0)
      : 0

    const fundAssessmentRate = formData?.settlement?.fundAssessmentRate ?? 0

    const totalFundOccupation = parseAmount(data?._details?.fundOccupation?.total ?? '0')
    const weightedAvgHoldingDays = parseAmount(data?.weightedAvgHoldingDays ?? '0')
    const avgFundOccupation =
      weightedAvgHoldingDays > 0 ? totalFundOccupation / weightedAvgHoldingDays : 0

    const spreadRate = (clientServiceFeeRate - fundAssessmentRate) / 100
    const annualSpreadIncome = spreadRate * avgFundOccupation

    const c = freqCostPerTrade.value
    const breakEvenN = c > 0 && annualSpreadIncome > 0 ? annualSpreadIncome / c : 0

    const baseNetProfit = parseAmount(data?._raw?.netProfit ?? data?.netProfit ?? '0')
    const baseRevenue = parseAmount(data?._raw?.revenueBase ?? data?.revenueBase ?? '0')
    const baseTotalCost = parseAmount(data?._raw?.totalCost ?? data?.totalCost ?? '0')
    const baseFundProfitRate = parseAmount(
      data?._raw?.fundProfitRate ?? data?.fundProfitRate ?? '0'
    )

    return {
      clientServiceFeeRate,
      fundAssessmentRate,
      avgFundOccupation,
      annualSpreadIncome,
      breakEvenN,
      baseNetProfit,
      baseRevenue,
      baseTotalCost,
      baseFundProfitRate,
      c
    }
  })

  // ─── 工具函数 ──────────────────────────────────────────────

  const freqFmt = (v: number) =>
    isFinite(v)
      ? v.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
      : '—'

  function genFreqPoints(maxN: number): number[] {
    const step = Math.max(1, Math.floor(maxN / 50))
    const pts: number[] = []
    for (let n = 0; n <= maxN; n += step) pts.push(n)
    if (pts[pts.length - 1] !== maxN) pts.push(maxN)
    return pts
  }

  function calcFreqMetrics(n: number, p: FreqParams): FrequencyMetricPoint {
    const { annualSpreadIncome, baseRevenue, baseTotalCost, baseFundProfitRate, c } = p

    const tradingCost = c * n
    const netProfit = annualSpreadIncome - tradingCost
    const netProfitRate = baseRevenue > 0 ? (netProfit / baseRevenue) * 100 : 0
    const grossMargin =
      baseRevenue > 0 ? ((baseRevenue - baseTotalCost - tradingCost) / baseRevenue) * 100 : 0
    const fundProfitRate =
      annualSpreadIncome !== 0 ? baseFundProfitRate * (netProfit / annualSpreadIncome) : 0
    const revenue = baseRevenue

    return { n, tradingCost, netProfit, netProfitRate, grossMargin, fundProfitRate, revenue }
  }

  // ─── 表格数据 ──────────────────────────────────────────────

  const freqTableRows = computed(() => {
    const p = freqParams.value
    const maxN = freqMaxN.value
    const interval = Math.max(1, Math.floor(maxN / 12))
    const pts = new Set<number>()
    for (let n = 0; n <= maxN; n += interval) pts.add(Math.round(n))
    if (p.breakEvenN > 0 && p.breakEvenN <= maxN) pts.add(Math.round(p.breakEvenN))
    pts.add(maxN)

    return [...pts]
      .sort((a, b) => a - b)
      .filter((n) => n >= 0 && n <= maxN)
      .map((n) => {
        const m = calcFreqMetrics(n, p)
        const isBreakEven = Math.abs(n - p.breakEvenN) < 0.5
        const isLoss = m.netProfit < 0
        return { ...m, isBreakEven, isLoss }
      })
  })

  // ─── 图表函数 ──────────────────────────────────────────────

  const initFreqChart = () => {
    if (!freqChartRef.value) return
    if (freqChartInstance) {
      freqChartInstance.dispose()
      freqChartInstance = null
    }
    freqChartInstance = echarts.init(freqChartRef.value)
    updateFreqChart()
  }

  const updateFreqChart = () => {
    if (!freqChartInstance) return
    const p = freqParams.value
    const maxN = freqMaxN.value
    const pts = genFreqPoints(maxN)
    const rows = pts.map((n) => calcFreqMetrics(n, p))

    const xData = pts.map(String)

    const metricColors: Record<FrequencyMetricKey, string> = {
      netProfitRate: '#4361ee',
      fundProfitRate: '#10b981',
      grossMargin: '#f59e0b',
      revenue: '#8b5cf6'
    }
    const metricNames: Record<FrequencyMetricKey, string> = {
      netProfitRate: '净利润率(%)',
      fundProfitRate: '资金利润率(%)',
      grossMargin: '毛利率(%)',
      revenue: '营业收入(元)'
    }

    const hasRevenue = freqSelectedMetrics.value.includes('revenue')
    const rateMetrics = freqSelectedMetrics.value.filter((m) => m !== 'revenue')

    const series: EChartSeries[] = []

    rateMetrics.forEach((metric) => {
      series.push({
        name: metricNames[metric],
        type: 'line',
        yAxisIndex: 0,
        data: rows.map((r) => parseFloat(r[metric].toFixed(3))),
        smooth: false,
        lineStyle: { width: 2.5, color: metricColors[metric] },
        itemStyle: { color: metricColors[metric] },
        symbol: pts.length > 40 ? 'none' : 'circle',
        symbolSize: 4
      })
    })

    if (hasRevenue) {
      series.push({
        name: metricNames['revenue'],
        type: 'bar',
        yAxisIndex: 1,
        data: rows.map((r) => r.revenue),
        barMaxWidth: 20,
        itemStyle: { color: metricColors['revenue'], opacity: 0.6 }
      })
    }

    // 盈亏平衡线 & 零轴参考线
    if (rateMetrics.length > 0 && series[0]) {
      const markLineData: Array<{
        yAxis?: number
        xAxis?: string
        label: { formatter: string; position: string }
        lineStyle: { color: string; type: 'dashed'; width: number }
      }> = [
        {
          yAxis: 0,
          label: { formatter: '盈亏线', position: 'insideEndBottom' },
          lineStyle: { color: getCssVar('--art-error') || '#ef4444', type: 'dashed', width: 1 }
        }
      ]
      if (p.breakEvenN > 0 && p.breakEvenN <= maxN) {
        markLineData.push({
          xAxis: p.breakEvenN.toFixed(1),
          label: { formatter: `n*=${p.breakEvenN.toFixed(1)}`, position: 'insideEndTop' },
          lineStyle: { color: '#f72585', type: 'dashed', width: 1.5 }
        })
      }
      series[0].markLine = {
        silent: true,
        symbol: 'none',
        data: markLineData
      }
    }

    freqChartInstance.setOption(
      {
        backgroundColor: 'transparent',
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
          formatter: (params: TooltipSeriesParam[]) => {
            const n = params[0]?.axisValue
            let html = `<div style="font-weight:700;margin-bottom:6px">交易次数：${n} 次</div>`
            params.forEach((pt: TooltipSeriesParam) => {
              const v = typeof pt.value === 'number' ? pt.value.toFixed(2) : pt.value
              const isRevenue = pt.seriesName.includes('元')
              html += `<div style="display:flex;justify-content:space-between;gap:16px;margin:3px 0">
              <span><span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${pt.color};margin-right:4px"></span>${pt.seriesName}</span>
              <b>${isRevenue ? '¥' : ''}${v}${isRevenue ? '' : '%'}</b>
            </div>`
            })
            return html
          }
        },
        legend: { top: 4, data: series.map((s) => s.name) },
        grid: { left: 60, right: hasRevenue ? 80 : 20, bottom: 50, top: 50 },
        xAxis: {
          type: 'category',
          data: xData,
          name: '年交易次数 n',
          nameLocation: 'middle',
          nameGap: 30
        },
        yAxis: [
          {
            type: 'value',
            name: '利润率 (%)',
            position: 'left',
            axisLine: { show: true },
            splitLine: { lineStyle: { type: 'dashed', color: '#eee' } }
          },
          ...(hasRevenue
            ? [
                {
                  type: 'value',
                  name: '营业收入 (元)',
                  position: 'right',
                  axisLine: { show: true },
                  splitLine: { show: false }
                }
              ]
            : [])
        ],
        dataZoom: [
          { type: 'inside', xAxisIndex: 0 },
          { type: 'slider', xAxisIndex: 0, bottom: 4, height: 20 }
        ],
        series
      },
      true
    )
  }

  // ─── 监听器 ────────────────────────────────────────────────

  watch(
    [freqCostPerTrade, freqMaxN, freqSelectedMetrics, () => businessData.value],
    () => {
      if (activeTab.value === 'tradingFreq') {
        updateFreqChart()
      }
    },
    { deep: true }
  )

  // ─── 生命周期 ──────────────────────────────────────────────

  const disposeFreqChart = () => {
    freqChartInstance?.dispose()
    freqChartInstance = null
  }

  const resizeFreqChart = () => {
    freqChartInstance?.resize()
  }

  return {
    freqChartRef,
    freqCostPerTrade,
    freqMaxN,
    freqSelectedMetrics,
    isAgentModeForFreq,
    freqParams,
    freqTableRows,
    freqFmt,
    initFreqChart,
    updateFreqChart,
    get freqChartInstance() {
      return freqChartInstance
    },
    disposeFreqChart,
    resizeFreqChart
  }
}
