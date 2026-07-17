<!--
  ErsLivestockOutlookSection — USDA ERS Livestock Outlook 牛肉展望折线图

  展示产量/消费/出口/进口/价格的预测与实际数据。
  预测值用虚线，实际值用实线。
  数据由 usa-extended-aggregator 拉取后传入。
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="ers-livestock-outlook-section-content" style="display: contents">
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
      <span class="empty-text">暂无牛肉供需展望数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      title="牛肉供需展望（USDA ERS）"
      :meta="{
        frequency: '年度+季度',
        source: 'USDA ERS Livestock, Dairy, and Poultry Outlook',
        unit: '百万磅 / $/cwt'
      }"
      :option="chartOption"
      height="420px"
      :hide-interpretation="true"
    />
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { ErsLivestockOutlookPoint } from '@/types/cattle-global'

  defineOptions({ name: 'ErsLivestockOutlookSection' })

  const props = defineProps<{
    data?: ErsLivestockOutlookPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /** 将 category 英文映射为中文 */
  const CATEGORY_CN: Record<string, string> = {
    Production: '产量',
    Consumption: '消费量',
    Exports: '出口量',
    Imports: '进口量',
    Price: '价格'
  }

  function translateCategory(cat: string): string {
    return CATEGORY_CN[cat] || cat
  }

  const chartOption = computed<EChartsCoreOption>(() => {
    if (!props.data || props.data.length === 0) return {} as EChartsCoreOption

    // 按 category 分组，每组内按年份排序
    const groups = new Map<string, { year: number; value: number; isForecast: boolean }[]>()
    for (const p of props.data) {
      const cat = p.category
      if (!groups.has(cat)) groups.set(cat, [])
      groups.get(cat)!.push({ year: p.year, value: p.value, isForecast: p.is_forecast })
    }

    // 排序每组数据
    for (const [, arr] of groups) {
      arr.sort((a, b) => a.year - b.year)
    }

    const categories = Array.from(groups.keys()).sort()
    const allYears = Array.from(new Set(props.data.map((p) => p.year))).sort()
    const colors = [
      '#5470c6',
      '#91cc75',
      '#fac858',
      '#ee6666',
      '#73c0de',
      '#3ba272',
      '#fc8452',
      '#9a60b4',
      '#ea7ccc',
      '#c1232b'
    ]

    const series: any[] = []
    categories.forEach((cat, idx) => {
      const points = groups.get(cat)!
      const color = colors[idx % colors.length]
      // 实际值系列（实线）
      const actualData = allYears.map((yr) => {
        const pt = points.find((p) => p.year === yr && !p.isForecast)
        return pt ? pt.value : null
      })
      if (actualData.some((v) => v !== null)) {
        series.push({
          name: `${translateCategory(cat)}（实际）`,
          type: 'line',
          data: actualData,
          smooth: true,
          symbol: 'circle',
          symbolSize: 4,
          lineStyle: { width: 2, color },
          itemStyle: { color }
        })
      }
      // 预测值系列（虚线）
      const forecastData = allYears.map((yr) => {
        const pt = points.find((p) => p.year === yr && p.isForecast)
        return pt ? pt.value : null
      })
      if (forecastData.some((v) => v !== null)) {
        series.push({
          name: `${translateCategory(cat)}（预测）`,
          type: 'line',
          data: forecastData,
          smooth: true,
          symbol: 'diamond',
          symbolSize: 4,
          lineStyle: { width: 2, color, type: 'dashed' },
          itemStyle: { color }
        })
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = `${items[0].axisValue}年`
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const val = p.value != null ? p.value : ''
            const displayVal =
              typeof val === 'number'
                ? val >= 1000
                  ? val.toLocaleString('en-US', { maximumFractionDigits: 1 })
                  : val.toFixed(1)
                : val
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 34,
        type: 'plain',
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: allYears.map(String),
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .ers-livestock-outlook-section-content {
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
