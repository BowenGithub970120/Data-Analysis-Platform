<!--
  ShippingDashboard — 海运运价仪表盘（cattle-global 海运 Tab）

  薄壳模式：声明 SHIPPING_CHAIN_SECTIONS，委托给 BaseDashboard 渲染。
  数据从 cattle-global store 的 dashboardData['shipping'] 读取。
-->
<template>
  <div class="shipping-dashboard">
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="SHIPPING_CHAIN_SECTIONS"
      :skeleton-rows="3"
      empty-title="暂无海运运价数据"
      empty-description="请先触发数据采集或检查数据源连接"
      @retry="$emit('retry')"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * ShippingDashboard — 海运运价仪表盘
   *
   * 数据源：dashboard-loaders.ts 的 loadShippingDashboardData
   *   → getLatestPrices() + getRoutes() + getStats()
   *   → 合并为 ShippingDashboardData
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import { SHIPPING_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import type { ShippingDashboardData } from '@/types/shipping'

  defineOptions({ name: 'ShippingDashboard' })

  defineProps<{
    data?: ShippingDashboardData
    loading?: boolean
    error?: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>

<style scoped lang="scss">
  .shipping-dashboard {
    position: relative;
  }
</style>
