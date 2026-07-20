<!--
  ShippingOverviewSection — 海运运价概览（cattle-global 海运 Tab 的唯一 Section）

  复用已有 shipping 独立页面的 KpiCards / TrendChart / RankingTable 组件。
  数据从 cattle-global store 的 dashboardData['shipping'] 注入，
  由 ShippingDashboard → BaseDashboard → 本组件传递。

  Props:
    data: ShippingDashboardData | null — 由 BaseDashboard 通过 :data 注入
    loading: boolean — 由 BaseDashboard 注入
    open: boolean — 由 BaseDashboard 的 #section-{key} 插槽注入（ChainSection 折叠控制）
-->
<template>
  <ChainSection
    chain="trade-flow"
    title="海运运价看板"
    :open="open"
    @update:open="emit('update:open', $event)"
  >
    <div class="shipping-overview">
      <!-- KPI 卡片行 -->
      <KpiCards :latest-prices="kpiData" :loading="loading" @select-route="onCardSelect" />

      <!-- 运价趋势图 -->
      <TrendChart :prices="trendPrices" :routes="routes" :loading="loading" />

      <!-- 涨跌幅排行表 -->
      <RankingTable :ranking="rankingData" :loading="loading" />
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * ShippingOverviewSection — 海运运价概览
   *
   * 数据流: store.dashboardData['shipping'] → ShippingDashboard → BaseDashboard → 本组件
   */
  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import KpiCards from './KpiCards.vue'
  import TrendChart from './TrendChart.vue'
  import RankingTable from './RankingTable.vue'
  import type {
    ShippingDashboardData,
    LatestPrice,
    ShippingPrice,
    ShippingRoute
  } from '@/types/shipping'

  defineOptions({ name: 'ShippingOverviewSection' })

  const props = defineProps<{
    data?: ShippingDashboardData
    loading?: boolean
    open?: boolean
  }>()

  const emit = defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  // ── KPI 卡片：直接透传 latestPrices ──
  const kpiData = computed<LatestPrice[]>(() => {
    return props.data?.latestPrices ?? []
  })

  // ── 趋势图：直接透传历史运价数据 ──
  const trendPrices = computed<ShippingPrice[]>(() => {
    return props.data?.prices ?? []
  })

  const routes = computed<ShippingRoute[]>(() => {
    return props.data?.routes ?? []
  })

  // ── 排行数据 ──
  const rankingData = computed<LatestPrice[]>(() => {
    return props.data?.latestPrices ?? []
  })

  function onCardSelect(routeId: number) {
    // 点击 KPI 卡片高亮对应航线（预留交互）
    void routeId
  }
</script>

<style scoped lang="scss">
  .shipping-overview {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
</style>
