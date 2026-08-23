<!--
  AmsPriceSection — USDA NASS 牛肉批发价格对比图 (A3)
  
  数据源：data.extended.wholesalePrices (usda_wholesale_prices, NASS Quick Stats)
  展示：多线折线图，牛肉品种间批发价对比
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
      title="牛肉批发价格对比"
      :meta="{
        frequency: '月度',
        source: 'USDA NASS Quick Stats',
        unit: '美元/单位',
        updateFrequency: '每月更新'
      }"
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
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  /** USDA 批发价格商品英文 → 中文映射 */
  const WHOLESALE_PRICE_CN: Record<string, string> = {
    Beef: '牛肉',
    Pork: '猪肉',
    Broiler: '肉鸡',
    Turkey: '火鸡',
    Lamb: '羊肉',
    Veal: '小牛肉',
    'All Fresh Beef': '鲜牛肉',
    'Choice Beef': '精选级牛肉',
    'Select Beef': '优选级牛肉',
    'All Pork': '猪肉合计',
    Chicken: '鸡肉',
    Eggs: '鸡蛋',
    Dairy: '奶制品'
  }

  function translatePriceName(name: string): string {
    return WHOLESALE_PRICE_CN[name] || name
  }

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

    const _colors = ['#5470c6', '#ee6666', '#91cc75', '#fac858', '#73c0de', '#fc8452']

    const lineSeries = series.map((s, idx) => {
      const dateMap = new Map(s.data.map((p) => [p.date, p.value]))
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name: translatePriceName(s.name),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
        itemStyle: { color: PALETTE[idx % PALETTE.length] }
      }
    })

    const isMultiYear = allDates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(String(items[0].axisValue ?? ''), allDates)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const val = p.value != null ? `$${Number(p.value).toFixed(2)}` : '-'
            html += `<div style="margin:2px 0">${marker} ${p.seriesName}: <strong>${val}</strong></div>`
          }
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        }
      },
      yAxis: {
        type: 'value',
        name: '美元',
        nameTextStyle: { fontSize: 11, color: '#888' }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {}),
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
