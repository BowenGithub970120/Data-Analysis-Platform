<!--
  USABeefPriceComposite — 美国 S4 消费段 Composite
  合并4个子图：CountryDownstreamSection + BoxedBeefCutoutSection + ColdStorageSection + ErsLivestockOutlookSection
-->
<template>
  <div v-if="data?.usaExtended" class="cgv2-chain-section">
    <div class="usa-beef-price-composite">
      <!-- 下游牛肉价格/期货（通用组件） -->
      <CountryDownstreamSection
        v-if="data"
        :data="data"
        :country-id="(countryId as any) || 'usa'"
        :sub-tab="'downstream' as any"
        :loading="loading"
        :open="true"
      />

      <!-- Boxed Beef 分割肉价格 -->
      <BoxedBeefCutoutSection
        v-if="data?.usaExtended?.boxedBeefCutout"
        :data="data.usaExtended.boxedBeefCutout"
        :loading="loading"
        :open="true"
      />

      <!-- 冷库库存 -->
      <ColdStorageSection
        v-if="data?.usaExtended?.coldStorage"
        :data="data.usaExtended.coldStorage"
        :loading="loading"
        :open="true"
      />

      <!-- ERS Livestock Outlook 牛肉展望 -->
      <ErsLivestockOutlookSection
        v-if="data?.usaExtended?.ersLivestockOutlook?.length"
        :data="data.usaExtended.ersLivestockOutlook"
        :loading="loading"
        :open="true"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
  import BoxedBeefCutoutSection from '../../sections/us/BoxedBeefCutoutSection.vue'
  import ColdStorageSection from '../../sections/us/ColdStorageSection.vue'
  import ErsLivestockOutlookSection from '../../sections/us/ErsLivestockOutlookSection.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USABeefPriceComposite' })

  defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
  }>()
</script>

<style scoped lang="scss">
  .usa-beef-price-composite {
    display: contents;
  }
</style>
