<!--
  USABeefPriceComposite — 美国 S4 消费段 Composite
  合并4个子图：CountryDownstreamSection + AmsPriceSection + BoxedBeefCutoutSection + ColdStorageSection
  外层包裹1个 ChainSection("消费与价格")，对齐 NavBar。
-->
<template>
  <ChainSection chain="beef-price" title="S4 消费与价格" :count="subChartCount" :open="true">
    <!-- 下游牛肉价格/期货（通用组件） -->
    <CountryDownstreamSection
      v-if="data"
      :data="data"
      :country-id="(countryId as any) || 'usa'"
      :sub-tab="'downstream' as any"
      :loading="loading"
      :open="true"
      :embedded="true"
    />

    <!-- USDA 批发价格对比 (AMS/LMR) -->
    <AmsPriceSection
      v-if="data?.extended?.wholesalePrices?.length"
      :data="data"
      :loading="loading"
      :error="error"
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
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
  import AmsPriceSection from '../../sections/us/AmsPriceSection.vue'
  import BoxedBeefCutoutSection from '../../sections/us/BoxedBeefCutoutSection.vue'
  import ColdStorageSection from '../../sections/us/ColdStorageSection.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USABeefPriceComposite' })

  const props = defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
    error?: string | null
  }>()

  const subChartCount = computed(() => {
    let count = 0
    const ext = props.data?.usaExtended
    if (props.data) count++ // CountryDownstreamSection
    if (props.data?.extended?.wholesalePrices?.length) count++ // AmsPriceSection
    if (ext?.boxedBeefCutout) count++
    if (ext?.coldStorage) count++
    return count
  })
</script>
