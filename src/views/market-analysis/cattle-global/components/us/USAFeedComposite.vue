<!--
  USAFeedComposite — 美国 S1 饲料段 Composite
  合并6个子图：ForageSection + NassCropProgressSection
  + DroughtMonitorChart + FeedlotCostChart + ErsFeedGrainsSection + GrainFuturesSection
  外层包裹1个 ChainSection("饲料与投入品")，对齐 NavBar。
-->
<template>
  <ChainSection chain="feed" title="饲料与投入品" :count="subChartCount" :open="true">
    <!-- FAO 饲料原料价格（通用 ForageSection） -->
    <ForageSection
      v-if="data"
      :data="data"
      :country-id="countryId || 'usa'"
      :open="true"
      :embedded="true"
    />

    <!-- NASS 作物进度 -->
    <NassCropProgressSection
      v-if="data?.usaExtended?.nassCropProgress !== undefined || loading"
      :data="data.usaExtended.nassCropProgress"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 干旱监测 -->
    <DroughtMonitorChart
      v-if="data?.usaExtended?.drought"
      :data="data.usaExtended.drought"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 育肥成本 -->
    <FeedlotCostChart
      v-if="data?.usaExtended?.marketDepth?.feedlotCost !== undefined || loading"
      :data="data.usaExtended.marketDepth.feedlotCost"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- ERS Feed Grains 饲料谷物 -->
    <ErsFeedGrainsSection
      v-if="data?.usaExtended?.ersFeedGrains?.length"
      :data="data.usaExtended.ersFeedGrains"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 谷物期货 — 玉米/小麦/大豆 -->
    <GrainFuturesSection
      v-if="data?.usaExtended?.grainFutures?.length"
      :data="{ grainFutures: data.usaExtended.grainFutures } as any"
      :open="true"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import ForageSection from '../forage/ForageSection.vue'
  import NassCropProgressSection from '../../sections/us/NassCropProgressSection.vue'
  import DroughtMonitorChart from '../../sections/us/DroughtMonitorChart.vue'
  import FeedlotCostChart from '../../sections/us/FeedlotCostChart.vue'
  import ErsFeedGrainsSection from '../../sections/us/ErsFeedGrainsSection.vue'
  import GrainFuturesSection from '../climate/GrainFuturesSection.vue'
  import type {
    CountryAggregatedData,
    USAExtendedData,
    DroughtMonitorPoint,
    GrainFuturesSeries
  } from '@/types/cattle-global'

  /** USA 饲料段数据：通用聚合 + USA 扩展（含动态注入的 drought/grainFutures） */
  type USAFeedData = CountryAggregatedData & {
    usaExtended?: USAExtendedData & {
      drought?: DroughtMonitorPoint[]
      grainFutures?: GrainFuturesSeries[]
    }
  }

  defineOptions({ name: 'USAFeedComposite' })

  const props = defineProps<{
    data?: USAFeedData
    countryId?: string
    loading?: boolean
    error?: string | null
  }>()

  const subChartCount = computed(() => {
    let count = 0
    const ext = props.data?.usaExtended
    if (props.data) count++ // ForageSection
    if (ext?.nassCropProgress !== undefined) count++
    if (ext?.drought?.length) count++
    if (ext?.marketDepth?.feedlotCost !== undefined) count++
    if (ext?.ersFeedGrains?.length) count++
    if (ext?.grainFutures?.length) count++
    return count
  })
</script>
