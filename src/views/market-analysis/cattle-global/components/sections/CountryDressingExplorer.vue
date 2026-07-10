<template>
  <ChartTableCard
    v-if="hasData"
    title="周度出肉率（乌拉圭）"
    :option="option"
    :meta="{ frequency: '月度', source: 'INAC', unit: '4th 出肉率 % · 屠宰头数' }"
    :loading="loading"
    height="360px"
  />
  <div v-else-if="false" class="cgv2-cs-dressing-explorer__empty">
    <CountryEmptyState
      variant="db-missing"
      :meta="{ country: countryId, section: 'midstream', field: 'weekly.dressing' }"
    />
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryDressingExplorer — 乌拉圭 weekly dressing 30K 行（Novillos/Vacas + 头数 + 4th 出肉率）
   * 视图：双轴（柱=头数 + 线=4th 出肉率 %），月聚合展示（2013-09 至今）
   */
  defineOptions({ name: 'CountryDressingExplorer' })

  import { computed } from 'vue'
  import type { CountrySectionProps } from './country-section-types'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { buildDualAxisChart } from '@/utils/cattle-global/echarts-builder'

  const props = defineProps<CountrySectionProps>()

  const hasData = computed(() => (props.data.weeklyDressing?.length ?? 0) > 0)

  const option = computed(() => {
    const wd = props.data.weeklyDressing ?? []
    if (wd.length === 0) return {}
    // yield4th 是 0-1 小数（0.55 = 55%）
    // 4th 出肉率 × 100 = 百分比
    return buildDualAxisChart(
      wd.map((r) => ({ date: r.date, value: r.head })),
      wd.map((r) => ({ date: r.date, value: Math.round(r.yield4th * 10000) / 100 })),
      '屠宰头数',
      '4th 出肉率 (%)'
    )
  })
</script>

<style scoped lang="scss">
  .cgv2-cs-dressing-explorer__empty {
    min-height: 360px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
