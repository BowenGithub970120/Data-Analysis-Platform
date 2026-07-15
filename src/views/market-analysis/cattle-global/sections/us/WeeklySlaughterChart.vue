<!--
  WeeklySlaughterChart — 周度屠宰双轴图 (T03 P1)

  展示按类别（Steers/Heifers/Cows 等）分组的屠宰头数（柱状图，左轴）
  和同比变化率（折线图，右轴）。

  数据由父组件 UsaMarketDepthSection 预处理后传入。
-->
<template>
  <ChartTableCard
    title="周度屠宰（按类别）"
    :meta="{ frequency: '周度', source: 'USDA AMS MARS', unit: '头' }"
    :option="chartOption"
    height="380px"
  />
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { WeeklySlaughterPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'WeeklySlaughterChart' })

  const props = defineProps<{
    data: WeeklySlaughterPoint[]
  }>()

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 category 分组
    const groups = new Map<string, Map<string, number>>()
    for (const point of props.data) {
      const cat = point.category || 'Unknown'
      if (!groups.has(cat)) {
        groups.set(cat, new Map())
      }
      groups.get(cat)!.set(point.report_date, point.head_count)
    }

    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()
    const categories = Array.from(groups.keys()).sort()
    const colors = ['#3b82f6', '#f59e0b', '#10b981', '#ef4444', '#8b5cf6']

    // 左侧柱状图（head_count）
    const barSeries = categories.map((cat, idx) => {
      const dateMap = groups.get(cat)!
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name: cat,
        type: 'bar' as const,
        data,
        barMaxWidth: 16,
        itemStyle: {
          color: colors[idx % colors.length],
          borderRadius: [2, 2, 0, 0]
        },
        yAxisIndex: 0
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        axisPointer: { type: 'shadow' },
        formatter: makeTooltipFormatter(allDates)
      },
      legend: {
        data: categories,
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 },
        type: 'scroll'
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
      yAxis: [
        {
          type: 'value',
          name: '头',
          nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
          axisLabel: {
            color: 'var(--text-secondary, #666)',
            fontSize: 11,
            formatter: (val: number) => {
              if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
              if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
              return val.toString()
            }
          },
          splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
        }
      ],
      series: barSeries
    } as EChartsCoreOption
  })
</script>
