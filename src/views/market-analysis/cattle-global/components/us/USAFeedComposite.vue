<!--
  USAFeedComposite — 美国 S1 饲料段 Composite
  合并7个子图：ForageSection
  + DroughtMonitorChart + NassCropProgressSection + FeedlotCostChart + ErsFeedGrainsSection + GrainFuturesSection
  + CornWasdeSection
  外层包裹1个 ChainSection("饲料与投入品")，对齐 NavBar。
-->
<template>
  <ChainSection chain="feed" title="S1 饲料与投入品" :count="subChartCount" :open="true">
    <!-- FAO 饲料原料价格（通用 ForageSection） -->
    <ForageSection
      v-if="data"
      :data="data"
      :country-id="countryId || 'usa'"
      :open="true"
      :embedded="true"
    />

    <!-- 干旱监测 -->
    <DroughtMonitorChart
      v-if="data?.usaExtended?.drought"
      :data="data.usaExtended.drought"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- PDSI 各州干旱指数（补充图表） -->
    <UsaPdsiSection
      v-if="data?.extended?.usaPdsi?.length"
      :data="data.extended.usaPdsi"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- NASS 作物进度（玉米/大豆种植进度） -->
    <NassCropProgressSection
      v-if="data?.usaExtended?.nassCropProgress?.length"
      :data="data.usaExtended.nassCropProgress"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 育肥成本 -->
    <FeedlotCostChart
      v-if="data?.usaExtended?.marketDepth?.feedlotCost !== undefined || loading"
      :data="data?.usaExtended?.marketDepth?.feedlotCost"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- ERS Feed Grains 饲料谷物 -->
    <ErsFeedGrainsSection
      v-if="data?.usaExtended?.ersFeedGrains?.length"
      :data="data?.usaExtended?.ersFeedGrains"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- USDA WASDE 玉米供需预估 + 库存消费比 -->
    <CornWasdeSection />
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import ForageSection from '../forage/ForageSection.vue'
  import DroughtMonitorChart from '../../sections/us/DroughtMonitorChart.vue'
  import UsaPdsiSection from '../../sections/us/UsaPdsiSection.vue'
  import NassCropProgressSection from '../../sections/us/NassCropProgressSection.vue'
  import FeedlotCostChart from '../../sections/us/FeedlotCostChart.vue'
  import ErsFeedGrainsSection from '../../sections/us/ErsFeedGrainsSection.vue'
  import CornWasdeSection from '../../sections/us/CornWasdeSection.vue'
  import type {
    CountryAggregatedData,
    USAExtendedData,
    DroughtMonitorPoint
  } from '@/types/cattle-global'

  /** USA 饲料段数据：通用聚合 + USA 扩展（含动态注入的 drought） */
  type USAFeedData = CountryAggregatedData & {
    usaExtended?: USAExtendedData & {
      drought?: DroughtMonitorPoint[]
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
    if (ext?.drought?.length) count++
    if (props.data?.extended?.usaPdsi?.length) count++
    if (ext?.nassCropProgress?.length) count++
    if (ext?.marketDepth?.feedlotCost !== undefined) count++
    if (ext?.ersFeedGrains?.length) count++
    count++ // CornWasdeSection（自取数据，始终展示）
    return count
  })
</script>
