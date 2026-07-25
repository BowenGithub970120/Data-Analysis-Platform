<template>
  <ErrorBoundary fallback-title="交易信号图表加载失败">
    <div ref="chartRef" class="quant-chart"></div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  // @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
  import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'

  interface TradeMarker {
    name: string
    value: number
    xAxis: number
    yAxis: number
    symbol: string
    symbolRotate: number
    symbolSize: number
    itemStyle: { color: string }
    label: {
      show: boolean
      formatter: string
      position: string
      color: string
      fontSize: number
      fontWeight: number
    }
  }

  const props = defineProps<{
    kline: Array<{ date: string; open: number; close: number; low: number; high: number }>
    trades?: Array<{ date?: string; side?: string; price?: number }>
  }>()

  const chartRef = ref<HTMLDivElement | null>(null)
  let chart: echarts.ECharts | null = null

  const option = computed(() => {
    const kline = props.kline || []
    const trades = props.trades || []
    const xAxis = kline.map((item) => item.date)
    const seriesData = kline.map((item) => [item.open, item.close, item.low, item.high])
    const markers = trades
      .map((trade) => {
        const tradeDate = String(trade.date || '')
        const index = xAxis.indexOf(tradeDate)
        if (index < 0 || trade.price == null) return null
        const isBuy = trade.side === 'buy'
        return {
          name: isBuy ? '买点' : '卖点',
          value: Number(trade.price),
          xAxis: index,
          yAxis: Number(trade.price),
          symbol: isBuy ? 'triangle' : 'triangle',
          symbolRotate: isBuy ? 0 : 180,
          symbolSize: 16,
          itemStyle: { color: isBuy ? 'var(--art-error)' : 'var(--art-success)' },
          label: {
            show: true,
            formatter: isBuy ? '买' : '卖',
            position: isBuy ? 'top' : 'bottom',
            color: isBuy ? 'var(--art-error)' : 'var(--art-success)',
            fontSize: 11,
            fontWeight: 700
          }
        }
      })
      .filter(Boolean)

    return {
      animation: false,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross' }
      },
      legend: {
        top: 0,
        data: ['K线', '买卖点']
      },
      grid: { left: 40, right: 20, top: 32, bottom: 70 },
      xAxis: {
        type: 'category',
        data: xAxis,
        boundaryGap: true,
        axisLine: { onZero: false },
        min: 'dataMin',
        max: 'dataMax'
      },
      yAxis: { scale: true, type: 'value' },
      dataZoom: [
        {
          type: 'inside',
          xAxisIndex: [0],
          start: xAxis.length > 120 ? 60 : 0,
          end: 100,
          zoomOnMouseWheel: 'shift',
          moveOnMouseMove: true,
          moveOnMouseWheel: true
        },
        {
          type: 'slider',
          xAxisIndex: [0],
          bottom: 18,
          height: 22,
          start: xAxis.length > 120 ? 60 : 0,
          end: 100
        }
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: seriesData,
          itemStyle: {
            color: 'var(--art-error)',
            color0: 'var(--art-success)',
            borderColor: 'var(--art-error)',
            borderColor0: 'var(--art-success)'
          },
          markPoint: {
            symbolKeepAspect: true,
            data: markers as TradeMarker[]
          }
        },
        {
          name: '买卖点',
          type: 'scatter',
          data: markers.map((marker: TradeMarker) => [xAxis[marker.xAxis], marker.yAxis]),
          symbolSize: 0,
          tooltip: { show: false }
        }
      ]
    }
  })

  const render = async () => {
    await nextTick()
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)
    requestAnimationFrame(() => {
      chart?.setOption(option.value, true)
      chart?.resize()
    })
  }

  watch(
    option,
    () => {
      void render()
    },
    { deep: true }
  )

  onMounted(() => {
    void render()
    window.addEventListener('resize', render)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', render)
    chart?.dispose()
    chart = null
  })
</script>

<style scoped lang="scss">
  .quant-chart {
    width: 100%;
    min-height: 320px;
  }
</style>
