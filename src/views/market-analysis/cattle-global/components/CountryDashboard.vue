<!--
  CountryDashboard — 11 国（URU/CAN/AUS/NZL/EUR/MEX/PAR/IND/JPN/KOR/ZAF）通用产业仪表盘（v3 重构 · 链段式产业链）

  使用 BaseDashboard + 按国家动态选择的 CHAIN_SECTIONS 配置。
  USA 已独立为 USADashboard。
  5段：S1饲料 → S2养殖 → S3屠宰 → S4消费 → S5出口
-->
<template>
  <div class="country-dashboard">
    <ChainNavBar :sections="countrySections" />
    <!-- KPI 统计卡片行（所有国家通用，数据来自 overview.kpis） -->
    <div v-if="kpiItems.length > 0" class="country-kpi-row">
      <KpiCard
        v-for="(kpi, idx) in kpiItems"
        :key="idx"
        :label="kpi.label"
        :value="kpi.value"
        :unit="kpi.unit"
        :yoy="kpi.yoy"
        :trend="kpi.trend"
      />
    </div>
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="countrySections"
      :country-id="countryId"
      :skeleton-rows="6"
      :empty-title="emptyTitle"
      :empty-description="emptyDescription"
      @retry="$emit('retry')"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryDashboard — 5 国通用产业仪表盘（v3 重构版）
   *
   * 4 状态 + 链段渲染 全部由 BaseDashboard + 按国家动态选择 CHAIN_SECTIONS 接管。
   * USA 已拆分到独立的 USADashboard（5段 Composite 组件）。
   */
  import { computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import KpiCard from '@/views/market-analysis/_shared/KpiCard.vue'
  import {
    URUGUAY_CHAIN_SECTIONS,
    CANADA_CHAIN_SECTIONS,
    AUSTRALIA_CHAIN_SECTIONS,
    NEW_ZEALAND_CHAIN_SECTIONS,
    EUROPE_CHAIN_SECTIONS,
    MEXICO_CHAIN_SECTIONS,
    PARAGUAY_CHAIN_SECTIONS,
    JAPAN_CHAIN_SECTIONS,
    KOREA_CHAIN_SECTIONS,
    SOUTH_AFRICA_CHAIN_SECTIONS,
    UK_CHAIN_SECTIONS
  } from './dashboard/chain-sections'
  import type { ChainSectionConfig } from './dashboard/chain-sections'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'CountryDashboard' })

  const props = defineProps<{
    data: CountryAggregatedData | null
    countryId: string
    loading: boolean
    error: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

  // ── 按国家选择链段配置 ──
  const countrySections = computed<ChainSectionConfig[]>(() => {
    const map: Record<string, ChainSectionConfig[]> = {
      uruguay: URUGUAY_CHAIN_SECTIONS,
      canada: CANADA_CHAIN_SECTIONS,
      australia: AUSTRALIA_CHAIN_SECTIONS,
      new_zealand: NEW_ZEALAND_CHAIN_SECTIONS,
      europe: EUROPE_CHAIN_SECTIONS,
      mexico: MEXICO_CHAIN_SECTIONS,
      paraguay: PARAGUAY_CHAIN_SECTIONS,
      japan: JAPAN_CHAIN_SECTIONS,
      korea: KOREA_CHAIN_SECTIONS,
      south_africa: SOUTH_AFRICA_CHAIN_SECTIONS,
      uk: UK_CHAIN_SECTIONS
    }
    return map[props.countryId] || URUGUAY_CHAIN_SECTIONS
  })

  // 各国空态文案
  const emptyTitle = computed(() => {
    const map: Record<string, string> = {
      uruguay: '乌拉圭暂无数据',
      canada: '加拿大暂无数据',
      australia: '澳大利亚暂无数据',
      new_zealand: '新西兰暂无数据',
      europe: '欧盟暂无数据',
      mexico: '墨西哥暂无数据',
      paraguay: '巴拉圭暂无数据',
      japan: '日本暂无数据',
      korea: '韩国暂无数据',
      south_africa: '南非暂无数据',
      uk: '英国暂无数据'
    }
    return map[props.countryId] || '暂无数据'
  })
  const emptyDescription = computed(() => '该国产业数据暂不可用')

  // KPI 统计卡片（所有国家通用）
  const kpiItems = computed(() => props.data?.overview?.kpis ?? [])
</script>

<style scoped lang="scss">
  .country-dashboard {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .country-kpi-row {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    padding: 0 4px;
  }
</style>
