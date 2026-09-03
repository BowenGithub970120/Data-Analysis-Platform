<!--
  USAFeedComposite — 美国 S1 饲料段 Composite
  因果链排列（ADR-003）：投入品价格 → 天气 → 作物 → 成本 → 展望
  外层包裹1个 ChainSection("饲料与投入品")，对齐 NavBar。
-->
<template>
  <ChainSection chain="feed" title="S1 饲料与投入品" :count="subChartCount" :open="true">
    <!--
      因果链排列：宏观投入品价格 → 天气条件 → 作物生长 → 成本传导 → 供需展望
    -->

    <!-- 1. ERS 饲料谷物（年度宏观，建立基准） -->
    <ErsFeedGrainsSection
      v-if="data?.usaExtended?.ersFeedGrains?.length"
      :data="data?.usaExtended?.ersFeedGrains"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 2. FAO 饲料原料价格（年度全球价格参照） -->
    <ForageSection
      v-if="data"
      :data="data"
      :country-id="countryId || 'usa'"
      :open="true"
      :embedded="true"
    />

    <!-- 3. 干旱监测（概括性天气条件） -->
    <DroughtMonitorChart
      v-if="data?.usaExtended?.drought"
      :data="data.usaExtended.drought"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 4. PDSI 各州干旱指数（细节补充，与#3形成"概括→细节"） -->
    <UsaPdsiSection
      v-if="data?.extended?.usaPdsi?.length"
      :data="data.extended.usaPdsi"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 5. NASS 作物进度（作物生长监测） -->
    <NassCropProgressSection
      v-if="data?.usaExtended?.nassCropProgress?.length"
      :data="data.usaExtended.nassCropProgress"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 6. Steer 活畜价格（成本传导） -->
    <SteerPriceChart
      v-if="data?.usaExtended?.marketDepth?.feedlotCost !== undefined || loading"
      :data="data?.usaExtended?.marketDepth?.feedlotCost"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 7. 育肥成本（MARS /feedlot-cost 端点 → mars_feedlot_cost，已由 usa-extended-aggregator 聚合进 marketDepth.feedlotCost） -->
    <FeedlotCostChart
      v-if="data?.usaExtended?.marketDepth?.feedlotCost?.length"
      :data="data.usaExtended.marketDepth.feedlotCost"
      :loading="loading"
      :error="error"
      :open="true"
    />

    <!-- 8. USDA WASDE 玉米供需预估 + 库存消费比（收尾展望） -->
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
  import SteerPriceChart from '../../sections/us/SteerPriceChart.vue'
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
    count++ // FeedlotCostChart（始终展示，含占位）
    count++ // CornWasdeSection（自取数据，始终展示）
    return count
  })
</script>
