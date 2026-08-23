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
        title="牛只存栏总量"
        :meta="{
          frequency: '年度',
          source: 'USDA NASS',
          unit: '百万头',
          updateFrequency: '1月 & 7月（USDA NASS 存栏报告）'
        }"
        :option="inventoryTotalOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图2: 存栏按类别堆叠 -->
      <ChartTableCard
        v-if="hasCategoryData"
        title="存栏结构（按类别）"
        :meta="{
          frequency: '年度',
          source: 'USDA NASS',
          unit: '百万头',
          updateFrequency: '1月 & 7月（USDA NASS 存栏报告）'
        }"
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
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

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

  /** 存栏类别中文映射（键匹配 nass_cattle_data.class_desc 实际值） */
  const CATEGORY_CN: Record<string, string> = {
    'ALL CLASSES': '全部牛只',
    COWS: '母牛',
    'COWS, BEEF': '肉用母牛',
    'COWS, MILK': '奶用母牛',
    'HEIFERS, GE 500 LBS': '后备母牛(500磅+)',
    'HEIFERS, GE 500 LBS, BEEF REPLACEMENT': '肉用后备母牛(500磅+)',
    'HEIFERS, GE 500 LBS, MILK REPLACEMENT': '奶用后备母牛(500磅+)',
    'HEIFERS, GE 500 LBS, (EXCL REPLACEMENT)': '后备母牛(500磅+,非替代)',
    'HEIFERS & HEIFER CALVES': '后备母牛及犊牛',
    'STEERS, GE 500 LBS': '阉牛(500磅+)',
    'STEERS & STEER CALVES': '阉牛及犊牛',
    'BULLS, GE 500 LBS': '公牛(500磅+)',
    'BULLS & STEERS, INCL BULL & STEER CALVES, GE 1 YEAR': '公牛与阉牛(含犊牛,1岁以上)',
    CALVES: '犊牛',
    'CALVES, LT 1 YEAR': '犊牛(不足1岁)',
    'CALVES & OTHER HEIFERS & STEERS': '犊牛与其他后备母牛及阉牛',
    'INCL CALVES': '含犊牛',
    'INCL CALVES, (EXCL MILK COWS)': '含犊牛(不含奶用母牛)',
    '(EXCL COWS)': '不含母牛',
    // 兼容旧格式
    'COWS BEEF': '肉用母牛',
    'COWS MILK': '奶用母牛',
    'BEEF COWS': '肉用母牛',
    'MILK COWS': '奶用母牛',
    'ALL HEIFERS': '全部后备母牛',
    'STEERS 500+': '阉牛(500磅+)',
    'BULLS 500+': '公牛(500磅+)',
    'CALVES <500': '犊牛(<500磅)',
    'CATTLE ON FEED': '育肥牛',
    HEIFERS: '后备母牛',
    STEERS: '阉牛',
    BULLS: '公牛'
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

    const isMultiYearTotal = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(p.axisValue, dates)}</div>
                  <div>${p.marker} 存栏量: <strong>${p.value?.toFixed(2)} 百万头</strong></div>`
        }
      },
      grid: isMultiYearTotal
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '百万头',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: (val: number) => val.toFixed(1)
        }
      },
      ...(isMultiYearTotal ? { dataZoom: createDataZoom(dates) } : {}),
      series: [
        {
          name: '存栏总量',
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: PALETTE[0] },
          itemStyle: { color: PALETTE[0] },
          areaStyle: { color: PALETTE[0] + '1a' },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: PALETTE[7], type: 'dashed' }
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
    const isMultiYearCat = allDates.length > 24
    const allCategories = new Set<string>()
    for (const dateMap of byDate.values()) {
      for (const cat of dateMap.keys()) allCategories.add(cat)
    }
    const sortedCategories = Array.from(allCategories).sort()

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
        itemStyle: { color: PALETTE[idx % PALETTE.length] },
        barMaxWidth: 40
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          let html = `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(items[0].axisValue, allDates)}</div>`
          let total = 0
          for (const p of items) {
            const v = p.value ?? 0
            total += v
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${v.toFixed(2)}百万</strong></div>`
          }
          html += `<div style="margin-top:4px;border-top:1px solid var(--el-border-color-lighter);padding-top:2px">合计: <strong>${total.toFixed(2)}百万头</strong></div>`
          return html
        }
      },
      legend: {
        bottom: 0,
        type: 'scroll',
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYearCat
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          formatter: (value: string) => formatXAxisDate(value, allDates)
        }
      },
      yAxis: {
        type: 'value',
        name: '百万头',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: (val: number) => val.toFixed(1)
        }
      },
      ...(isMultiYearCat ? { dataZoom: createDataZoom(allDates) } : {}),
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
