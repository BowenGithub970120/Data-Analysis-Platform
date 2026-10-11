/**
 * useBacktestCharts
 * 职责：回测图表的可视化数据序列计算；渲染逻辑委托给 useMultiChart
 */
import { computed, ref, nextTick } from 'vue'
import { getCssVar } from '@/utils/ui'
import type { ComputedRef, Ref } from 'vue'
import type { BacktestResult } from '@/types/quant-analysis'
import type { Trade } from '@/api/quant/backtrader'
import { useQuantSharedStore } from '@/store/modules/quant-shared'
import { useMultiChart } from '@/composables'

// 图表名称常量
const CHART_NAMES = [
  'tradePnl',
  'tradeHolding',
  'tradeSide',
  'tradeMonthly',
  'compare',
  'optimization',
  'tradeSignalOverlay'
] as const

/** K线数据项 */
export interface KlineItem {
  time: string
  date?: string
  open: number
  close: number
  high: number
  low: number
}
/** 图表序列项 */
interface ChartSeriesItem {
  name: string
  data: number[]
  color: string
  lineWidth: number
  showAreaColor: boolean
  smooth: boolean
}
/** 交易标记 */
interface TradeMarker {
  coord: [string, number]
  value: string
  symbolRotate: number
  itemStyle: { color: string }
  label: { color: string; fontWeight: number; formatter: string }
}

