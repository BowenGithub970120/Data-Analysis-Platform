<!--
  ErsFeedGrainsSection — USDA ERS Feed Grains Yearbook 饲料谷物柱状图

  展示玉米/高粱/大麦/燕麦饲料用量，按 commodity 分组堆叠柱状图。
  数据由 usa-extended-aggregator 拉取后传入。
-->
<template>
  <ChartTableCard
    title="饲料谷物年度用量（按品种）"
    :meta="{ frequency: '年度', source: 'USDA ERS Feed Grains Yearbook', unit: '百万蒲式耳' }"
    :option="chartOption"
    height="380px"
  />
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { ErsFeedGrainPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'ErsFeedGrainsSection' })

  const props = defineProps<{
    data: ErsFeedGrainPoint[]
  }>()

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 过滤出 "Feed and residual use" 指标，按 commodity 分组
    const feedData = props.data.filter((p) => p.metric.includes('Feed'))
    if (feedData.length === 0) {
      // 如果没有 Feed 指标，展示所有数据按 commodity+metric 分组
      const allCommodities = Array.from(new Set(props.data.map((p) => p.commodity))).sort()
      const allYears = Array.from(new Set(props.data.map((p) => p.year))).sort()
      const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4']

      const series = allCommodities.map((comm, idx) => {
        const data = allYears.map((yr) => {
          const point = props.data.find((p) => p.commodity === comm && p.year === yr)
          return point ? point.value : null
        })
        return {
          name: comm,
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
          formatter: makeTooltipFormatter(allYears.map(String))
        },
        legend: {
          data: allCommodities,
          top: 0,
          textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 }
        },
        grid: { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
        xAxis: {
          type: 'category',
          data: allYears.map(String),
          axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
          axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
        },
        yAxis: {
          type: 'value',
          name: '百万蒲式耳',
          nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
          axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
          splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
        },
        series
      } as EChartsCoreOption
    }

    // 按 commodity 分组
    const groups = new Map<string, Map<number, number>>()
    const yearsSet = new Set<number>()
    for (const p of feedData) {
      yearsSet.add(p.year)
      if (!groups.has(p.commodity)) groups.set(p.commodity, new Map())
      groups.get(p.commodity)!.set(p.year, p.value)
    }

    const commodities = Array.from(groups.keys()).sort()
    const years = Array.from(yearsSet).sort()
    const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4']

    const series = commodities.map((comm, idx) => {
      const yearMap = groups.get(comm)!
      const data = years.map((yr) => yearMap.get(yr) ?? null)
      return {
        name: comm,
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
        data: commodities,
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      xAxis: {
        type: 'category',
        data: years.map(String),
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '百万蒲式耳',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })
</script>
