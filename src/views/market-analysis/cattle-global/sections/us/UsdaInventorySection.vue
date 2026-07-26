<!--
  UsdaInventorySection — USDA 存栏结构堆叠柱状图 (A1)
  
  数据源：data.overview.inventory (ProductionItem[] 含 inventory/slaughter/production)
         + data.midstream.inventoryByCategory (按类别分)
  展示：按牛类分组的年度存栏堆叠柱状图
-->
<template>
  <div class="usda-inventory-section-content" style="display: contents">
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
      <span class="empty-text">暂无 USDA 存栏数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 图1: 存栏总量趋势 -->
      <ChartTableCard
        title="USDA 牛只存栏总量"
        :meta="{ frequency: '年度', source: 'USDA NASS', unit: '百万头' }"
        :option="inventoryTotalOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图2: 存栏按类别堆叠 -->
      <ChartTableCard
        v-if="hasCategoryData"
        title="USDA 存栏结构（按类别）"
        :meta="{ frequency: '年度', source: 'USDA NASS', unit: '百万头' }"
        :option="inventoryByCategoryOption"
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

  defineOptions({ name: 'UsdaInventorySection' })

  const props = defineProps<{
    data?: CountryAggregatedData
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const inventoryData = computed(() => {
    return props.data?.overview?.inventory ?? []
  })

  const categoryData = computed(() => {
    return props.data?.midstream?.inventoryByCategory ?? []
  })

  const hasData = computed(() => {
    return inventoryData.value.length > 0
  })

  const hasCategoryData = computed(() => {
    return categoryData.value.length > 0
  })

  /** 存栏类别中文映射 */
  const CATEGORY_CN: Record<string, string> = {
    'ALL CLASSES': '全部牛只',
    'COWS': '母牛',
    'COWS BEEF': '肉用母牛',
    'COWS MILK': '奶用母牛',
    'HEIFERS': '后备母牛',
    'STEERS': '阉牛',
    'CALVES': '犊牛',
    'BULLS': '公牛',
    'BEEF COWS': '肉用母牛',
    'MILK COWS': '奶用母牛',
    'ALL HEIFERS': '全部后备母牛',
    'STEERS 500+': '阉牛(500磅+)',
    'BULLS 500+': '公牛(500磅+)',
    'CALVES <500': '犊牛(<500磅)',
    'CATTLE ON FEED': '育肥牛'
  }

  function translateCategory(cat: string): string {
    return CATEGORY_CN[cat.toUpperCase()] || cat
  }

  /** 存栏总量趋势折线图 */
  const inventoryTotalOption = computed<EChartsCoreOption>(() => {
    const items = inventoryData.value
    if (items.length === 0) return {} as EChartsCoreOption

    const sorted = [...items].sort((a, b) => a.date.localeCompare(b.date))
    const dates = sorted.map((i) => i.date)
    const values = sorted.map((i) => i.inventory / 1e6) // 转为百万头

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)' },
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${p.axisValue}</div>
                  <div>${p.marker} 存栏量: <strong>${p.value?.toFixed(2)} 百万头</strong></div>`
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
          name: '存栏总量',
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: '#5470c6' },
          itemStyle: { color: '#5470c6' },
          areaStyle: { color: 'rgba(84,112,198,0.1)' },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: '#ee6666', type: 'dashed' }
          }
        }
      ]
    } as EChartsCoreOption
  })

  /** 存栏按类别堆叠柱状图 */
  const inventoryByCategoryOption = computed<EChartsCoreOption>(() => {
    const items = categoryData.value
    if (items.length === 0) return {} as EChartsCoreOption

    // 按日期分组，再按类别聚合
    const byDate = new Map<string, Map<string, number>>()
    for (const item of items) {
      if (!byDate.has(item.date)) byDate.set(item.date, new Map())
      const dateMap = byDate.get(item.date)!
      dateMap.set(item.category, (dateMap.get(item.category) || 0) + item.head)
    }

    const allDates = Array.from(byDate.keys()).sort()
    const allCategories = new Set<string>()
    for (const dateMap of byDate.values()) {
      for (const cat of dateMap.keys()) allCategories.add(cat)
    }
    const sortedCategories = Array.from(allCategories).sort()

    const colors = [
      '#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de',
      '#3ba272', '#fc8452', '#9a60b4', '#ea7ccc', '#c1232b'
    ]

    const series = sortedCategories.map((cat, idx) => {
      const data = allDates.map((d) => {
        const val = byDate.get(d)?.get(cat) ?? 0
        return val / 1e6 // 转为百万头
      })
      return {
        name: translateCategory(cat),
        type: 'bar',
        data,
        stack: 'total',
        emphasis: { focus: 'series' },
        itemStyle: { color: colors[idx % colors.length] },
        barMaxWidth: 40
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
          let html = `<div style="font-weight:bold;margin-bottom:4px">${items[0].axisValue}</div>`
          let total = 0
          for (const p of items) {
            const v = p.value ?? 0
            total += v
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${v.toFixed(2)}M</strong></div>`
          }
          html += `<div style="margin-top:4px;border-top:1px solid var(--el-border-color-lighter);padding-top:2px">合计: <strong>${total.toFixed(2)}M头</strong></div>`
          return html
        }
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
      dataZoom: [
        { type: 'slider', start: 0, end: 100, bottom: 4, height: 16 },
        { type: 'inside', start: 0, end: 100 }
      ],
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .usda-inventory-section-content {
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
