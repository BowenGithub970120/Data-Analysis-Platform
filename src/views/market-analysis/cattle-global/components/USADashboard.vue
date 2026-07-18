<!--
  USADashboard — 美国专属产业仪表盘（v3 重组 · 五段式产业链 + 期货市场）

  使用 BaseDashboard + USA_CHAIN_SECTIONS 配置。
  薄壳：所有渲染由 BaseDashboard 接管，无插槽覆盖。
  5段：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口
  + S6 期货市场（独立模块，不参与产业链联动）
-->
<template>
  <div class="usa-dashboard">
    <ChainNavBar :sections="USA_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="USA_CHAIN_SECTIONS"
      country-id="usa"
      :skeleton-rows="8"
      empty-title="暂无数据"
      empty-description="美国产业数据暂不可用"
      @retry="$emit('retry')"
    />
    <!-- S6 期货市场（独立模块） -->
    <FuturesSection />
  </div>
</template>

<script setup lang="ts">
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { USA_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import FuturesSection from './us/FuturesSection.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'USADashboard' })

  defineProps<{
    data?: CountryAggregatedData
    loading?: boolean
    error?: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>

<style scoped lang="scss">
  .usa-dashboard {
    position: relative;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
</style>
