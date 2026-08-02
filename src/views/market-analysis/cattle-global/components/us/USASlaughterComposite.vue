<!--
  USASlaughterComposite — 美国 S3 屠宰段 Composite
  合并3个子图：CountryMidstreamSection + UsdaSlaughterSection + WeeklySlaughterChart
  外层包裹1个 ChainSection("屠宰与加工")，对齐 NavBar。
-->
<template>
  <ChainSection chain="slaughter" title="S3 屠宰与加工" :count="subChartCount" :open="true">
    <!-- USDA 屠宰综合图（屠宰量/体重/红肉产量） -->
    <UsdaSlaughterSection
      v-if="data"
      :data="data"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 中游屠宰/产量/存栏（通用组件） -->
    <CountryMidstreamSection
      v-if="data"
      :data="data"
      :country-id="(countryId as any) || 'usa'"
      :sub-tab="'midstream' as any"
      :loading="loading"
      :open="true"
      :embedded="true"
    />

    <!-- 周度屠宰 -->
    <WeeklySlaughterChart
      v-if="data?.usaExtended?.marketDepth?.weeklySlaughter?.length"
      :data="data.usaExtended.marketDepth.weeklySlaughter"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- USDA 周度肉类产量 (SJ_LS712, 自包含数据获取) -->
    <USDAWeeklyMeatProductionChart
      :open="true"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import UsdaSlaughterSection from '../../sections/us/UsdaSlaughterSection.vue'
  import CountryMidstreamSection from '../sections/CountryMidstreamSection.vue'
  import WeeklySlaughterChart from '../../sections/us/WeeklySlaughterChart.vue'
  import USDAWeeklyMeatProductionChart from '../../sections/us/USDAWeeklyMeatProductionChart.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USASlaughterComposite' })

  const props = defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
    error?: string | null
  }>()

  const subChartCount = computed(() => {
    let count = 0
    if (props.data) count++ // UsdaSlaughterSection
    if (props.data) count++ // CountryMidstreamSection
    if (props.data?.usaExtended?.marketDepth?.weeklySlaughter?.length) count++
    count++ // USDAWeeklyMeatProductionChart (自包含获取)
    return count
  })
</script>
