<!--
  USAFeedComposite — 美国 S1 饲料段 Composite
  合并4个子图：ForageSection + NassCropProgressSection
  + DroughtMonitorChart + FeedlotCostChart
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

      <!-- ERS Livestock Outlook 牛肉展望 -->
      <ErsLivestockOutlookSection
        v-if="data?.usaExtended?.ersLivestockOutlook?.length"
        :data="data.usaExtended.ersLivestockOutlook"
      />

      <!-- NASS Cattle Inventory 牛只存栏 -->
      <NassCattleInventorySection
        v-if="data?.usaExtended?.nassCattleInventory?.length"
        :data="data.usaExtended.nassCattleInventory"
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
  import ErsLivestockOutlookSection from '../../sections/us/ErsLivestockOutlookSection.vue'
  import NassCattleInventorySection from '../../sections/us/NassCattleInventorySection.vue'

  defineOptions({ name: 'USAFeedComposite' })

  defineProps<{
    data?: any
    countryId?: string
    loading?: boolean
  }>()
</script>

<style scoped lang="scss">
  .usa-feed-composite {
    display: contents;
  }
</style>
