<!--
  ArgentinaDashboard — 阿根廷专属产业仪表盘（重构版 · chain-sections 配置驱动）

  使用 BaseDashboard + ARGENTINA_CHAIN_SECTIONS 配置。
  薄壳：所有渲染由 BaseDashboard 接管，无插槽覆盖。
-->
<template>
  <div class="argentina-dashboard">
    <ChainNavBar :sections="ARGENTINA_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="ARGENTINA_CHAIN_SECTIONS"
      country-id="argentina"
      :skeleton-rows="8"
      empty-title="暂无数据"
      empty-description="阿根廷产业数据暂不可用"
      @retry="$emit('retry')"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * ArgentinaDashboard — 阿根廷专属产业仪表盘（重构版）
   *
   * 4 状态 + 链段渲染 全部由 BaseDashboard + ARGENTINA_CHAIN_SECTIONS 接管。
   * 本组件无任何内部状态，纯薄壳。
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import { ARGENTINA_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'ArgentinaDashboard' })

  defineProps<{
    data: CountryAggregatedData | null
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()
</script>
