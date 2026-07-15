<!--
  USAExportComposite — 美国 S5 出口段 Composite
  合并2个子图：CountryTradeSection + UsaMarketDepthSection
-->
<template>
  <ChainSection
    chain="export"
    title="S5 出口 — 贸易快照/市场深度"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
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

      <!-- 市场深度（HayPrices / WeeklySlaughter / PackerMargins / FeedlotCost） -->
      <UsaMarketDepthSection
        v-if="data?.usaExtended?.marketDepth"
        :data="data.usaExtended.marketDepth"
        :loading="loading"
        :open="true"
      />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import ChainSection from '../charts/ChainSection.vue'
  import CountryTradeSection from '../sections/CountryTradeSection.vue'
  import UsaMarketDepthSection from '../../sections/us/UsaMarketDepthSection.vue'

  defineOptions({ name: 'USAExportComposite' })

  defineProps<{
    data?: any
    countryId?: string
    loading?: boolean
    open?: boolean
  }>()

  defineEmits<{
    'update:open': [value: boolean]
  }>()
</script>

<style scoped lang="scss">
  .usa-export-composite {
    display: contents;
  }
</style>
