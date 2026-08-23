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
        title="屠宰量趋势"
        :meta="{
          frequency: '年度',
          source: 'USDA NASS',
          unit: '百万头',
          updateFrequency: '每周五（周四美东8:30发布）'
        }"
        :option="slaughterTrendOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图2: 屠宰体重分布 -->
      <ChartTableCard
        v-if="hasWeightStats"
        title="屠宰体重趋势"
        :meta="{
          frequency: '月度',
          source: 'USDA NASS',
          unit: '磅',
          updateFrequency: '每周五（周四美东8:30发布）'
        }"
        :option="weightTrendOption"
        height="380px"
        :hide-interpretation="true"
      />

      <!-- 图3: 红肉产量 -->
      <ChartTableCard
        v-if="hasProduction"
        title="红肉产量"
        :meta="{
          frequency: '年度',
          source: 'USDA NASS',
          unit: '十亿磅',
          updateFrequency: '每周五（周四美东8:30发布）'
        }"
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
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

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
    return slaughterData.value.some((d) => d.slaughter > 0)
  })

  const hasProduction = computed(() => {
    return slaughterData.value.some((d) => d.production > 0)
  })

  const _hasMeatStats = computed(() => {
    return meatStats.value.length > 0
  })

  const hasWeightStats = computed(() => {
    const weightKeywords = ['weight', 'live', 'dressed', 'carcass']
    return meatStats.value.some((s) =>
      weightKeywords.some((kw) => s.name.toLowerCase().includes(kw))
    )
  })

  /** 肉类统计指标中文映射（用于屠宰体重趋势图系列名翻译） */
  const MEAT_STATS_CN: Record<string, string> = {
    'Beef / Cold storage': '牛肉 / 冷库',
    'Beef / Commercial production': '牛肉 / 商业产量',
    'Beef / Average live weight': '牛肉 / 平均活重',
    'Beef / Average dressed weight': '牛肉 / 平均胴体重',
    'Veal / Cold storage': '小牛肉 / 冷库',
    'Veal / Commercial production': '小牛肉 / 商业产量',
    'Cattle / Commercial average live weight': '牛 / 商业平均活重',
    'Cattle / Federally inspected average live weight': '牛 / 联邦检验平均活重',
    'Cattle / Federally inspected average dressed weight': '牛 / 联邦检验平均胴体重',
    'Steers / Federally inspected average dressed weight': '阉牛 / 联邦检验平均胴体重',
    'Heifers / Federally inspected average dressed weight': '后备母牛 / 联邦检验平均胴体重',
    'Bulls and stags / Federally inspected average dressed weight': '公牛 / 联邦检验平均胴体重',
    'Cows / Federally inspected average dressed weight': '母牛 / 联邦检验平均胴体重',
    'Calves / Commercial average live weight': '犊牛 / 商业平均活重',
    'Calves / Federally inspected average live weight': '犊牛 / 联邦检验平均活重',
    'Calves / Federally inspected average dressed weight': '犊牛 / 联邦检验平均胴体重'
  }

  function translateMeatStats(name: string): string {
    return MEAT_STATS_CN[name] || name
  }

  /** 屠宰量趋势折线图 */
  const slaughterTrendOption = computed<EChartsCoreOption>(() => {
    const items = slaughterData.value
    if (items.length === 0) return {} as EChartsCoreOption

    const sorted = [...items].sort((a, b) => a.date.localeCompare(b.date))
    const dates = sorted.map((i) => i.date)
    const values = sorted.map((i) => i.slaughter / 1e6) // 转为百万头
    const isMultiYearSl = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(p.axisValue, dates)}</div>
                  <div>${p.marker} 屠宰量: <strong>${p.value?.toFixed(2)} 百万头</strong></div>`
        }
      },
      grid: isMultiYearSl
        ? ZOOM_GRID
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
        axisLabel: {
          formatter: (val: number) => val.toFixed(1)
        }
      },
      dataZoom: isMultiYearSl ? createDataZoom(dates) : undefined,
      series: [
        {
          name: '屠宰量',
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: PALETTE[15] },
          itemStyle: { color: PALETTE[15] },
          areaStyle: { color: PALETTE[15] + '1a' },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: PALETTE[0], type: 'dashed' }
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
    const allDates = Array.from(
      new Set(weightSeries.flatMap((s) => s.data.map((p) => p.date)))
    ).sort()
    const isMultiYearWt = allDates.length > 24

    const lineSeries = weightSeries.map((s, idx) => {
      const dateMap = new Map(s.data.map((p) => [p.date, p.value]))
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name: translateMeatStats(s.name),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
        itemStyle: { color: PALETTE[idx % PALETTE.length] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const rawDate = items[0].axisValue || ''
          const dateLabel = formatTooltipDate(rawDate, allDates)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const val = p.value != null ? `${Number(p.value).toFixed(1)} 磅` : '-'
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
      grid: isMultiYearWt
        ? ZOOM_GRID
        : { left: 60, right: 20, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          interval: Math.max(1, Math.floor(allDates.length / 16)),
          formatter: (value: string) => formatXAxisDate(value, allDates)
        }
      },
      yAxis: {
        type: 'value',
        name: '磅'
      },
      dataZoom: isMultiYearWt ? createDataZoom(allDates) : undefined,
      series: lineSeries
    } as EChartsCoreOption
  })

  /** 红肉产量面积图 */
  const productionTrendOption = computed<EChartsCoreOption>(() => {
    const items = slaughterData.value
    if (items.length === 0) return {} as EChartsCoreOption

    const sorted = [...items].sort((a, b) => a.date.localeCompare(b.date))
    const dates = sorted.map((i) => i.date)
    const values = sorted.map((i) => i.production / 1000) // 百万磅 → 十亿磅
    const isMultiYearPr = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(p.axisValue, dates)}</div>
                  <div>${p.marker} 红肉产量: <strong>${p.value?.toFixed(2)} 十亿磅</strong></div>`
        }
      },
      grid: isMultiYearPr
        ? ZOOM_GRID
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
        name: '十亿磅',
        axisLabel: {
          formatter: (val: number) => val.toFixed(2)
        }
      },
      dataZoom: isMultiYearPr ? createDataZoom(dates) : undefined,
      series: [
        {
          name: '红肉产量',
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2, color: PALETTE[12] },
          itemStyle: { color: PALETTE[12] },
          areaStyle: { color: PALETTE[12] + '26' },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: PALETTE[15], type: 'dashed' }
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
