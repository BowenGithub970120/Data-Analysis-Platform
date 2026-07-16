<!--
  USAExportComposite — 美国 S5 出口段 Composite
  合并2个子图：CountryTradeSection + UsaMarketDepthSection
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

      <!-- 市场深度（WeeklySlaughter / FeedlotCost） -->
      <UsaMarketDepthSection
        v-if="data?.usaExtended?.marketDepth"
        :data="data.usaExtended.marketDepth"
        :loading="loading"
        :open="true"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import CountryTradeSection from '../sections/CountryTradeSection.vue'
  import UsaMarketDepthSection from '../../sections/us/UsaMarketDepthSection.vue'

  defineOptions({ name: 'USAExportComposite' })

  defineProps<{
    data?: any
    countryId?: string
    loading?: boolean
  }>()
</script>

<style scoped lang="scss">
  .usa-export-composite {
    display: contents;
  }
</style>
