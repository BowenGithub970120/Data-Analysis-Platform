<!--
  USAExportComposite — 美国 S5 出口段 Composite
  包含：CountryTradeSection（出口快照）
  外层包裹1个 ChainSection("出口贸易")，对齐 NavBar。
  注：UsaMarketDepthSection 已移除，其图表（WeeklySlaughter / FeedlotCost）与 S1/S3 段重复
-->
<template>
  <ChainSection chain="export" title="S5 出口贸易" :count="data ? 1 : 0" :open="true">
    <!-- 出口快照（通用组件） -->
    <CountryTradeSection
      v-if="data"
      :data="data"
      :country-id="(countryId as any) || 'usa'"
      :sub-tab="'trade' as any"
      :loading="loading"
      :open="true"
      :embedded="true"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  import ChainSection from '../charts/ChainSection.vue'
  import CountryTradeSection from '../sections/CountryTradeSection.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USAExportComposite' })

  defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
  }>()
</script>
