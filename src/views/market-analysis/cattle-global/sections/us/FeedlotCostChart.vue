<!--
  FeedlotCostChart — 育肥成本折线图 (T03 P1)

  展示按成本类型（Total Cost of Gain 等）分组的折线图（$/head 和 $/cwt 双轴）。

  数据由父组件 UsaMarketDepthSection 预处理后传入。
-->
<template>
  <ChartTableCard
    title="育肥成本（$/head）"
    :meta="{ frequency: '周度', source: 'USDA AMS MARS', unit: '$/head' }"
    :option="chartOption"
    height="380px"
  />
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { FeedlotCostPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'FeedlotCostChart' })

  const props = defineProps<{
    data: FeedlotCostPoint[]
  }>()

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 cost_type 分组
    const groups = new Map<string, Map<string, { perHead: number; perCwt: number }>>()
    for (const point of props.data) {
      const ct = point.cost_type || 'Unknown'
      if (!groups.has(ct)) {
        groups.set(ct, new Map())
      }
      const dateMap = groups.get(ct)!
      const date = point.report_date
      if (!dateMap.has(date)) {
        dateMap.set(date, {
          perHead: point.cost_dollars_per_head,
          perCwt: point.cost_dollars_per_cwt
        })
      }
    }

    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()
    const costTypes = Array.from(groups.keys()).sort()
    const colors = ['#8b5cf6', '#f59e0b', '#10b981', '#3b82f6', '#ef4444']

    // 主 Y 轴：$/head 折线
    const series = costTypes.map((ct, idx) => {
      const dateMap = groups.get(ct)!
      const data = allDates.map((d) => {
        const agg = dateMap.get(d)
        return agg ? agg.perHead : null
      })
      return {
        name: ct + ' ($/head)',
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: colors[idx % colors.length] },
        yAxisIndex: 0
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
        data: costTypes.map((ct) => ct + ' ($/head)'),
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
      yAxis: {
        type: 'value',
        name: '$/head',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })
</script>
