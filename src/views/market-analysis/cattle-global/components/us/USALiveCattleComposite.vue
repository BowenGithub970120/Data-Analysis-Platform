<!--
  USALiveCattleComposite — 美国 S2 养殖段 Composite
  合并3个子图：FeederCattleSection + CftcCotSection + NassCattleInventorySection
-->
<template>
  <div v-if="data?.usaExtended" class="cgv2-chain-section">
    <div class="usa-live-cattle-composite">
      <!-- 育肥牛拍卖 -->
      <FeederCattleSection
        v-if="data?.usaExtended?.feederCattleMkt"
        :data="data.usaExtended.feederCattleMkt"
        :loading="loading"
        :open="true"
      />

      <!-- CFTC COT 持仓报告 -->
      <CftcCotSection
        v-if="data?.usaExtended?.cftcCot"
        :data="data.usaExtended.cftcCot"
        :loading="loading"
        :open="true"
      />

      <!-- NASS Cattle Inventory 牛只存栏 -->
      <NassCattleInventorySection
        v-if="data?.usaExtended?.nassCattleInventory?.length"
        :data="data.usaExtended.nassCattleInventory"
        :loading="loading"
        :open="true"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import FeederCattleSection from '../../sections/us/FeederCattleSection.vue'
  import CftcCotSection from '../../sections/us/CftcCotSection.vue'
  import NassCattleInventorySection from '../../sections/us/NassCattleInventorySection.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USALiveCattleComposite' })

  defineProps<{
    data?: CountryAggregatedData
    countryId?: string
    loading?: boolean
  }>()
</script>

<style scoped lang="scss">
  .usa-live-cattle-composite {
    display: contents;
  }
</style>
