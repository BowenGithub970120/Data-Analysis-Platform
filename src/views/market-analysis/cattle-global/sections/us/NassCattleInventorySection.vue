<!--
  NassCattleInventorySection — USDA NASS Cattle Inventory 牛只存栏柱状图

  展示全美牛存栏/犊牛产量/母牛存栏/育肥牛存栏年度数据。
  按 short_desc 分组，分组柱状图。
  数据由 usa-extended-aggregator 拉取后传入。
-->
<template>
  <ChartTableCard
    title="美国牛只存栏与产量（NASS）"
    :meta="{ frequency: '年度/半年度', source: 'USDA NASS Quick Stats', unit: '头 (HEAD)' }"
    :option="chartOption"
    height="400px"
  />
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCattleInventoryPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'NassCattleInventorySection' })

  const props = defineProps<{
    data: NassCattleInventoryPoint[]
  }>()

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 short_desc 分组
    const groups = new Map<string, Map<number, number>>()
    const yearsSet = new Set<number>()
    for (const p of props.data) {
      yearsSet.add(p.year)
      if (!groups.has(p.short_desc)) groups.set(p.short_desc, new Map())
      groups.get(p.short_desc)!.set(p.year, p.value)
    }

    const descs = Array.from(groups.keys())
    const years = Array.from(yearsSet).sort()
    const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4']

    const series = descs.map((desc, idx) => {
      const yearMap = groups.get(desc)!
      const data = years.map((yr) => yearMap.get(yr) ?? null)
      return {
        name: desc,
        type: 'bar' as const,
        data,
        itemStyle: { color: colors[idx % colors.length], borderRadius: [4, 4, 0, 0] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(years.map(String))
      },
      legend: {
        type: 'scroll',
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', top: 50, containLabel: true },
      xAxis: {
        type: 'category',
        data: years.map(String),
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '头',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          formatter: (v: number) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)}M` : String(v))
        },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })
</script>
