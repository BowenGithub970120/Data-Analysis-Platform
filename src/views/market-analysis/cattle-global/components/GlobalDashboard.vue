<script setup lang="ts">
  /**
   * GlobalDashboard — 全球供需平衡表 dashboard (薄壳)
   *
   * 严格遵循 4 个国家 dashboard 的"3 层薄壳"模式:
   *   index.vue → DashboardForTab → GlobalDashboard (本文件) → BaseDashboard → 12 个 ChainSection
   *
   * 职责: 仅配置 GLOBAL_CHAIN_SECTIONS + 为 10 国注入各自的 data.country prop;
   * 所有数据获取在 chain-sections loader 阶段完成,本文件无 fetch 逻辑。
   *
   * 包含的 section (v3: 中国优先 + 10 国平衡表):
   *   - OecdMeatConsumptionChart  独立渲染在 BaseDashboard 之前，不属于 chain-sections 体系
   *   - china                       → ChinaBeefSection (中国 4 段公式表, 排首位)
   *   - country-{10 国 ISO}         → BalanceSheetSection × 10 (单国平衡表, CH 跳过)
   */
  import { ref, computed, onMounted } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import BalanceSheetSection from './global/BalanceSheetSection.vue'
  import ChinaBeefSection from './global/ChinaBeefSection.vue'
  import OecdMeatConsumptionChart from './global/OecdMeatConsumptionChart.vue'
  import { GLOBAL_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import {
    TARGET_COUNTRIES_PSD,
    COUNTRY_FLAG_EMOJI
  } from '@/utils/cattle-global/global-target-countries'
  import type { GlobalAggregatedData, OecdMeatConsumptionRecord } from '@/types/cattle-global'
  // Phase 1: 全球气候指数 Section
  import PdsiSection from '../sections/global/PdsiSection.vue'
  import SpeiSection from '../sections/global/SpeiSection.vue'
  import NdviSection from '../sections/global/NdviSection.vue'
  // OECD API
  import { getOecdMeatConsumption } from '@/api/market/cattle-global'

  defineOptions({ name: 'GlobalDashboard' })

  const props = defineProps<{
    data: GlobalAggregatedData | null
    loading: boolean
    error?: string | null
  }>()

  // ━━ OECD 牛肉人均消费量数据 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  const oecdData = ref<OecdMeatConsumptionRecord[] | null>(null)
  const oecdLoading = ref(false)

  async function loadOecdData() {
    oecdLoading.value = true
    try {
      const res = await getOecdMeatConsumption()
      if (res.success && res.data) {
        oecdData.value = res.data
      }
    } catch {
      // 静默失败，图表显示空状态
    } finally {
      oecdLoading.value = false
    }
  }

  onMounted(() => {
    loadOecdData()
  })

  // ━━ 年份周期筛选器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  type PeriodOption = 'all' | '5y' | '10y' | '15y' | '20y'

  const PERIOD_OPTIONS: { label: string; value: PeriodOption }[] = [
    { label: '全部', value: 'all' },
    { label: '近5年', value: '5y' },
    { label: '近10年', value: '10y' },
    { label: '近15年', value: '15y' },
    { label: '近20年', value: '20y' }
  ]

  const selectedPeriod = ref<PeriodOption>('all')

  const filteredYears = computed<string[]>(() => {
    if (selectedPeriod.value === 'all') return []
    const currentYear = new Date().getFullYear()
    const count = parseInt(selectedPeriod.value, 10)
    const years: string[] = []
    for (let y = currentYear - count + 1; y <= currentYear; y++) {
      years.push(String(y))
    }
    return years
  })

  // 直接传递链段配置(BaseDashboard 内部 markRaw 处理)
  const sections = GLOBAL_CHAIN_SECTIONS
</script>

<template>
  <div class="global-dashboard">
    <!-- OECD-FAO 牛肉人均消费量图表（最顶端，占一整行） -->
    <OecdMeatConsumptionChart :data="oecdData" :loading="oecdLoading" />

    <ChainNavBar :sections="GLOBAL_CHAIN_SECTIONS" />

    <BaseDashboard :data="data" :loading="loading" :error="error" :sections="sections">
      <template
        v-for="(countryName, code) in TARGET_COUNTRIES_PSD"
        :key="code"
        #[`section-country-${code}`]="{ open, updateOpen }"
      >
        <BalanceSheetSection
          :data="data?.countries?.[code] ?? null"
          :loading="loading"
          :open="open"
          :country-icon="COUNTRY_FLAG_EMOJI[code] ?? '🌍'"
          :title="`${countryName} 供需平衡表`"
          :country-code="code"
          :filtered-years="filteredYears.length > 0 ? filteredYears.map(Number) : undefined"
          @update:open="updateOpen"
        />
      </template>

      <template #section-china="{ data: chinaData, open, updateOpen }">
        <ChinaBeefSection
          :data="chinaData"
          :open="open"
          :filtered-years="filteredYears.length > 0 ? filteredYears : undefined"
          :selected-period="selectedPeriod"
          :period-options="PERIOD_OPTIONS"
          @update:open="updateOpen"
          @update:selected-period="(v: string) => (selectedPeriod = v as PeriodOption)"
        />
      </template>

      <!-- Phase 1: PDSI 干旱指数 -->
      <template #section-pdsi="{ open, updateOpen }">
        <PdsiSection
          :data="data?.extended?.pdsi"
          :loading="loading"
          :open="open"
          @update:open="updateOpen"
        />
      </template>

      <!-- Phase 1: SPEI 标准化降水蒸散指数 -->
      <template #section-spei="{ open, updateOpen }">
        <SpeiSection
          :data="data?.extended?.spei"
          :loading="loading"
          :open="open"
          @update:open="updateOpen"
        />
      </template>

      <!-- Phase 1: NDVI 牧区植被指数 -->
      <template #section-ndvi="{ open, updateOpen }">
        <NdviSection
          :data="data?.extended?.ndvi"
          :loading="loading"
          :open="open"
          @update:open="updateOpen"
        />
      </template>
    </BaseDashboard>
  </div>
</template>

<style scoped lang="scss">
  .global-dashboard {
    display: flex;
    flex-direction: column;
    gap: 0;
  }
</style>
