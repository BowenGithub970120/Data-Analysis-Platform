<template>
  <ChainSection
    chain="background"
    title="背景趋势 — 全球温度"
    :count="2"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- D1 NASA 温度异常 月度热力图（年×月） -->
    <ChartTableCard
      title="NASA 全球温度异常（年×月热力图）"
      :option="gistempMonthlyOption"
      :meta="CLIMATE_META.gistempMonthly"
      :latest-value="latestGistempMonthly"
      height="360px"
    />
    <!-- D2 NASA 年均温度异常趋势（Jones + DN 双线 + 阈值线） -->
    <ChartTableCard
      title="全球年均温度异常趋势"
      :option="gistempAnnualOption"
      :meta="CLIMATE_META.gistempAnnual"
      :latest-value="latestGistempAnnual"
      height="360px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * BackgroundSection — 背景趋势（全球温度）
   * 2 张图：NASA GISTEMP 月度热力图 + 年均趋势
   */
  defineOptions({ name: 'BackgroundSection' })

  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import { buildMonthlyHeatmap } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData } from '@/types/cattle-global'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  const latestGistempMonthly = computed(() => {
    const arr = props.data?.gistempMonthly
    return arr?.length ? arr[arr.length - 1].value : null
  })
  const latestGistempAnnual = computed(() => {
    const arr = props.data?.gistempAnnual
    return arr?.length ? arr[arr.length - 1].jones : null
  })

  // D1 月度热力图：复用 buildMonthlyHeatmap（输入 {date, value}）
  const gistempMonthlyOption = computed<EChartsCoreOption>(() =>
    buildMonthlyHeatmap(
      props.data.gistempMonthly,
      'NASA GISTEMP 温度异常 (℃)',
      CLIMATE_META.gistempMonthly
    )
  )

  // D2 年均趋势：双线（Jones + DN）+ 1.0℃ / 1.5℃ markLine
  const gistempAnnualOption = computed<EChartsCoreOption>(() => {
    const data = props.data.gistempAnnual
    if (!data.length) return {}
    const dates = data.map((d) => d.date)
    const jonesData = data.map((d) => d.jones)
    const dnData = data.map((d) => d.dn)
    return {
      title: { text: '全球年均温度异常', left: 'center', textStyle: { fontSize: 14 } },
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { data: ['Jones 方法', 'DN 方法'], bottom: 30, textStyle: { fontSize: 11 } },
      xAxis: { type: 'category', data: dates, axisLabel: { rotate: dates.length > 30 ? 45 : 0 } },
      yAxis: { type: 'value', name: '℃' },
      series: [
        {
          name: 'Jones 方法',
          type: 'line',
          data: jonesData,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#ef4444' },
          itemStyle: { color: '#ef4444' },
          emphasis: { focus: 'series' },
          markLine: {
            symbol: 'none',
            silent: true,
            data: [
              {
                yAxis: 1.0,
                lineStyle: { color: '#f59e0b', type: 'dashed' },
                label: { formatter: '+1.0℃' }
              },
              {
                yAxis: 1.5,
                lineStyle: { color: '#dc2626', type: 'dashed' },
                label: { formatter: '+1.5℃' }
              }
            ]
          }
        },
        {
          name: 'DN 方法',
          type: 'line',
          data: dnData,
          smooth: true,
          symbol: 'none',
          lineStyle: { width: 2, color: '#3b82f6' },
          itemStyle: { color: '#3b82f6' },
          emphasis: { focus: 'series' }
        }
      ],
      grid: { left: 60, right: 20, top: 40, bottom: 60, containLabel: true }
    }
  })
</script>
