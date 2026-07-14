<!--
  ChinaDashboard — 中国牛肉供需平衡表独立 Tab（Phase 1 新增）

  复用 GlobalDashboard 的 ChinaBeefSection。
  数据流：index.vue → DashboardForTab → ChinaDashboard → BaseDashboard → ChinaBeefSection
-->
<template>
  <div class="china-dashboard">
    <BaseDashboard
      :data="data"
      :loading="loading"
      :error="error"
      :sections="CHINA_CHAIN_SECTIONS"
      empty-title="中国暂无数据"
      empty-description="中国牛肉供需平衡表数据暂不可用"
      @retry="$emit('retry')"
    >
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
    </BaseDashboard>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChinaBeefSection from './global/ChinaBeefSection.vue'
  import { CHINA_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import type { GlobalAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'ChinaDashboard' })

  defineProps<{
    data: GlobalAggregatedData | null
    loading: boolean
    error?: string | null
  }>()

  defineEmits<{
    (e: 'retry'): void
  }>()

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
</script>

<style scoped lang="scss">
  .china-dashboard {
    display: flex;
    flex-direction: column;
    gap: 0;
  }
</style>
