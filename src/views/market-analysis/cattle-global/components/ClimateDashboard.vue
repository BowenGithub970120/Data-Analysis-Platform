<template>
  <div class="climate-dashboard">
    <!-- 头部标题 -->
    <div class="climate-dashboard__header">
      <h2 class="climate-dashboard__title">气候数据</h2>
    </div>

    <!-- 加载中骨架屏 -->
    <div v-if="loading" class="climate-dashboard__loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 数据为空 -->
    <div v-else-if="!hasData" class="climate-dashboard__empty">
      <el-empty description="暂无气候数据" />
    </div>

    <!-- 数据内容 -->
    <template v-else-if="data">
      <!-- 温度趋势 -->
      <ChartCard
        title="温度趋势"
        :option="buildAreaChart(filteredTemperature, '温度趋势 (°C)', '#ef4444', CLIMATE_META.temperature)"
        :loading="false"
        :meta="CLIMATE_META.temperature"
        height="360px"
      />

      <!-- SOI指数（南方涛动） -->
      <ChartCard
        title="SOI指数"
        :option="buildAreaChart(filteredPrecipitation, 'SOI指数', '#3b82f6', CLIMATE_META.soi)"
        :loading="false"
        :meta="CLIMATE_META.soi"
        height="360px"
      />

      <!-- ENSO指数 -->
      <ChartCard
        title="ENSO指数"
        :option="buildMultiLineChart([ensoSeries], 'ENSO指数', CLIMATE_META.enso)"
        :loading="false"
        :meta="CLIMATE_META.enso"
        height="360px"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  /**
   * ClimateDashboard - 气候数据展示仪表盘
   *
   * 展示三个气候指标：温度趋势、降水量、ENSO指数。
   * 使用 ChartCard 包裹 EChartsWrapper 渲染，保持与项目一致的视觉风格。
   */
  defineOptions({ name: 'ClimateDashboard' })

  import { computed } from 'vue'
  import type { ClimateData, PriceSeries, ChartMeta } from '@/types/cattle-global'
  import { buildAreaChart, buildMultiLineChart } from '@/utils/cattle-global/echarts-builder'
  import { CLIMATE_META } from '@/utils/cattle-global/country-aggregator'
  // PR-3 (A5): 直接 import _shared/ChartTableCard，跳过 compat 壳
  import ChartCard from '../../_shared/ChartTableCard.vue'

  // ── Props ──

  const props = defineProps<{
    /** 气候数据 */
    data: ClimateData | null
    /** 是否加载中 */
    loading: boolean
    /** D6: 显示日期范围起始（YYYY-MM-DD），null 表示不限 */
    dateStart?: string | null
    /** D6: 显示日期范围结束（YYYY-MM-DD），null 表示不限 */
    dateEnd?: string | null
  }>()

  // ── D6: 日期过滤 ──

  /** 按日期范围过滤 PricePoint 数组 */
  function filterByDate<T extends { date: string }>(items: T[]): T[] {
    const start = props.dateStart
    const end = props.dateEnd
    if (!start && !end) return items
    return items.filter((item) => {
      if (start && item.date < start) return false
      if (end && item.date > end) return false
      return true
    })
  }

  // ── 计算属性 ──

  /** 是否有任意气候数据 */
  const hasData = computed(() => {
    if (!props.data) return false
    return (
      props.data.temperature.length > 0 ||
      props.data.precipitation.length > 0 ||
      props.data.enso.length > 0
    )
  })

  /** D6: 按日期范围过滤后的温度数据 */
  const filteredTemperature = computed(() => {
    if (!props.data) return []
    return filterByDate(props.data.temperature)
  })

  /** D6: 按日期范围过滤后的SOI数据 */
  const filteredPrecipitation = computed(() => {
    if (!props.data) return []
    return filterByDate(props.data.precipitation)
  })

  /** D6: 按日期范围过滤后的ENSO数据 */
  const filteredEnso = computed(() => {
    if (!props.data) return []
    return filterByDate(props.data.enso)
  })

  /** 将 ENSO 的 PricePoint[] 包装为 PriceSeries（适配 buildMultiLineChart） */
  const ensoSeries = computed<PriceSeries>(() => ({
    name: 'ENSO',
    data: filteredEnso.value,
    unit: '指数',
  }))
</script>

<style scoped lang="scss">
  .climate-dashboard {
    display: flex;
    flex-direction: column;
    gap: 16px;

    @media (max-width: 767.98px) {
      gap: 12px;
    }
  }

  .climate-dashboard__header {
    margin-bottom: 4px;
  }

  .climate-dashboard__title {
    margin: 0;
    font-size: 22px;
    font-weight: 700;
    color: var(--text-primary);

    @media (max-width: 767.98px) {
      font-size: 18px;
    }
  }

  .climate-dashboard__loading,
  .climate-dashboard__empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 400px;

    @media (max-width: 767.98px) {
      min-height: 300px;
    }
  }

  .climate-dashboard__loading {
    padding: 24px;
  }

  .climate-dashboard__no-data {
    display: flex;
    align-items: center;
    justify-content: center;
    height: 100%;
    min-height: 200px;
    font-size: 13px;
    color: var(--text-muted);
  }
</style>
