<!--
  UsdaSlaughterSection — USDA 屠宰综合图表 (A2)
  
  数据源：data.overview.slaughterProduction + data.extended.meatStats
  展示：3个图 — 屠宰量趋势/屠宰体重分布/红肉产量
-->
<template>
  <div class="usda-slaughter-section-content" style="display: contents">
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
      <span class="empty-text">暂无 USDA 屠宰数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 图1: 屠宰量趋势 -->
      <ChartTableCard
        v-if="hasSlaughter"
        title="USDA 屠宰量趋势"
        :meta="{ frequency: '年度', source: 'USDA NASS', unit: '百万头' }"
        :option="slaughterTrendOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图2: 屠宰体重分布 -->
      <ChartTableCard
        v-if="hasMeatStats"
        title="USDA 屠宰体重趋势"
        :meta="{ frequency: '年度', source: 'USDA NASS', unit: '磅' }"
        :option="weightTrendOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图3: 红肉产量 -->
      <ChartTableCard
        v-if="hasProduction"
        title="USDA 红肉产量"
        :meta="{ frequency: '年度', source: 'USDA NASS', unit: '十亿磅' }"
        :option="productionTrendOption"
        height="380px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { CountryAggregatedData } from '@/types/cattle-global'

  defineOptions({ name: 'UsdaSlaughterSection' })

  const props = defineProps<{
    data?: CountryAggregatedData
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const slaughterData = computed(() => {
    return props.data?.overview?.slaughterProduction ?? []
  })

  const meatStats = computed(() => {
    return props.data?.extended?.meatStats ?? []
  })

  const hasData = computed(() => {
    return slaughterData.value.length > 0 || meatStats.value.length > 0
  })

  const hasSlaughter = computed(() => {
    return slaughterData.value.length > 0
  })

  const hasProduction = computed(() => {
    return slaughterData.value.some((d) => d.production > 0)
  })

  const hasMeatStats = computed(() => {
    return meatStats.value.length > 0
  })

  /** 屠宰量趋势折线图 */
  const slaughterTrendOption = computed<EChartsCoreOption>(() => {
    const items = slaughterData.value
    if (items.length === 0) return {} as EChartsCoreOption

    const sorted = [...items].sort((a, b) => a.date.localeCompare(b.date))
    const dates = sorted.map((i) => i.date)
    const values = sorted.map((i) => i.slaughter / 1e6) // 转为百万头

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${p.axisValue}</div>
                  <div>${p.marker} 屠宰量: <strong>${p.value?.toFixed(2)} 百万头</strong></div>`
        }
      },
      grid: { left: 60, right: 24, top: 48, bottom: 80 },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '百万头',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => val.toFixed(1)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { lineStyle: { color: 'var(--art-gray-100, #f0f0f0)', type: 'dashed' } }
      },
      series: [
        {
          name: '屠宰量',
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: '#ee6666' },
          itemStyle: { color: '#ee6666' },
          areaStyle: { color: 'rgba(238,102,102,0.1)' },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: '#5470c6', type: 'dashed' }
          }
        }
      ]
    } as EChartsCoreOption
  })

  /** 屠宰体重趋势多线折线图 */
  const weightTrendOption = computed<EChartsCoreOption>(() => {
    const series = meatStats.value
    if (series.length === 0) return {} as EChartsCoreOption

    // 过滤出体重相关指标
    const weightKeywords = ['weight', '体重', 'live', 'dressed', 'carcass']
    const weightSeries = series.filter((s) =>
      weightKeywords.some((kw) => s.name.toLowerCase().includes(kw))
    )

    if (weightSeries.length === 0) return {} as EChartsCoreOption

    // 收集所有日期
    const allDates = Array.from(new Set(weightSeries.flatMap((s) => s.data.map((p) => p.date)))).sort()

    const colors = ['#5470c6', '#ee6666', '#91cc75', '#fac858']

    const lineSeries = weightSeries.map((s, idx) => {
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
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '磅',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { lineStyle: { color: 'var(--art-gray-100, #f0f0f0)', type: 'dashed' } }
      },
      series: lineSeries
    } as EChartsCoreOption
  })

  /** 红肉产量面积图 */
  const productionTrendOption = computed<EChartsCoreOption>(() => {
    const items = slaughterData.value
    if (items.length === 0) return {} as EChartsCoreOption

    const sorted = [...items].sort((a, b) => a.date.localeCompare(b.date))
    const dates = sorted.map((i) => i.date)
    const values = sorted.map((i) => i.production / 1e9) // 转为十亿磅

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${p.axisValue}</div>
                  <div>${p.marker} 红肉产量: <strong>${p.value?.toFixed(2)} 十亿磅</strong></div>`
        }
      },
      grid: { left: 60, right: 24, top: 48, bottom: 80 },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '十亿磅',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => val.toFixed(2)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { lineStyle: { color: 'var(--art-gray-100, #f0f0f0)', type: 'dashed' } }
      },
      series: [
        {
          name: '红肉产量',
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: '#3ba272' },
          itemStyle: { color: '#3ba272' },
          areaStyle: { color: 'rgba(59,162,114,0.15)' },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: '#ee6666', type: 'dashed' }
          }
        }
      ]
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .usda-slaughter-section-content {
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
