<!--
  FuturesSpreadChart — 期货价差分析图

  双线折线图（品种1 + 品种2）+ 价差柱状图。
-->
<template>
  <div ref="chartRef" class="futures-spread-chart" />
</template>

<script setup lang="ts">
  import { ref, watch, onMounted, onBeforeUnmount } from 'vue'
  import * as echarts from 'echarts/core'
  import { BarChart, LineChart } from 'echarts/charts'
  import {
    TitleComponent,
    TooltipComponent,
    LegendComponent,
    GridComponent,
    DataZoomComponent,
    DataZoomInsideComponent,
    DataZoomSliderComponent
  } from 'echarts/components'
  import { CanvasRenderer } from 'echarts/renderers'
  import type { EChartsCoreOption } from 'echarts/core'

  echarts.use([
    BarChart,
    LineChart,
    TitleComponent,
    TooltipComponent,
    LegendComponent,
    GridComponent,
    DataZoomComponent,
    DataZoomInsideComponent,
    DataZoomSliderComponent,
    CanvasRenderer
  ])

  defineOptions({ name: 'FuturesSpreadChart' })

  const props = defineProps<{
    option: EChartsCoreOption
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

    resizeObserver = new ResizeObserver(() => chart?.resize())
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

  onMounted(() => initChart())
  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    chart?.dispose()
    chart = null
  })
</script>

<style scoped lang="scss">
  .futures-spread-chart {
    width: 100%;
    height: 350px;
    min-height: 280px;
  }
</style>
