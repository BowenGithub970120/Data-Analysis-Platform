<!--
  USABeefPriceComposite — 美国 S4 消费段 Composite
  合并3个子图：CountryDownstreamSection + BoxedBeefCutoutSection + ColdStorageSection
-->
<template>
  <ChainSection
    chain="beef-price"
    title="S4 消费 — 牛肉价格/分割肉/冷库库存"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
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
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import ChainSection from '../charts/ChainSection.vue'
  import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
  import BoxedBeefCutoutSection from '../../sections/us/BoxedBeefCutoutSection.vue'
  import ColdStorageSection from '../../sections/us/ColdStorageSection.vue'

  defineOptions({ name: 'USABeefPriceComposite' })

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
  .usa-beef-price-composite {
    display: contents;
  }
</style>
