<template>
  <ErrorBoundary fallback-title="回撤图表加载失败">
    <div ref="chartRef" class="quant-chart"></div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'

  const props = defineProps<{
    points: Array<{ date: string; drawdown: number }>
  }>()

  const chartRef = ref<HTMLDivElement | null>(null)
  let chart: echarts.ECharts | null = null

  const option = computed(() => ({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 24, bottom: 32 },
    xAxis: { type: 'category', data: (props.points || []).map((item) => item.date) },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    series: [
      {
        type: 'line',
        smooth: true,
        showSymbol: false,
        data: (props.points || []).map((item) => Number(item.drawdown || 0) * 100),
        areaStyle: { color: 'rgba(239, 68, 68, 0.24)' },
        lineStyle: { color: 'var(--art-error)', width: 2 }
      }
    ]
  }))

  const render = async () => {
    await nextTick()
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)
    requestAnimationFrame(() => {
      chart?.setOption(option.value, true)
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
    min-height: 280px;
  }
</style>
