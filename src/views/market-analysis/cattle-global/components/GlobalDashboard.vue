<script setup lang="ts">
  /**
   * GlobalDashboard — 全球供需平衡表 dashboard (薄壳)
   *
   * 严格遵循 4 个国家 dashboard 的"3 层薄壳"模式:
   *   index.vue → DashboardForTab → GlobalDashboard (本文件) → BaseDashboard → 9 个 ChainSection
   *
   * 职责: 仅配置 GLOBAL_CHAIN_SECTIONS + 为 7 国注入各自的 data.country prop;
   * 所有数据获取在 chain-sections loader 阶段完成,本文件无 fetch 逻辑。
   *
   * 包含的 section:
   *   - balance              → GlobalSupplyDemandSection (7 国矩阵总览)
   *   - country-{US/BR/...}  → CountryBalanceSection × 6 (非中国 4 段 deep dive)
   *   - china                → ChinaBeefSection (中国 4 段公式表)
   */
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import GlobalSupplyDemandSection from './global/GlobalSupplyDemandSection.vue'
  import CountryBalanceSection from './global/CountryBalanceSection.vue'
  import ChinaBeefSection from './global/ChinaBeefSection.vue'
  import { GLOBAL_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import {
    TARGET_COUNTRIES_PSD,
    COUNTRY_FLAG_EMOJI
  } from '@/utils/cattle-global/global-target-countries'
  import type { GlobalAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'GlobalDashboard' })

  defineProps<{
    data: GlobalAggregatedData | null
    loading: boolean
    error?: string | null
  }>()

  // 直接传递链段配置(BaseDashboard 内部 markRaw 处理)
  const sections = GLOBAL_CHAIN_SECTIONS
</script>

<template>
  <BaseDashboard :data="data" :loading="loading" :error="error" :sections="sections">
    <template #section-balance="{ open, updateOpen }">
      <GlobalSupplyDemandSection :data="data" :open="open" @update:open="updateOpen" />
    </template>

    <template
      v-for="(_countryName, code) in TARGET_COUNTRIES_PSD"
      :key="code"
      #[`section-country-${code}`]="{ open, updateOpen }"
    >
      <CountryBalanceSection
        :data="data?.countries?.[code] ?? null"
        :loading="loading"
        :open="open"
        :country-icon="COUNTRY_FLAG_EMOJI[code] ?? '🌍'"
        @update:open="updateOpen"
      />
    </template>

    <template #section-china="{ data: chinaData, open, updateOpen }">
      <ChinaBeefSection :data="chinaData" :open="open" @update:open="updateOpen" />
    </template>
  </BaseDashboard>
</template>
