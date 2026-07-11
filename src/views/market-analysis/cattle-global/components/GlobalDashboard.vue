<!--
  GlobalDashboard — 全球供需平衡表 dashboard (薄壳, ~30 行)

  严格遵循 4 个国家 dashboard 的"3 层薄壳"模式:
    index.vue → DashboardForTab → GlobalDashboard (本文件) → BaseDashboard → 5 个 ChainSection

  职责: 仅配置 GLOBAL_CHAIN_SECTIONS 并向下传递;
  所有数据获取在 chain-sections loader 阶段完成,本文件无 fetch 逻辑。

  包含的 section:
    - balance  → GlobalSupplyDemandSection (7 国平衡表, 骨架)
    - midstream → GlobalProductionSection (产量对比, 骨架)
    - upstream  → GlobalTradeSection (进出口, 骨架)
    - downstream → GlobalStocksSection (期末库存, 骨架)
    - china     → ChinaBeefSection (中国 4 段公式表, 实际数据)

  + 顶部 GlobalKpiCards(中国 KPI 速览)
-->
<template>
  <BaseDashboard
    :data="data"
    :loading="loading"
    :error="error"
    :sections="sections"
    :country-id="null"
  >
    <template #section-balance="{ data, open, updateOpen }">
      <GlobalSupplyDemandSection :data="data" :open="open" @update:open="updateOpen" />
    </template>
    <template #section-china="{ data, open, updateOpen }">
      <ChinaBeefSection :data="data" :open="open" @update:open="updateOpen" />
    </template>
  </BaseDashboard>
</template>

<script setup lang="ts">
  /**
   * GlobalDashboard — 全球供需平衡表 dashboard
   * 设计原则：薄壳,只声明 sections + 顶层 KPI。
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import GlobalSupplyDemandSection from './global/GlobalSupplyDemandSection.vue'
  import ChinaBeefSection from './global/ChinaBeefSection.vue'
  import { GLOBAL_CHAIN_SECTIONS } from './dashboard/chain-sections'

  defineOptions({ name: 'GlobalDashboard' })

  defineProps<{
    data: any
    loading: boolean
    error?: string | null
  }>()

  // 直接传递链段配置(BaseDashboard 内部 markRaw 处理)
  const sections = GLOBAL_CHAIN_SECTIONS
</script>