export function useBacktestCharts(
  latestBacktestResult: ComputedRef<BacktestResult | null>,
  tradeList: Ref<Trade[]>,
  safeTimestamps: ComputedRef<string[]>,
  safeEquityCurve: ComputedRef<number[]>,
  benchmarkEquityCurve: ComputedRef<number[]>,
  activeResultTab: Ref<string>,
  showCompareDialog: Ref<boolean>
) {
  const sharedStore = useQuantSharedStore()
  const sharedBacktestParams = computed(() => sharedStore.sharedBacktestParams)

  // ── 多图表生命周期管理（委托给 useMultiChart） ─────────────────────
  const { chartRefs, updateChart, resizeAll, disposeAll } = useMultiChart([...CHART_NAMES])

  // 导出各 DOM ref（模板绑定用）
  const tradePnlChartRef = chartRefs.tradePnl
  const tradeHoldingChartRef = chartRefs.tradeHolding
  const tradeSideChartRef = chartRefs.tradeSide
  const tradeMonthlyChartRef = chartRefs.tradeMonthly
  const compareChartRef = chartRefs.compare
  const optimizationChartRef = chartRefs.optimization
  const tradeSignalOverlayRef = chartRefs.tradeSignalOverlay

  // ── 可视化数据序列（业务逻辑，保持不变）──────────────────────────
  const visualizationSeries = computed(() => {
    const result = latestBacktestResult.value
    if (!result) {
      return {
        timestamps: [] as string[],
        strategyEquity: [] as number[],
        benchmarkEquity: [] as number[],
        capitalCurve: [] as number[],
        positionPnlCurve: [] as number[],
        tradeMarkers: [] as TradeMarker[],
        klineData: [] as KlineItem[]
      }
    }

    const meta: Record<string, unknown> = result.meta ?? {}
    const summary: Record<string, unknown> = result.summary ?? {}
    const rawKline = Array.isArray(meta.kline)
      ? (meta.kline as KlineItem[])
      : Array.isArray(summary.kline)
        ? (summary.kline as KlineItem[])
        : []

    const klineData: KlineItem[] = rawKline
      .map((item: KlineItem) => ({
        time: String(item?.date ?? item?.time ?? ''),
        open: Number(item?.open ?? 0),
        close: Number(item?.close ?? 0),
        high: Number(item?.high ?? 0),
        low: Number(item?.low ?? 0)
      }))
      .filter((item: KlineItem) => item.time !== '')

    const timestamps =
      safeTimestamps.value.length > 0
        ? safeTimestamps.value
        : klineData.map((item: KlineItem) => item.time)

    const strategyEquityRaw = safeEquityCurve.value.length
      ? safeEquityCurve.value
      : Array.from({ length: timestamps.length }, (_, i) => i + 1)
    const strategyEquity =
      timestamps.length && strategyEquityRaw.length !== timestamps.length
        ? strategyEquityRaw.slice(0, timestamps.length)
        : strategyEquityRaw

    const benchmarkEquityRaw = benchmarkEquityCurve.value.length ? benchmarkEquityCurve.value : []
    const benchmarkEquity =
      timestamps.length && benchmarkEquityRaw.length !== timestamps.length
        ? benchmarkEquityRaw.slice(0, timestamps.length)
        : benchmarkEquityRaw

    const initialCapital =
      Number(meta.initialCapital ?? meta.initial_capital ?? summary.initial_capital) ||
      sharedBacktestParams.value.initialCapital ||
      strategyEquity[0] ||
      0

    const capitalCurve = strategyEquity.map((v) => Number(v || 0))
    const positionPnlCurve = capitalCurve.map((v) => Number((v - initialCapital).toFixed(4)))

    const priceMap = new Map(klineData.map((item: KlineItem) => [item.time, item.close]))
    const buyColor = getCssVar('--el-color-danger') || '#ef4444'
    const sellColor = getCssVar('--el-color-success') || '#22c55e'
    const tradeMarkers: TradeMarker[] = tradeList.value
      .map((trade) => {
        const time = String(trade.date || '')
        const close = priceMap.get(time)
        if (!time || close === undefined) return null
        const isBuy = trade.side === 'buy'
        return {
          coord: [time, close] as [string, number],
          value: isBuy ? '买' : '卖',
          symbolRotate: isBuy ? 0 : 180,
          itemStyle: { color: isBuy ? buyColor : sellColor },
          label: {
            color: isBuy ? buyColor : sellColor,
            fontWeight: 700,
            formatter: `${isBuy ? '开仓' : '平仓'} @ ${Number(trade.price || 0).toFixed(2)}`
          }
        }
      })
      .filter((v): v is TradeMarker => v !== null)

    return {
      timestamps,
      strategyEquity,
      benchmarkEquity,
      capitalCurve,
      positionPnlCurve,
      tradeMarkers,
      klineData
    }
  })

  const equityCompareChartData = computed(() => {
    const strategyColor = getCssVar('--el-color-primary') || '#3b82f6'
    const benchmarkColor = getCssVar('--art-warning') || '#f59e0b'
    const list: ChartSeriesItem[] = [
      {
        name: '策略净值',
        data: visualizationSeries.value.strategyEquity,
        color: strategyColor,
        lineWidth: 3,
        showAreaColor: true,
        smooth: true
      }
    ]
    if (visualizationSeries.value.benchmarkEquity.length) {
      list.push({
        name: latestBacktestResult.value?.benchmarkSymbol || '基准收益',
        data: visualizationSeries.value.benchmarkEquity,
        color: benchmarkColor,
        lineWidth: 2,
        showAreaColor: false,
        smooth: true
      })
    }
    return list
  })

  const capitalTrendChartData = computed(() => [
    {
      name: '账户资金',
      data: visualizationSeries.value.capitalCurve,
      color: getCssVar('--art-success') || '#22c55e',
      lineWidth: 3,
      showAreaColor: true,
      smooth: true
    }
  ])

  const positionPnlChartData = computed(() => [
    {
      name: '持仓盈亏',
      data: visualizationSeries.value.positionPnlCurve,
      color: getCssVar('--art-danger') || '#ef4444',
      lineWidth: 3,
      showAreaColor: true,
      smooth: true
    }
  ])

  const tradeSignalKline = computed(() =>
    visualizationSeries.value.klineData.map((item) => ({
      date: item.time,
      open: item.open,
      close: item.close,
      low: item.low,
      high: item.high
    }))
  )

  const tradeSignalTrades = computed(() =>
    tradeList.value.map((trade) => ({
      date: String(trade.date || ''),
      side: String(trade.side || ''),
      price: Number(trade.price || 0)
    }))
  )

  // ── 图表渲染（使用 useMultiChart 更新图表实例）────────────────────

  const renderTradeSignalOverlay = () => {
    // 空图表占位，后续有数据时覆盖
    updateChart('tradeSignalOverlay', {})
  }

  const renderTradePnlChart = () => {
    if (!tradePnlChartRef.value) return
    const sorted = [...tradeList.value].map((item) => Number(item.pnl || 0)).sort((a, b) => a - b)
    updateChart(
      'tradePnl',
      {
        tooltip: { trigger: 'axis' },
        grid: { left: 30, right: 12, top: 20, bottom: 24 },
        xAxis: { type: 'category', data: sorted.map((_, i) => i + 1) },
        yAxis: { type: 'value' },
        series: [
          {
            type: 'bar',
            data: sorted,
            itemStyle: {
              color: (params: { value: number }) => (params.value >= 0 ? '#16a34a' : '#dc2626')
            }
          }
        ]
      },
      true
    )
  }

  const renderTradeHoldingChart = () => {
    if (!tradeHoldingChartRef.value || !tradeList.value.length) return
    const values = tradeList.value.map((item) => Number(item.holding_days || 0))
    updateChart(
      'tradeHolding',
      {
        tooltip: { trigger: 'axis' },
        grid: { left: 30, right: 12, top: 20, bottom: 24 },
        xAxis: { type: 'category', data: values.map((_, i) => i + 1) },
        yAxis: { type: 'value' },
        series: [
          {
            type: 'line',
            smooth: true,
            data: values,
            areaStyle: { color: 'rgba(59,130,246,0.15)' },
            lineStyle: { color: getCssVar('--art-info') || '#3b82f6' }
          }
        ]
      },
      true
    )
  }

  const renderTradeSideChart = () => {
    if (!tradeSideChartRef.value || !tradeList.value.length) return
    const buy = tradeList.value.filter((item) => item.side === 'buy').length
    const sell = tradeList.value.filter((item) => item.side === 'sell').length
    updateChart(
      'tradeSide',
      {
        tooltip: { trigger: 'item' },
        series: [
          {
            type: 'pie',
            radius: ['48%', '72%'],
            label: { color: '#64748b' },
            data: [
              {
                name: '买入',
                value: buy,
                itemStyle: { color: getCssVar('--art-success') || '#22c55e' }
              },
              { name: '卖出', value: sell, itemStyle: { color: '#f97316' } }
            ]
          }
        ]
      },
      true
    )
  }

  const renderTradeMonthlyChart = () => {
    if (!tradeMonthlyChartRef.value || !tradeList.value.length) return
    const counts = new Map<string, number>()
    tradeList.value.forEach((item) => {
      const bucket = String(item.date || '').slice(0, 7)
      if (!bucket) return
      counts.set(bucket, (counts.get(bucket) || 0) + 1)
    })
    const xData = [...counts.keys()].sort()
    updateChart(
      'tradeMonthly',
      {
        tooltip: { trigger: 'axis' },
        grid: { left: 30, right: 12, top: 20, bottom: 36 },
        xAxis: { type: 'category', data: xData, axisLabel: { rotate: 30 } },
        yAxis: { type: 'value' },
        series: [
          {
            type: 'bar',
            data: xData.map((k) => counts.get(k) || 0),
            itemStyle: { color: getCssVar('--chart-4') || '#8b5cf6' }
          }
        ]
      },
      true
    )
  }

  // ── 对比图表 ──────────────────────────────────────────────────
  const compareResults = ref<BacktestResult[]>([])

  const renderCompareChart = () => {
    if (!compareChartRef.value || compareResults.value.length === 0) return
    const xData = compareResults.value.map((r, i) => r.stockCode || `标的${i + 1}`)
    const returnData = compareResults.value.map((r) => r.totalReturn * 100)
    const drawdownData = compareResults.value.map((r) => r.maxDrawdown * 100)
    updateChart(
      'compare',
      {
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        legend: { data: ['收益率(%)', '最大回撤(%)'], bottom: 0 },
        grid: { left: '3%', right: '4%', bottom: '15%', top: '10%', containLabel: true },
        xAxis: { type: 'category', data: xData, axisLabel: { rotate: 30 } },
        yAxis: [
          { type: 'value', name: '收益率', axisLabel: { formatter: '{value}%' } },
          { type: 'value', name: '回撤', axisLabel: { formatter: '{value}%' } }
        ],
        series: [
          {
            name: '收益率(%)',
            type: 'bar',
            data: returnData,
            itemStyle: {
              color: (params: { value: number }) => (params.value >= 0 ? '#67c23a' : '#f56c6c')
            }
          },
          {
            name: '最大回撤(%)',
            type: 'bar',
            yAxisIndex: 1,
            data: drawdownData.map((v) => Math.abs(v)),
            itemStyle: { color: '#e6a23c' }
          }
        ]
      },
      true
    )
  }

  // ── 优化图表 ──────────────────────────────────────────────────
  const renderOptimizationChart = (
    scatterData: Array<{ name: string; value: [number, number, number] }>
  ) => {
    if (!optimizationChartRef.value || !scatterData.length) return
    const sharpeValues = scatterData.map((item) => Number(item.value?.[2] || 0))
    updateChart(
      'optimization',
      {
        tooltip: {
          trigger: 'item',
          formatter: (params: { name: string; value: number[] }) => {
            const [drawdown, totalReturn, sharpe] = params.value || []
            return `${params.name}<br/>总收益：${Number(totalReturn || 0).toFixed(2)}%<br/>最大回撤：${Number(drawdown || 0).toFixed(2)}%<br/>夏普比率：${Number(sharpe || 0).toFixed(2)}`
          }
        },
        grid: { left: '5%', right: '6%', top: '10%', bottom: '10%', containLabel: true },
        xAxis: { type: 'value', name: '最大回撤(%)', axisLabel: { formatter: '{value}%' } },
        yAxis: { type: 'value', name: '总收益(%)', axisLabel: { formatter: '{value}%' } },
        visualMap: {
          dimension: 2,
          min: sharpeValues.length ? Math.min(...sharpeValues) : 0,
          max: sharpeValues.length ? Math.max(...sharpeValues) : 0,
          calculable: true,
          orient: 'horizontal',
          left: 'center',
          bottom: 0,
          text: ['夏普高', '夏普低'],
          inRange: { color: ['#f97316', '#22c55e', '#38bdf8'] }
        },
        series: [
          {
            type: 'scatter',
            symbolSize: (value: number[]) =>
              Math.max(12, Math.min(34, Math.abs(Number(value?.[2] || 0)) * 8 + 12)),
            data: scatterData,
            itemStyle: { shadowBlur: 18, shadowColor: 'rgba(15, 23, 42, 0.22)' },
            emphasis: { focus: 'series' }
          }
        ]
      },
      true
    )
  }

  // ── Tab 切换时同步渲染 ────────────────────────────────────────
  const syncActiveTabCharts = (
    scatterData: Array<{ name: string; value: [number, number, number] }>
  ) => {
    setTimeout(() => {
      nextTick(() => {
        requestAnimationFrame(() => {
          if (activeResultTab.value === 'overview') {
            renderTradeSignalOverlay()
          }
          if (activeResultTab.value === 'trade') {
            renderTradePnlChart()
            renderTradeHoldingChart()
            renderTradeSideChart()
            renderTradeMonthlyChart()
          }
          if (activeResultTab.value === 'optimization') {
            renderOptimizationChart(scatterData)
          }
          if (showCompareDialog.value) {
            renderCompareChart()
          }
          // 统一触发所有图表 resize
          resizeAll()
        })
      })
    }, 100)
  }

  // ── 销毁（委托给 useMultiChart）──────────────────────────────
  const disposeAllCharts = disposeAll

  // resizeAll 也导出为 handleWindowResize（兼容旧调用方）
  const handleWindowResize = resizeAll

  return {
    // DOM Refs
    tradePnlChartRef,
    tradeHoldingChartRef,
    tradeSideChartRef,
    tradeMonthlyChartRef,
    compareChartRef,
    optimizationChartRef,
    tradeSignalOverlayRef,
    // 可视化数据
    visualizationSeries,
    equityCompareChartData,
    capitalTrendChartData,
    positionPnlChartData,
    tradeSignalKline,
    tradeSignalTrades,
    // 对比
    compareResults,
    // 函数
    renderTradeSignalOverlay,
    renderCompareChart,
    renderOptimizationChart,
    syncActiveTabCharts,
    resizeAll,
    handleWindowResize,
    disposeAllCharts
  }
}
