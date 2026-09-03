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
   *   - china                       → ChinaBeefSection (中国 4 段公式表, 排首位)
   *   - country-{10 国 ISO}         → BalanceSheetSection × 10 (单国平衡表, CH 跳过)
   */
  import { ref, computed } from 'vue'
  import BaseDashboard from './dashboard/BaseDashboard.vue'
  import ChainNavBar from './dashboard/ChainNavBar.vue'
  import ChainSection from './charts/ChainSection.vue'
  import BalanceSheetSection from './global/BalanceSheetSection.vue'
  import ChinaBeefSection from './global/ChinaBeefSection.vue'
  import MacroSection from '../sections/global/MacroSection.vue'
  import FaoSection from '../sections/global/FaoSection.vue'
  import WasdeSection from '../sections/global/WasdeSection.vue'
  import { GLOBAL_CHAIN_SECTIONS } from './dashboard/chain-sections'
  import {
    TARGET_COUNTRIES_PSD,
    COUNTRY_FLAG_EMOJI
  } from '@/utils/cattle-global/global-target-countries'
  import type { GlobalAggregatedData } from '@/types/cattle-global'
  // T05: 全球贸易流向 Section
  import ComtradeSection from '../sections/global/ComtradeSection.vue'

  defineOptions({ name: 'GlobalDashboard' })

  const props = defineProps<{
    data: GlobalAggregatedData | null
    loading: boolean
    error?: string | null
  }>()

  // ━━ 年份周期筛选器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

  type PeriodOption = 'all' | '5y' | '10y' | '15y' | '20y'

  const PERIOD_OPTIONS: { label: string; value: PeriodOption }[] = [
    { label: '全部', value: 'all' },
    { label: '近5年', value: '5y' },
    { label: '近10年', value: '10y' },
    { label: '近15年', value: '15y' },
    { label: '近20年', value: '20y' }
  ]

  const selectedPeriod = ref<PeriodOption>('5y')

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

  // ━━ P1-3: 数据健康指示器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  const healthSummary = computed(() => props.data?._health ?? null)
  const _hasDegradedCountries = computed(() => {
    if (!props.data?.countries) return []
    return (
      Object.entries(props.data.countries)
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        .filter(([, c]: [string, any]) => c._degraded === true)
        .map(([iso]) => iso)
    )
  })
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const _isComtradeDegraded = computed(() => !!(props.data?.extended as any)?._degradedComtrade)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const _isFAODegraded = computed(() => !!(props.data?.extended as any)?._degradedFAO)
</script>

<template>
  <div class="global-dashboard">
    <!-- P1-3: 数据健康指示器 -->
    <div
      v-if="healthSummary?.isPartiallyDegraded"
      class="global-data-health-bar"
      :class="{ 'is-critical': healthSummary.degradedCountryCount > 3 }"
    >
      <span class="health-icon">⚠️</span>
      <span class="health-text">
        数据部分降级：{{ healthSummary.degradedSections.join('、') }}
        <template v-if="healthSummary.totalWarnings > 0">
          ({{ healthSummary.totalWarnings }} 个警告)
        </template>
      </span>
      <span class="health-hint">部分图表可能为空或使用降级数据</span>
    </div>

    <ChainNavBar :sections="GLOBAL_CHAIN_SECTIONS" />

    <BaseDashboard :data="data ?? undefined" :loading="loading" :error="error" :sections="sections">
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
          :title="`${countryName} 供需平衡表${(data?.countries?.[code] as any)?._degraded ? ' ⚠️' : ''}`"
          :country-code="code"
          :filtered-years="filteredYears.length > 0 ? filteredYears.map(Number) : undefined"
          :class="{ 'degraded-section': (data?.countries?.[code] as any)?._degraded }"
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

      <!-- 宏观经济 -->
      <template #section-macro="{}">
        <MacroSection />
      </template>

      <!-- T05: 牛肉贸易流向（UN COMTRADE + FAS GATS 两张桑基图） -->
      <template #section-comtrade="{ open, updateOpen }">
        <ComtradeSection
          :data="data?.extended?.comtradeFlows ?? null"
          :fas-data="data?.extended?.fasFlows ?? null"
          :loading="loading"
          :error="error"
          :open="open"
          @update:open="updateOpen"
        />
      </template>

      <!-- 2026-09-02 复活：FAO 牛肉价格（数据在 data.extended.faoSupplyDemand，仅画价格序列） -->
      <template #section-fao="{ open, updateOpen }">
        <FaoSection
          :data="data?.extended?.faoSupplyDemand ?? null"
          :loading="loading"
          :error="error"
          :open="open"
          @update:open="updateOpen"
        />
      </template>

      <!-- 2026-09-02 复活：WASDE 月度供需报告（多品种；组件不自包 ChainSection，此处包裹） -->
      <template #section-wasde="{ open, updateOpen }">
        <ChainSection
          chain="balance-sheet"
          title="WASDE 月度供需报告"
          :count="2"
          :open="open"
          @update:open="updateOpen"
        >
          <WasdeSection />
        </ChainSection>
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

  // P1-3: 数据健康指示器
  .global-data-health-bar {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 10px 16px;
    margin-bottom: 12px;
    font-size: 13px;
    color: #8a6d3b;
    background: #fdf6ec;
    border: 1px solid #f5dab1;
    border-radius: 8px;

    &.is-critical {
      color: #a94442;
      background: #fef0f0;
      border-color: #fbc4c4;

      .health-icon {
        color: #d9534f;
      }
    }

    .health-icon {
      flex-shrink: 0;
      font-size: 16px;
    }

    .health-text {
      flex: 1;
      font-weight: 500;
    }

    .health-hint {
      font-size: 12px;
      color: #999;
      white-space: nowrap;
    }
  }

  // P1-3: 降级板块警告边框
  :deep(.degraded-section) {
    border-left: 3px solid #f5a623;
  }
</style>
