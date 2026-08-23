<!--
  FuturesKlineChart — 期货K线图（candlestick + 成交量）

  使用 composable 提供 chartOption，组件只负责 ECharts 渲染。
-->
<template>
  <div ref="chartRef" class="futures-kline-chart" />
</template>

<script setup lang="ts">
  import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
  import * as echarts from 'echarts/core'
  import { CandlestickChart, BarChart, LineChart } from 'echarts/charts'
  import {
    TitleComponent,
    TooltipComponent,
    GridComponent,
    DataZoomComponent,
    DataZoomInsideComponent,
    DataZoomSliderComponent
  } from 'echarts/components'
  import { CanvasRenderer } from 'echarts/renderers'
  import type { EChartsCoreOption } from 'echarts/core'

  echarts.use([
    CandlestickChart,
    BarChart,
    LineChart,
    TitleComponent,
    TooltipComponent,
    GridComponent,
    DataZoomComponent,
    DataZoomInsideComponent,
    DataZoomSliderComponent,
    CanvasRenderer
  ])

  defineOptions({ name: 'FuturesKlineChart' })

  const props = defineProps<{
    option: EChartsCoreOption
    loading?: boolean
  }>()

  const chartRef = ref<HTMLElement | null>(null)
  let chart: echarts.ECharts | null = null
  let resizeObserver: ResizeObserver | null = null

  function initChart() {
    const el = chartRef.value
    if (!el || el.clientWidth <= 0) return

    if (chart) chart.dispose()
    chart = echarts.init(el)
    chart.setOption(props.option, true)

    resizeObserver = new ResizeObserver(() => {
      chart?.resize()
    })
    resizeObserver.observe(el)
  }

  watch(
    () => props.option,
    (opt) => {
      if (chart && !chart.isDisposed()) {
        chart.setOption(opt, true)
      }
    },
    { deep: true }
  )

  onMounted(() => {
    initChart()
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    chart?.dispose()
    chart = null
  })
</script>

<style scoped lang="scss">
  .futures-kline-chart {
    width: 100%;
    height: 400px;
    min-height: 300px;
  }
</style>
