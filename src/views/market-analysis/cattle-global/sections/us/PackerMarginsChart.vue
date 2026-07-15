<!--
  PackerMarginsChart — 包装厂利润瀑布图 (T03 P1)

  展示按利润类型（Live-to-Cutout 等）分组的折线图（$/head）。
  使用折线图展示趋势，便于观察利润变化。

  数据由父组件 UsaMarketDepthSection 预处理后传入。
-->
<template>
  <ChartTableCard
    title="包装厂利润（$/head）"
    :meta="{ frequency: '周度', source: 'USDA AMS MARS', unit: '$/head' }"
    :option="chartOption"
    height="380px"
  />
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PackerMarginPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'PackerMarginsChart' })

  const props = defineProps<{
    data: PackerMarginPoint[]
  }>()

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 margin_type 分组
    const groups = new Map<string, Map<string, number>>()
    for (const point of props.data) {
      const mt = point.margin_type || 'Unknown'
      if (!groups.has(mt)) {
        groups.set(mt, new Map())
      }
      groups.get(mt)!.set(point.report_date, point.price_dollars_per_head)
    }

    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()
    const marginTypes = Array.from(groups.keys()).sort()
    const colors = ['#10b981', '#ef4444', '#3b82f6', '#f59e0b', '#8b5cf6']

    const series = marginTypes.map((mt, idx) => {
      const dateMap = groups.get(mt)!
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name: mt,
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: colors[idx % colors.length] },
        areaStyle: {
          color: {
            type: 'linear' as const,
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: colors[idx % colors.length] + '33' },
              { offset: 1, color: colors[idx % colors.length] + '05' }
            ]
          }
        }
      }
    })

    // 添加零线标记
    const markLine = {
      silent: true,
      symbol: 'none' as const,
      lineStyle: { color: '#999', type: 'dashed' as const, width: 1 },
      data: [{ yAxis: 0, label: { show: false } }]
    }

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(allDates)
      },
      legend: {
        data: marginTypes,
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
        name: '$/head',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series: series.map((s) => ({
        ...s,
        markLine: s.name === marginTypes[0] ? markLine : undefined
      }))
    } as EChartsCoreOption
  })
</script>
