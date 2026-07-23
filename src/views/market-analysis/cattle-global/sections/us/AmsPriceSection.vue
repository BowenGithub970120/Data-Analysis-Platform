<!--
  AmsPriceSection — USDA AMS 批发价格对比图 (A3)
  
  数据源：data.extended.wholesalePrices (usda_wholesale_prices 切 Beef/Pork 等)
  展示：多线折线图，牛肉/猪肉等批发价对比
-->
<template>
  <div class="ams-price-section-content" style="display: contents">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="4" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <span class="error-text">数据加载失败: {{ error }}</span>
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasData" class="section-empty">
      <span class="empty-text">暂无 USDA 批发价格数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      title="USDA 批发价格对比"
      :meta="{ frequency: '月度', source: 'USDA NASS', unit: '美元/单位' }"
      :option="chartOption"
      height="380px"
      :hide-interpretation="true"
    />
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'AmsPriceSection' })

  const props = defineProps<{
    data?: CountryAggregatedData
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const wholesalePrices = computed(() => {
    return props.data?.extended?.wholesalePrices ?? []
  })

  const hasData = computed(() => {
    return wholesalePrices.value.length > 0
  })

  const chartOption = computed<EChartsCoreOption>(() => {
    const series = wholesalePrices.value
    if (series.length === 0) return {} as EChartsCoreOption

    // 收集所有日期
    const allDates = Array.from(new Set(series.flatMap((s) => s.data.map((p) => p.date)))).sort()

    const colors = ['#5470c6', '#ee6666', '#91cc75', '#fac858', '#73c0de', '#fc8452']

    const lineSeries = series.map((s, idx) => {
      const dateMap = new Map(s.data.map((p) => [p.date, p.value]))
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name: s.name,
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color: colors[idx % colors.length] },
        itemStyle: { color: colors[idx % colors.length] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' }
      },
      legend: {
        bottom: 40,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 60, right: 24, top: 48, bottom: 80 },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: allDates.length > 30 ? 45 : 0
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '美元',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { lineStyle: { color: 'var(--art-gray-100, #f0f0f0)', type: 'dashed' } }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series: lineSeries
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .ams-price-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .section-loading,
  .section-error,
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .error-text {
    font-size: 14px;
    color: var(--el-color-danger, #f56c6c);
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }
</style>
