<!--
  PastureDashboard — 牧区分析仪表盘（从气候 Tab 独立）

  使用 BaseDashboard + PASTURE_CHAIN_SECTIONS 配置。
  包含：牧区干旱（干旱指数/NDVI/SPEI）+ 牧区天气（日度/月度观测）
-->
<template>
  <div class="pasture-dashboard">
    <ChainNavBar :sections="PASTURE_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="PASTURE_CHAIN_SECTIONS"
      :skeleton-rows="4"
      empty-title="暂无牧区数据"
      empty-description="牧区干旱和天气数据暂不可用"
      @retry="$emit('retry')"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * PastureDashboard — 牧区分析仪表盘
   *
   * 数据源：复用 aggregateClimateData（包含 pasture_drought_index、
   * pasture_ndvi、pasture_spei、pasture_weather_daily、pasture_weather_monthly）
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { PASTURE_CHAIN_SECTIONS } from './dashboard/chain-sections'

  defineOptions({ name: 'PastureDashboard' })

  defineProps<{
    data?: any
    loading?: boolean
    error?: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>

<style scoped lang="scss">
  .pasture-dashboard {
    position: relative;
  }
</style>
