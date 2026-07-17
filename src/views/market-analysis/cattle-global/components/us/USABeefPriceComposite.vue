<!--
  USABeefPriceComposite — 美国 S4 消费段 Composite
  合并4个子图：CountryDownstreamSection + BoxedBeefCutoutSection + ColdStorageSection + ErsLivestockOutlookSection
  外层包裹1个 ChainSection("消费与价格")，对齐 NavBar。
-->
<template>
  <ChainSection chain="beef-price" title="消费与价格" :count="subChartCount" :open="true">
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
      :error="error"
      :open="true"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import CountryDownstreamSection from '../sections/CountryDownstreamSection.vue'
  import BoxedBeefCutoutSection from '../../sections/us/BoxedBeefCutoutSection.vue'
  import ColdStorageSection from '../../sections/us/ColdStorageSection.vue'
  import ErsLivestockOutlookSection from '../../sections/us/ErsLivestockOutlookSection.vue'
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
    if (ext?.boxedBeefCutout) count++
    if (ext?.coldStorage) count++
    if (ext?.ersLivestockOutlook?.length) count++
    return count
  })
</script>
