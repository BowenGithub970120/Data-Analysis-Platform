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

  /** 渲染 IC 衰减图 */
  function renderChart() {
    if (!chartRef.value || props.icSeries.length === 0) return
    chart = safeInit()
    if (!chart) return

    const maxLag = Math.min(20, Math.floor(props.icSeries.length / 2))
    const lags: number[] = []
    const decayValues: number[] = []

    for (let lag = 1; lag <= maxLag; lag++) {
      const series1 = props.icSeries.slice(0, props.icSeries.length - lag)
      const series2 = props.icSeries.slice(lag)
      if (series1.length < 5) break

      const mean1 = series1.reduce((a, b) => a + b, 0) / series1.length
      const mean2 = series2.reduce((a, b) => a + b, 0) / series2.length
      let num = 0
      let den1 = 0
      let den2 = 0
      for (let i = 0; i < series1.length; i++) {
        const d1 = series1[i] - mean1
        const d2 = series2[i] - mean2
        num += d1 * d2
        den1 += d1 * d1
        den2 += d2 * d2
      }
      const denom = Math.sqrt(den1 * den2)
      const autocorr = denom > 0 ? num / denom : 0

      lags.push(lag)
      decayValues.push(Math.abs(autocorr))
    }

    chart.setOption({
      tooltip: {
        trigger: 'axis',
        formatter: (p: Array<{ name?: string; value?: number }>) =>
          `Lag ${p[0]?.name}: ${(p[0]?.value ?? 0).toFixed(4)}`
      },
      grid: { left: '10%', right: '8%', top: '10%', bottom: '15%' },
      xAxis: { type: 'category', data: lags, name: 'Lag' },
      yAxis: {
        type: 'value',
        name: '|自相关|',
        axisLabel: { formatter: (v: number) => v.toFixed(2) }
      },
      series: [
        {
          type: 'bar',
          data: decayValues,
          itemStyle: { color: getCssVar('--chart-4') || '#8b5cf6' }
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

  defineOptions({ name: 'IcDecayChart' })
</script>
