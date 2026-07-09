<template>
  <div class="cgv2-cs-key-metric">
    <ChartTableCard
      v-if="series.length > 0"
      title="关键指标趋势"
      :option="option"
      :meta="meta"
      :loading="loading"
      height="360px"
    />
    <div v-else class="cgv2-cs-key-metric__empty">
      <CountryEmptyState
        variant="db-missing"
        :meta="{ country: countryId, section: 'keyMetric', field: 'series' }"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * CountryKeyMetricTrend — 关键指标趋势折线图
   *
   * 替代旧 KpiCards 卡片：把每个 KPI 的 sparkline 数据聚合成一个折线图。
   * 用户偏好：直接看后端数据的时间序列趋势，不接受单值卡片。
   *
   * 数据源：data.overview.kpis[].sparkline
   *   - URU: 月度屠宰量（5 年 60 月）
   *   - BR: 月度 CEPEA 活牛价格（5 年 60 月）
   *   - AR: 月度 MAGYP 屠宰量（5 年 60 月）
   *   - 6 国: comtrade 年度出口额（如有）
   */
  defineOptions({ name: 'CountryKeyMetricTrend' })

  import { computed } from 'vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import CountryEmptyState from '../empty/CountryEmptyState.vue'
  import { buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import type { PriceSeries } from '@/types/cattle-global'

  const props = defineProps<{
    countryId: string
    series: PriceSeries[]
    loading?: boolean
  }>()

  // meta 源随 series 数量动态生成（每条 KPI 各自的来源）
  const meta = computed(() => {
    const freq = '月度'
    const sources = props.series
      .map((s) => (s as any).source || 'INAC')
      .filter((v, i, a) => a.indexOf(v) === i)
      .join(' / ')
    return {
      frequency: freq,
      source: sources || 'INAC',
      unit: ''
    }
  })

  const option = computed(() => buildMultiLineChart(props.series, '关键指标趋势'))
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