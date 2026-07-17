<!--
  USAFeedComposite — 美国 S1 饲料段 Composite
  合并6个子图：ForageSection + NassCropProgressSection
  + DroughtMonitorChart + FeedlotCostChart + ErsFeedGrainsSection + GrainFuturesSection
-->
<template>
  <div v-if="data?.usaExtended" class="cgv2-chain-section">
    <div class="usa-feed-composite">
      <!-- FAO 饲料原料价格（通用 ForageSection） -->
      <ForageSection v-if="data" :data="data" :country-id="countryId || 'usa'" :open="true" />

      <!-- NASS 作物进度 -->
      <NassCropProgressSection
        v-if="data?.usaExtended?.nassCropProgress"
        :data="data.usaExtended.nassCropProgress"
        :open="true"
      />

      <!-- 干旱监测 -->
      <DroughtMonitorChart
        v-if="data?.usaExtended?.drought"
        :data="data.usaExtended.drought"
        :open="true"
      />

      <!-- 育肥成本 -->
      <FeedlotCostChart
        v-if="data?.usaExtended?.marketDepth?.feedlotCost?.length"
        :data="data.usaExtended.marketDepth.feedlotCost"
      />

      <!-- ERS Feed Grains 饲料谷物 -->
      <ErsFeedGrainsSection
        v-if="data?.usaExtended?.ersFeedGrains?.length"
        :data="data.usaExtended.ersFeedGrains"
      />

      <!-- 谷物期货 — 玉米/小麦/大豆 -->
      <GrainFuturesSection
        v-if="data?.usaExtended?.grainFutures?.length"
        :data="{ grainFutures: data.usaExtended.grainFutures } as any"
        :open="true"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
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

  defineProps<{
    data?: USAFeedData
    countryId?: string
    loading?: boolean
  }>()
</script>

<style scoped lang="scss">
  .usa-feed-composite {
    display: contents;
  }
</style>
