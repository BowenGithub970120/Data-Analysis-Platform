<!--
  USALiveCattleComposite — 美国 S2 养殖段 Composite
  合并4个子图：UsdaInventorySection + FeederCattleSection + CftcCotSection + ErsLivestockOutlookSection
  + DirectSlaughterSection + DailySummarySection
  外层包裹1个 ChainSection("养殖与存栏")，对齐 NavBar。
-->
<template>
  <ChainSection chain="live-cattle" title="S2 养殖与存栏" :count="subChartCount" :open="true">
    <!-- USDA 存栏结构综合图（基于 nass_cattle_data） -->
    <UsdaInventorySection v-if="data" :data="data" :loading="loading" :error="error" :open="true" />

    <!-- NASS 牛只存栏（补充图表） -->
    <NassInventorySection
      v-if="data?.usaExtended?.nassCattleInventory?.length"
      :data="data.usaExtended.nassCattleInventory"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- NASS 育肥牛存栏（on feed） -->
    <NassCattleOnFeedSection
      v-if="data?.extended?.nassCattleOnFeed?.length || loading"
      :data="data?.extended?.nassCattleOnFeed"
      :loading="loading"
      :error="error"
    />

    <!-- 育肥牛拍卖 -->
    <FeederCattleSection
      v-if="data?.usaExtended?.feederCattleMkt"
      :data="data.usaExtended.feederCattleMkt"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- CFTC COT 持仓报告 -->
    <CftcCotSection
      v-if="data?.usaExtended?.cftcCot !== undefined || loading"
      :data="data?.usaExtended?.cftcCot"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- ERS Livestock Outlook 牛肉供需展望 -->
    <ErsLivestockOutlookSection
      v-if="data?.usaExtended?.ersLivestockOutlook?.length"
      :data="data.usaExtended.ersLivestockOutlook"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- S6 期货市场（独立模块，放在养殖Section内） -->
    <FuturesSection />

    <!-- AMS LMR 活牛与盒装牛肉价格 -->
    <AmsLmrSection
      v-if="data?.usaExtended?.amsLmrCattlePrices || data?.usaExtended?.amsLmrBoxedBeef || loading"
      :cattle-prices="data?.usaExtended?.amsLmrCattlePrices"
      :boxed-beef="data?.usaExtended?.amsLmrBoxedBeef"
      :loading="loading"
      :error="error"
    />

    <!-- MARS Direct Slaughter 直销屠宰数据（自取数据，始终展示） -->
    <DirectSlaughterSection />

    <!-- MARS Daily Summary 每日汇总数据（自取数据，始终展示） -->
    <DailySummarySection />
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import UsdaInventorySection from '../../sections/us/UsdaInventorySection.vue'
  import NassInventorySection from '../../sections/us/NassInventorySection.vue'
  import NassCattleOnFeedSection from '../../sections/us/NassCattleOnFeedSection.vue'
  import FeederCattleSection from '../../sections/us/FeederCattleSection.vue'
  import CftcCotSection from '../../sections/us/CftcCotSection.vue'
  import ErsLivestockOutlookSection from '../../sections/us/ErsLivestockOutlookSection.vue'
  import FuturesSection from './FuturesSection.vue'
  import AmsLmrSection from './AmsLmrSection.vue'
  import DirectSlaughterSection from '../../sections/us/DirectSlaughterSection.vue'
  import DailySummarySection from '../../sections/us/DailySummarySection.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USALiveCattleComposite' })

  const props = defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
    error?: string | null
  }>()

  const subChartCount = computed(() => {
    let count = 0
    if (props.data) count++ // UsdaInventorySection
    const ext = props.data?.usaExtended
    if (ext?.nassCattleInventory?.length) count++ // NassInventorySection
    if (props.data?.extended?.nassCattleOnFeed?.length) count++ // NassCattleOnFeedSection
    if (ext?.feederCattleMkt) count++
    if (ext?.cftcCot !== undefined) count++
    if (ext?.ersLivestockOutlook?.length) count++
    count++ // S6 期货市场（始终展示）
    if (ext?.amsLmrCattlePrices || ext?.amsLmrBoxedBeef) count++ // AMS LMR
    count++ // Direct Slaughter（自取数据，始终展示）
    count++ // Daily Summary（自取数据，始终展示）
    return count
  })
</script>
