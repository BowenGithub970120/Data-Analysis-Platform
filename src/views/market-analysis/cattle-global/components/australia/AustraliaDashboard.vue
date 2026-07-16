<!--
  AustraliaDashboard — 澳大利亚专属产业仪表盘（MLA 数据源 · 独立 Dashboard）

  使用 BaseDashboard + AUSTRALIA_MLA_CHAIN_SECTIONS 配置。
  薄壳：所有渲染由 BaseDashboard 接管。

  data 来自 store 的聚合结果，其中 .mlaData 包含 MLA 专属数据。
  本组件将 .mlaData 提取后传给 BaseDashboard → section 组件。
-->
<template>
  <div class="australia-dashboard">
    <ChainNavBar :sections="AUSTRALIA_MLA_CHAIN_SECTIONS" />
    <BaseDashboard
      :data="mlaData"
      :loading="loading"
      :error="error"
      :sections="AUSTRALIA_MLA_CHAIN_SECTIONS"
      country-id="australia"
      :skeleton-rows="6"
      empty-title="暂无数据"
      empty-description="澳大利亚 MLA 数据暂不可用"
      @retry="$emit('retry')"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * AustraliaDashboard — 澳大利亚专属产业仪表盘（MLA 数据源）
   *
   * 使用独立的 AUSTRALIA_MLA_CHAIN_SECTIONS（活牛价格 / 出口流向 / 拍卖场交易）。
   * 与 5 段式 CountryDashboard 分离，因为 MLA 表无法适配通用 5 段链路。
   *
   * data 由 dashboard-loaders.ts 注入，格式: { ...aggregatedCountryData, mlaData: AustraliaDashboardData }
   * 本组件提取 .mlaData 传给 section 组件。
   */
  import { computed } from 'vue'
  import BaseDashboard from '../dashboard/BaseDashboard.vue'
  import ChainNavBar from '../dashboard/ChainNavBar.vue'
  import { AUSTRALIA_MLA_CHAIN_SECTIONS } from '../dashboard/chain-sections'

  defineOptions({ name: 'AustraliaDashboard' })

  const props = defineProps<{
    data: any
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // 提取 MLA 子数据传给 section 组件
  const mlaData = computed(() => props.data?.mlaData ?? null)
</script>
