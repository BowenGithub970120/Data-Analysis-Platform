<template>
  <ErrorBoundary fallback-title="收益热力图加载失败">
    <div ref="chartRef" class="quant-chart"></div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'

  const props = defineProps<{
    rows: Array<{ month?: string; values?: number[]; [key: string]: unknown }>
  }>()

  const chartRef = ref<HTMLDivElement | null>(null)
  let chart: echarts.ECharts | null = null

  const option = computed(() => {
    const rows = props.rows || []
    const years = rows.map((row) => String(row.month || '').slice(0, 4))
    const months = [
      'Jan',
      'Feb',
      'Mar',
      'Apr',
      'May',
      'Jun',
      'Jul',
      'Aug',
      'Sep',
      'Oct',
      'Nov',
      'Dec'
    ]
    const data: Array<[number, number, number]> = []

    rows.forEach((row, yIndex) => {
      const values = Array.isArray(row.values) ? row.values : []
      months.forEach((_, mIndex) => {
        data.push([mIndex, yIndex, Number(values[mIndex] || 0)])
      })
    })

    return {
      tooltip: {
        formatter: (params: Record<string, unknown>) => {
          const v = params.value as [number, number, number]
          return `${years[v[1]]} ${months[v[0]]}: ${Number(v[2]).toFixed(2)}%`
        }
      },
      grid: { left: 56, right: 24, top: 16, bottom: 36 },
      xAxis: { type: 'category', data: months },
      yAxis: { type: 'category', data: years },
      visualMap: {
        min: -20,
        max: 20,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        inRange: { color: ['var(--art-success)', 'var(--art-gray-100)', 'var(--art-error)'] }
      },
      series: [
        {
          type: 'heatmap',
          data,
          label: {
            show: true,
            formatter: (p: Record<string, unknown>) =>
              `${Number((p.value as [number, number, number])[2]).toFixed(1)}%`
          }
        }
      ]
    }
  })

  const render = async () => {
    await nextTick()
    if (!chartRef.value) return
    if (!chart) chart = echarts.init(chartRef.value)
    chart.setOption(option.value)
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
