<!--
  CountryKeyMetricTrend — 关键指标趋势折线图 + ChainSection 包裹

  替代旧 KpiCards 卡片：把每个 KPI 的 sparkline 数据聚合成一个折线图。
  用户偏好：直接看后端数据的时间序列趋势，不接受单值卡片。

  数据源：data.overview.kpis[].sparkline
    - URU: 月度屠宰量（5 年 60 月）
    - BR: 月度 CEPEA 活牛价格（5 年 60 月）
    - AR: 月度 MAGYP 屠宰量（5 年 60 月）
    - 6 国: comtrade 年度出口额（如有）

  P0-1: 按 unit 字段分组，每个单位组渲染一个独立 ChartTableCard，
  避免不同量纲的指标混在同一张图上。
-->
<template>
  <ChainSection
    chain="midstream"
    title="关键指标趋势"
    :count="Object.values(unitGroups).filter((g) => g.length > 0).length"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="cgv2-cs-key-metric">
      <template v-if="Object.values(unitGroups).filter((g) => g.length > 0).length > 0">
        <template v-for="(group, unit) in unitGroups">
          <ChartTableCard
            v-if="group.length > 0"
            :key="unit"
            :title="`KPI 趋势 - ${unit}`"
            :option="groupOptions.get(unit)"
            :meta="groupMeta(unit)"
            :loading="loading"
            height="360px"
          />
        </template>
      </template>
      <div v-else-if="false" class="cgv2-cs-key-metric__empty">
        <CountryEmptyState
          variant="db-missing"
          :meta="{ country: countryId, section: 'keyMetric', field: 'series' }"
        />
      </div>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  defineOptions({ name: 'CountryKeyMetricTrend' })

  import { computed } from 'vue'
  import ChainSection from '../charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import type { PriceSeries } from '@/types/cattle-global'

  const props = defineProps<{
    countryId: string
    subTab?: string
    data: any
    open: boolean
    loading?: boolean
  }>()

  defineEmits<{
    'update:open': [v: boolean]
  }>()

  // 从 data.overview.kpis[].sparkline 聚合 series
  const series = computed<PriceSeries[]>(() => {
    if (!props.data?.overview?.kpis) return []
    const result: PriceSeries[] = []
    for (const k of props.data.overview.kpis) {
      if (k.sparkline && k.sparkline.length >= 2) {
        result.push({
          name: k.label,
          data: k.sparkline,
          unit: k.unit,
          source: k.source || 'INAC'
        } as PriceSeries)
      }
    }
    return result
  })

  // 按 unit 分组
  const unitGroups = computed(() => {
    const groups: Record<string, PriceSeries[]> = {}
    for (const s of series.value) {
      const unit = s.unit || '未知单位'
      if (!groups[unit]) groups[unit] = []
      groups[unit].push(s)
    }
    return groups
  })

  // 每个 unit 组的图表 option
  const groupOptions = computed(() => {
    const map = new Map<string, any>()
    for (const [unit, group] of Object.entries(unitGroups.value)) {
      if (group.length > 0) {
        map.set(unit, buildMultiLineChart(group, `KPI 趋势`))
      }
    }
    return map
  })

  // 每个 unit 组的 meta
  function groupMeta(unit: string) {
    const sources = unitGroups.value[unit]
      .map((s) => (s as any).source || 'INAC')
      .filter((v: string, i: number, a: string[]) => a.indexOf(v) === i)
      .join(' / ')
    return {
      frequency: '月度',
      source: sources || 'INAC',
      unit: unit
    }
  }
</script>

<style scoped lang="scss">
  .cgv2-cs-key-metric {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  // 关键指标段只有 1 张全宽图，让它占满整行（grid 1fr minmax 默认会放 1 列；但 640px min 会双列）
  :deep(.mac-chart-card) {
    min-height: 420px;
  }

  .cgv2-cs-key-metric__empty {
    min-height: 420px;
    background: var(--default-box-color);
    border: 1px dashed var(--default-border);
    border-radius: 8px;
  }
</style>
