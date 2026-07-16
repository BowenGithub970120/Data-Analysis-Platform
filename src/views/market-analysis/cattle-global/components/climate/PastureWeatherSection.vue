<template>
  <ChainSection
    chain="climate-index"
    title="牧区天气 — 日度 / 月度观测"
    :count="2"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
    <!-- 日度天气（tempMean + precipSum + humidityMean 三线） -->
    <ChartTableCard
      title="牧区日度天气"
      :option="dailyWeatherOption"
      :meta="CLIMATE_META.pastureWeatherDaily"
      :latest-value="latestDailyTemp"
      height="380px"
    />

    <!-- 月度天气（tempMean 线 + precipSum 柱 + thiDaysGt72 线，双Y轴） -->
    <ChartTableCard
      title="牧区月度天气（含热应激 THI > 72 天数）"
      :option="monthlyWeatherOption"
      :meta="CLIMATE_META.pastureWeatherMonthly"
      :latest-value="latestMonthlyTemp"
      height="380px"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * PastureWeatherSection — 牧区天气观测
   *
   * 2 张图表：
   *   1. 日度天气：tempMean + precipSum + humidityMean 三线
   *   2. 月度天气：tempMean 线 + precipSum 柱 + thiDaysGt72 线（双Y轴）
   */
  defineOptions({ name: 'PastureWeatherSection' })

  import { computed } from 'vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  import ChainSection from './../charts/ChainSection.vue'
  import ChartTableCard from '../../../_shared/ChartTableCard.vue'
  import type { ClimateData } from '@/types/cattle-global'
  import type { EChartsCoreOption } from 'echarts/core'

  const props = defineProps<{ data: ClimateData; open: boolean }>()
  defineEmits<{ 'update:open': [v: boolean] }>()

  // ── 日度天气：tempMean + precipSum + humidityMean 三线 ──
  const dailyWeatherOption = computed<EChartsCoreOption>(() => {
    const daily = props.data?.pastureWeatherDaily ?? []
    const sorted = [...daily].sort((a, b) => a.date.localeCompare(b.date))

    if (sorted.length === 0) {
      return {} as EChartsCoreOption
    }

    const series = [
      {
        name: '平均温度',
        data: sorted.map((d) => ({ date: d.date, value: d.tempMean })),
        unit: '℃'
      },
      {
        name: '降水量',
        data: sorted.map((d) => ({ date: d.date, value: d.precipSum })),
        unit: 'mm'
      },
      {
        name: '平均湿度',
        data: sorted.map((d) => ({ date: d.date, value: d.humidityMean })),
        unit: '%'
      }
    ]

    return buildMultiLineChart(series, '牧区日度天气', CLIMATE_META.pastureWeatherDaily)
  })

  const latestDailyTemp = computed(() => {
    const arr = props.data?.pastureWeatherDaily ?? []
    return arr.length ? arr[arr.length - 1].tempMean : null
  })

  // ── 月度天气：tempMean 线 + precipSum 柱 + thiDaysGt72 线（双Y轴） ──
  const monthlyWeatherOption = computed<EChartsCoreOption>(() => {
    const monthly = props.data?.pastureWeatherMonthly ?? []
    const sorted = [...monthly].sort((a, b) => a.date.localeCompare(b.date))

    if (sorted.length === 0) {
      return {} as EChartsCoreOption
    }

    const series = [
      {
        name: '平均温度',
        data: sorted.map((d) => ({ date: d.date, value: d.tempMean })),
        unit: '℃'
      },
      {
        name: '降水量',
        data: sorted.map((d) => ({ date: d.date, value: d.precipSum })),
        unit: 'mm',
        yAxisIndex: 1 // 降水量放右轴（量级差异大）
      },
      {
        name: 'THI>72 天数',
        data: sorted.map((d) => ({ date: d.date, value: d.thiDaysGt72 })),
        unit: '天',
        yAxisIndex: 1 // 热应激天数放右轴
      }
    ]

    return buildMultiLineChart(series, '牧区月度天气', CLIMATE_META.pastureWeatherMonthly)
  })

  const latestMonthlyTemp = computed(() => {
    const arr = props.data?.pastureWeatherMonthly ?? []
    return arr.length ? arr[arr.length - 1].tempMean : null
  })
</script>

<style scoped></style>
