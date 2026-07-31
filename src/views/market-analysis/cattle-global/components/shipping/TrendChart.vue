<!--
  TrendChart — 运价趋势图

  使用 ECharts 展示选中路线的历史运价走势。
  支持多路线对比，时间轴横轴，指数值纵轴，图例可点击切换。
-->
<template>
  <div class="shipping-trend-chart">
    <div v-if="loading" class="shipping-trend-chart__loading">
      <el-skeleton :rows="3" animated />
    </div>
    <div v-else-if="!hasData" class="shipping-trend-chart__empty"> 暂无趋势数据 </div>
    <div v-else ref="chartRef" class="shipping-trend-chart__canvas" />
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
  import * as echarts from 'echarts/core'
  import { LineChart } from 'echarts/charts'
  import {
    TitleComponent,
    TooltipComponent,
    LegendComponent,
    GridComponent,
    DataZoomComponent
  } from 'echarts/components'
  import { CanvasRenderer } from 'echarts/renderers'
  import type { EChartsCoreOption } from 'echarts/core'
  import type { ShippingPrice, ShippingRoute } from '@/types/shipping'
  import { formatXAxisDate, makeTooltipFormatter } from '@/utils/cattle-global/date-format'

  echarts.use([
    LineChart,
    TitleComponent,
    TooltipComponent,
    LegendComponent,
    GridComponent,
    DataZoomComponent,
    CanvasRenderer
  ])

  defineOptions({ name: 'ShippingTrendChart' })

  const props = defineProps<{
    prices: ShippingPrice[]
    routes: ShippingRoute[]
    loading?: boolean
  }>()

  const chartRef = ref<HTMLElement | null>(null)
  let chart: echarts.ECharts | null = null
  let resizeObserver: ResizeObserver | null = null

  const hasData = computed(() => props.prices.length > 0)

  // 按 routeId 分组，构建 series
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.prices.length) return null

    // 按 routeId 分组
    const grouped = new Map<number, ShippingPrice[]>()
    for (const p of props.prices) {
      if (!grouped.has(p.routeId)) grouped.set(p.routeId, [])
      grouped.get(p.routeId)!.push(p)
    }

    // 收集所有日期（排序去重）
    const dateSet = new Set<string>()
    for (const p of props.prices) dateSet.add(p.priceDate)
    const dates = Array.from(dateSet).sort()

    // 构建 series
    const colors = [
      '#5b8def',
      '#22c55e',
      '#ef4444',
      '#f59e0b',
      '#8b5cf6',
      '#ec4899',
      '#06b6d4',
      '#84cc16',
      '#f97316',
      '#6366f1'
    ]

    const series: Record<string, unknown>[] = []
    let idx = 0
    for (const [routeId, items] of grouped) {
      const sorted = items.sort((a, b) => a.priceDate.localeCompare(b.priceDate))
      const dateToValue = new Map(sorted.map((p) => [p.priceDate, p.indexValue]))

      series.push({
        name: sorted[0]?.routeName || `航线${routeId}`,
        type: 'line',
        data: dates.map((d) => dateToValue.get(d) ?? null),
        smooth: true,
        symbol: 'circle',
        symbolSize: 4,
        lineStyle: { width: 2 },
        itemStyle: { color: colors[idx % colors.length] }
      })
      idx++
    }

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--default-border, #ebeef5)',
        textStyle: { color: 'var(--text-primary, #303133)', fontSize: 12 },
        formatter: makeTooltipFormatter(dates)
      },
      legend: {
        type: 'scroll',
        bottom: 0,
        textStyle: { color: 'var(--text-secondary, #606266)', fontSize: 12 }
      },
      grid: { left: 50, right: 20, top: 20, bottom: 40 },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          color: 'var(--text-muted, #909399)',
          fontSize: 11,
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        axisLine: { lineStyle: { color: 'var(--default-border, #ebeef5)' } }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: 'var(--text-muted, #909399)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--default-border, #ebeef5)', type: 'dashed' } }
      },
      series,
      dataZoom: [
        { type: 'inside', start: 0, end: 100 },
        { type: 'slider', bottom: 28, height: 16 }
      ]
    }
  })

  function initChart() {
    const el = chartRef.value
    if (!el || el.clientWidth <= 0) return

    if (chart) chart.dispose()
    chart = echarts.init(el)

    const opt = chartOption.value
    if (opt) chart.setOption(opt, true)

    resizeObserver = new ResizeObserver(() => chart?.resize())
    resizeObserver.observe(el)
  }

  watch(
    chartOption,
    (opt) => {
      if (chart && !chart.isDisposed() && opt) {
        chart.setOption(opt, true)
      }
    },
    { deep: true }
  )

  onMounted(() => {
    if (hasData.value) initChart()
  })

  // 数据就绪后初始化
  watch(hasData, (ready) => {
    if (ready) initChart()
  })

  onBeforeUnmount(() => {
    resizeObserver?.disconnect()
    chart?.dispose()
    chart = null
  })
</script>

<style scoped lang="scss">
  .shipping-trend-chart {
    width: 100%;
  }

  .shipping-trend-chart__loading,
  .shipping-trend-chart__empty {
    padding: 16px;
    font-size: 13px;
    color: var(--text-muted, #909399);
    text-align: center;
  }

  .shipping-trend-chart__canvas {
    width: 100%;
    height: 360px;
    min-height: 280px;
  }
</style>
