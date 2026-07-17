<!--
  USASlaughterComposite — 美国 S3 屠宰段 Composite
  合并2个子图：CountryMidstreamSection + WeeklySlaughterChart
-->
<template>
  <div v-if="data?.usaExtended" class="cgv2-chain-section">
    <div class="usa-slaughter-composite">
      <!-- 中游屠宰/产量/存栏（通用组件） -->
      <CountryMidstreamSection
        v-if="data"
        :data="data"
        :country-id="(countryId as any) || 'usa'"
        :sub-tab="'midstream' as any"
        :loading="loading"
        :open="true"
      />

      <!-- 周度屠宰 -->
      <WeeklySlaughterChart
        v-if="data?.usaExtended?.marketDepth?.weeklySlaughter?.length"
        :data="data.usaExtended.marketDepth.weeklySlaughter"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import CountryMidstreamSection from '../sections/CountryMidstreamSection.vue'
  import WeeklySlaughterChart from '../../sections/us/WeeklySlaughterChart.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USASlaughterComposite' })

  defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
  }>()
</script>

<style scoped lang="scss">
  .usa-slaughter-composite {
    display: contents;
  }
</style>
