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

  /** 渲染 IC 自相关图 */
  function renderChart() {
    if (!chartRef.value || props.icSeries.length === 0) return
    chart = safeInit()
    if (!chart) return

    const maxLag = Math.min(20, Math.floor(props.icSeries.length / 2))
    const lags: number[] = []
    const autocorrValues: number[] = []

    const mean = props.icSeries.reduce((a, b) => a + b, 0) / props.icSeries.length
    const variance =
      props.icSeries.reduce((acc, v) => acc + (v - mean) ** 2, 0) / props.icSeries.length

    for (let lag = 0; lag <= maxLag; lag++) {
      let sum = 0
      for (let i = 0; i < props.icSeries.length - lag; i++) {
        sum += (props.icSeries[i] - mean) * (props.icSeries[i + lag] - mean)
      }
      const acf = variance > 0 ? sum / (props.icSeries.length * variance) : 0
      lags.push(lag)
      autocorrValues.push(acf)
    }

    const confidence = 1.96 / Math.sqrt(props.icSeries.length)

    chart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: '10%', right: '8%', top: '10%', bottom: '15%' },
      xAxis: { type: 'category', data: lags, name: 'Lag' },
      yAxis: { type: 'value', name: 'ACF' },
      series: [
        {
          type: 'bar',
          data: autocorrValues,
          itemStyle: {
            color: (p: { value: number }) =>
              Math.abs(p.value) > confidence ? '#ef4444' : '#94a3b8'
          }
        },
        {
          type: 'line',
          data: new Array(lags.length).fill(confidence),
          lineStyle: { color: getCssVar('--art-warning') || '#f59e0b', type: 'dashed', width: 1 },
          symbol: 'none'
        },
        {
          type: 'line',
          data: new Array(lags.length).fill(-confidence),
          lineStyle: { color: getCssVar('--art-warning') || '#f59e0b', type: 'dashed', width: 1 },
          symbol: 'none'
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

  defineOptions({ name: 'IcAutocorrChart' })
</script>
