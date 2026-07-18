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
    title="海运运价看板"
    icon="ri-ship-line"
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
  import ChainSection from '../dashboard/ChainSection.vue'
  import KpiCards from '@/views/market-analysis/shipping/components/KpiCards.vue'
  import TrendChart from '@/views/market-analysis/shipping/components/TrendChart.vue'
  import RankingTable from '@/views/market-analysis/shipping/components/RankingTable.vue'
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

  // ── 趋势图：prices 需要 ShippingPrice[]，这里从 latestPrices 衍生（仅 KPI 卡片的路线） ──
  // 注：TrendChart 需要真实的历史运价数据 (ShippingPrice[])，而非 LatestPrice[]。
  //     当前 loader 只加载了 latestPrices + routes + stats。
  //     如需完整趋势图，loader 需额外调用 getPrices() 拉取历史数据。
  //     此处先传空数组，后续可扩展。
  const trendPrices = computed<ShippingPrice[]>(() => {
    // 将 LatestPrice 映射为 ShippingPrice 格式（单点数据，用于简化展示）
    return (props.data?.latestPrices ?? []).map((p) => ({
      routeId: p.routeId,
      routeCode: p.routeCode,
      routeName: p.routeName,
      source: p.source,
      priceDate: p.priceDate,
      indexValue: p.indexValue,
      prevValue: p.prevValue,
      changePct: p.changePct,
      unit: p.unit
    }))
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
