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
   *   - china                → ChinaBeefSection (中国 4 段公式表, 排首位)
   *   - country-{10 国 ISO}  → BalanceSheetSection × 10 (单国平衡表, CH 跳过)
   */
  import { ref, computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import BalanceSheetSection from './global/BalanceSheetSection.vue'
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

  // ━━ 年份周期筛选器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  /** 年份周期选项 */
  type PeriodOption = 'all' | '5y' | '10y' | '15y' | '20y'

  const PERIOD_OPTIONS: { label: string; value: PeriodOption }[] = [
    { label: '全部', value: 'all' },
    { label: '近5年', value: '5y' },
    { label: '近10年', value: '10y' },
    { label: '近15年', value: '15y' },
    { label: '近20年', value: '20y' }
  ]

  /** 当前选中的年份周期，默认"全部" */
  const selectedPeriod = ref<PeriodOption>('all')

  /** 根据 selectedPeriod 计算筛选后的年份数组 */
  const filteredYears = computed<string[]>(() => {
    if (selectedPeriod.value === 'all') return []

    const currentYear = new Date().getFullYear()
    const count = parseInt(selectedPeriod.value, 10) // "5y" → 5
    const years: string[] = []
    for (let y = currentYear - count + 1; y <= currentYear; y++) {
      years.push(String(y))
    }
    return years
  })
</script>

<template>
  <div class="global-dashboard">
    <!-- 年份周期筛选器 -->
    <div class="global-dashboard__filter-bar">
      <span class="global-dashboard__filter-label">年份范围：</span>
      <el-radio-group v-model="selectedPeriod" size="small" class="global-dashboard__filter-group">
        <el-radio-button v-for="opt in PERIOD_OPTIONS" :key="opt.value" :value="opt.value">
          {{ opt.label }}
        </el-radio-button>
      </el-radio-group>
    </div>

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

  .global-dashboard__filter-bar {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 16px;
    background: var(--bg-secondary, #f5f7fa);
    border-bottom: 1px solid var(--default-border, #e2e8f0);
  }

  .global-dashboard__filter-label {
    font-size: 13px;
    font-weight: 500;
    color: var(--text-secondary, #64748b);
    white-space: nowrap;
  }

  .global-dashboard__filter-group {
    flex-shrink: 0;
  }

  // 暗色模式适配
  .dark {
    .global-dashboard__filter-bar {
      background: var(--bg-secondary, #1e293b);
      border-bottom-color: var(--default-border, #334155);
    }
  }
</style>
