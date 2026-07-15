<!--
  USALiveCattleComposite — 美国 S2 养殖段 Composite
  合并2个子图：FeederCattleSection + CftcCotSection
-->
<template>
  <ChainSection
    chain="live-cattle"
    title="S2 养殖 — 育肥牛/CFTC持仓"
    :open="open"
    @update:open="$emit('update:open', $event)"
  >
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
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import ChainSection from '../charts/ChainSection.vue'
  import FeederCattleSection from '../../sections/us/FeederCattleSection.vue'
  import CftcCotSection from '../../sections/us/CftcCotSection.vue'

  defineOptions({ name: 'USALiveCattleComposite' })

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
  .usa-live-cattle-composite {
    display: contents;
  }
</style>
