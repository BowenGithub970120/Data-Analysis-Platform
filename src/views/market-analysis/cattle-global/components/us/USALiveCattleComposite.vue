<!--
  USALiveCattleComposite — 美国 S2 养殖段 Composite
  合并3个子图：FeederCattleSection + CftcCotSection + ErsLivestockOutlookSection
  外层包裹1个 ChainSection("养殖与存栏")，对齐 NavBar。
  （NASS 存栏3个子图已删除 — NASS API 对 INVENTORY 类查询返回的 Value 全为 NULL，无可用数据）
-->
<template>
  <ChainSection chain="live-cattle" title="S2 养殖与存栏" :count="subChartCount" :open="true">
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
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import FeederCattleSection from '../../sections/us/FeederCattleSection.vue'
  import CftcCotSection from '../../sections/us/CftcCotSection.vue'
  import ErsLivestockOutlookSection from '../../sections/us/ErsLivestockOutlookSection.vue'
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
    const ext = props.data?.usaExtended
    if (ext?.feederCattleMkt) count++
    if (ext?.cftcCot !== undefined) count++
    if (ext?.ersLivestockOutlook?.length) count++
    return count
  })
</script>
