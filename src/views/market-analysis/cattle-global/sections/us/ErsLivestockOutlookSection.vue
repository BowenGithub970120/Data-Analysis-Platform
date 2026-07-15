<!--
  ErsLivestockOutlookSection — USDA ERS Livestock Outlook 牛肉展望折线图

  展示产量/消费/出口/进口/价格的预测与实际数据。
  预测值用虚线，实际值用实线。
  数据由 usa-extended-aggregator 拉取后传入。
-->
<template>
  <ChartTableCard
    title="牛肉供需展望（USDA ERS）"
    :meta="{
      frequency: '年度+季度',
      source: 'USDA ERS Livestock, Dairy, and Poultry Outlook',
      unit: '百万磅 / $/cwt'
    }"
    :option="chartOption"
    height="420px"
  />
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { ErsLivestockOutlookPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'ErsLivestockOutlookSection' })

  const props = defineProps<{
    data: ErsLivestockOutlookPoint[]
  }>()

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 category 分组，每组内按年份排序
    const groups = new Map<string, { year: number; value: number; isForecast: boolean }[]>()
    for (const p of props.data) {
      const cat = p.category
      if (!groups.has(cat)) groups.set(cat, [])
      groups.get(cat)!.push({ year: p.year, value: p.value, isForecast: p.is_forecast })
    }

    // 排序每组数据
    for (const [, arr] of groups) {
      arr.sort((a, b) => a.year - b.year)
    }

    const categories = Array.from(groups.keys()).sort()
    const allYears = Array.from(new Set(props.data.map((p) => p.year))).sort()
    const colors = ['#3b82f6', '#ef4444', '#10b981', '#f59e0b', '#8b5cf6', '#06b6d4']

    const series: any[] = []
    categories.forEach((cat, idx) => {
      const points = groups.get(cat)!
      // 实际值系列（实线）
      const actualData = allYears.map((yr) => {
        const pt = points.find((p) => p.year === yr && !p.isForecast)
        return pt ? pt.value : null
      })
      if (actualData.some((v) => v !== null)) {
        series.push({
          name: `${cat}（实际）`,
          type: 'line',
          data: actualData,
          smooth: true,
          symbol: 'circle',
          symbolSize: 4,
          lineStyle: { width: 2, color: colors[idx % colors.length] },
          itemStyle: { color: colors[idx % colors.length] }
        })
      }
      // 预测值系列（虚线）
      const forecastData = allYears.map((yr) => {
        const pt = points.find((p) => p.year === yr && p.isForecast)
        return pt ? pt.value : null
      })
      if (forecastData.some((v) => v !== null)) {
        series.push({
          name: `${cat}（预测）`,
          type: 'line',
          data: forecastData,
          smooth: true,
          symbol: 'diamond',
          symbolSize: 4,
          lineStyle: { width: 2, color: colors[idx % colors.length], type: 'dashed' },
          itemStyle: { color: colors[idx % colors.length] }
        })
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(allYears.map(String))
      },
      legend: {
        type: 'scroll',
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', top: 50, containLabel: true },
      xAxis: {
        type: 'category',
        data: allYears.map(String),
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })
</script>
