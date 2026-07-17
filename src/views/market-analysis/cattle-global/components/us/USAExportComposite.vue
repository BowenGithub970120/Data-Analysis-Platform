<!--
  USAExportComposite — 美国 S5 出口段 Composite
  包含：CountryTradeSection（出口快照）
  注：UsaMarketDepthSection 已移除，其图表（WeeklySlaughter / FeedlotCost）与 S1/S3 段重复
-->
<template>
  <div v-if="data?.usaExtended" class="cgv2-chain-section">
    <div class="usa-export-composite">
      <!-- 出口快照（通用组件） -->
      <CountryTradeSection
        v-if="data"
        :data="data"
        :country-id="(countryId as any) || 'usa'"
        :sub-tab="'trade' as any"
        :loading="loading"
        :open="true"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import CountryTradeSection from '../sections/CountryTradeSection.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USAExportComposite' })

  defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
  }>()
</script>

<style scoped lang="scss">
  .usa-export-composite {
    display: contents;
  }
</style>
