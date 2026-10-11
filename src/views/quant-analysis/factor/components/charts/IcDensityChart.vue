<template>
  <div ref="chartRef" class="w-full" style="height: 400px" />
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'

  const props = defineProps<{
    /** IC 序列数据 */
    icSeries: number[]
  }>()

  const chartRef = ref<HTMLElement>()
  let chart: ReturnType<typeof echarts.init> | null = null

  /** 安全初始化 ECharts */
  function safeInit(): ReturnType<typeof echarts.init> | null {
    const el = chartRef.value
    if (!el) return null
    if (chart) chart.dispose()
    const { clientWidth, clientHeight } = el
    if (clientWidth > 0 && clientHeight > 0) {
      return echarts.init(el)
    }
    return null
  }

  /** 渲染 IC 密度图 */
  function renderChart() {
    if (!chartRef.value || props.icSeries.length === 0) return
    chart = safeInit()
    if (!chart) return

    const values = props.icSeries
    const min = Math.min(...values)
    const max = Math.max(...values)
    const binCount = 20
    const binWidth = (max - min) / binCount || 0.01
    const bins = new Array(binCount).fill(0)
    const binLabels: string[] = []

    for (let i = 0; i < binCount; i++) {
      binLabels.push((min + i * binWidth).toFixed(3))
    }

    for (const v of values) {
      let idx = Math.floor((v - min) / binWidth)
      if (idx >= binCount) idx = binCount - 1
      if (idx < 0) idx = 0
      bins[idx]++
    }

    chart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: '10%', right: '8%', top: '10%', bottom: '15%' },
      xAxis: { type: 'category', data: binLabels, axisLabel: { rotate: 30, fontSize: 10 } },
      yAxis: { type: 'value', name: '频次' },
      series: [
        {
          type: 'bar',
          data: bins,
          itemStyle: { color: getCssVar('--chart-8') || '#6366f1' }
        }
      ]
    })
  }

  /** 外部调用：resize */
  function resize() {
    chart?.resize()
  }

  defineExpose({ resize, render: renderChart })

  watch(
    () => props.icSeries,
    async () => {
      await nextTick()
      renderChart()
    }
  )

  onMounted(() => {
    renderChart()
  })

  onBeforeUnmount(() => {
    chart?.dispose()
    chart = null
  })

  defineOptions({ name: 'IcDensityChart' })
</script>
