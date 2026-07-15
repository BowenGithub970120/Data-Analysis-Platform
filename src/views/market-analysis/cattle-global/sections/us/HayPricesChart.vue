<!--
  HayPricesChart — 干草价格折线图 (T03 P1)

  展示按干草类型（Alfalfa/Other Hay 等）分组的折线图。
  数据由父组件 UsaMarketDepthSection 预处理后传入。
-->
<template>
  <ChartTableCard
    title="干草价格（$/ton，按类型）"
    :meta="{ frequency: '周度', source: 'USDA AMS MARS', unit: '$/ton' }"
    :option="chartOption"
    height="380px"
  />
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { HayPricePoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'HayPricesChart' })

  const props = defineProps<{
    data: HayPricePoint[]
  }>()

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 hay_type 分组
    const groups = new Map<string, Map<string, { sum: number; count: number }>>()
    for (const point of props.data) {
      const ht = point.hay_type || 'Unknown'
      if (!groups.has(ht)) {
        groups.set(ht, new Map())
      }
      const dateMap = groups.get(ht)!
      const date = point.report_date
      if (!dateMap.has(date)) {
        dateMap.set(date, { sum: 0, count: 0 })
      }
      const agg = dateMap.get(date)!
      agg.sum += point.price_dollars_per_ton
      agg.count += 1
    }

    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()
    const hayTypes = Array.from(groups.keys()).sort()
    const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6']

    const series = hayTypes.map((ht, idx) => {
      const dateMap = groups.get(ht)!
      const data = allDates.map((d) => {
        const agg = dateMap.get(d)
        if (!agg || agg.count === 0) return null
        return +(agg.sum / agg.count).toFixed(2)
      })
      return {
        name: ht,
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: colors[idx % colors.length] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(allDates)
      },
      legend: {
        data: hayTypes,
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '$/ton',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })
</script>
