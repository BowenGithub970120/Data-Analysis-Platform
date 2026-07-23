<!--
  WeeklySlaughterChart — 周度屠宰堆积折线图 (T03 P1)

  展示按类别（Steers/Heifers/Cows 等）分组的屠宰头数堆积折线图。
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="weekly-slaughter-section-content" style="display: contents">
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
      <span class="empty-text">暂无周度屠宰数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      title="周度屠宰（按类别）"
      :meta="{ frequency: '周度', source: 'USDA AMS MARS', unit: '头' }"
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
  import type { WeeklySlaughterPoint } from '@/types/cattle-global'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'WeeklySlaughterChart' })

  const props = defineProps<{
    data?: WeeklySlaughterPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /** 将 category 英文映射为中文 */
  const CATEGORY_CN: Record<string, string> = {
    Steers: '阉牛',
    Heifers: '母犊牛',
    Cows: '母牛',
    Bulls: '公牛',
    'Total Cattle': '总计'
  }

  function translateCategory(cat: string): string {
    return CATEGORY_CN[cat] || cat
  }

  /** 屠宰头数中文格式化 */
  function formatHeadCount(v: number): string {
    if (v >= 1e6) return `${(v / 1e6).toFixed(1)}M头`
    if (v >= 1e3) return `${(v / 1e3).toFixed(1)}K头`
    return `${v}头`
  }

  const chartOption = computed<EChartsCoreOption>(() => {
    if (!props.data || props.data.length === 0) return {} as EChartsCoreOption

    // 按 category 分组，同时保留 species 和变化率字段
    const groups = new Map<
      string,
      Map<
        string,
        {
          headCount: number
          species: string
          changePrevWeek: number | null
          changePrevYear: number | null
        }
      >
    >()
    for (const point of props.data) {
      const cat = point.category || 'Unknown'
      if (!groups.has(cat)) {
        groups.set(cat, new Map())
      }
      groups.get(cat)!.set(point.report_date, {
        headCount: point.head_count,
        species: point.species,
        changePrevWeek: point.change_prev_week,
        changePrevYear: point.change_prev_year
      })
    }

    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()
    const categories = Array.from(groups.keys()).sort()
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

    // 堆积折线图（line + stack）
    const lineSeries = categories.map((cat, idx) => {
      const dateMap = groups.get(cat)!
      const data = allDates.map((d) => {
        const agg = dateMap.get(d)
        return agg
          ? {
              value: agg.headCount,
              species: agg.species,
              changePrevWeek: agg.changePrevWeek,
              changePrevYear: agg.changePrevYear
            }
          : null
      })
      return {
        name: translateCategory(cat),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: colors[idx % colors.length] },
        itemStyle: { color: colors[idx % colors.length] },
        stack: 'total',
        areaStyle: {
          color: colors[idx % colors.length] + '22'
        }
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
          const dateLabel = formatTooltipDate(items[0].axisValue)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const pt = p.value && typeof p.value === 'object' ? p.value : null
            const rawVal = pt ? pt.value : p.value != null ? p.value : ''
            const displayVal = typeof rawVal === 'number' ? formatHeadCount(rawVal) : rawVal
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
            if (pt) {
              if (pt.species) {
                html += `<div style="margin-left:14px;font-size:11px;color:var(--text-secondary,#7987a1)">品种: ${pt.species}</div>`
              }
              if (pt.changePrevWeek != null) {
                const sign = pt.changePrevWeek >= 0 ? '+' : ''
                const color = pt.changePrevWeek >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">周环比: ${sign}${formatHeadCount(pt.changePrevWeek)}</div>`
              }
              if (pt.changePrevYear != null) {
                const sign = pt.changePrevYear >= 0 ? '+' : ''
                const color = pt.changePrevYear >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">同比: ${sign}${formatHeadCount(pt.changePrevYear)}</div>`
              }
            }
          }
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
      grid: { left: 48, right: 24, top: 48, bottom: 80 },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '头',
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (val: number) => {
            if (val >= 1e6) return (val / 1e6).toFixed(1) + 'M'
            if (val >= 1e3) return (val / 1e3).toFixed(1) + 'K'
            return val.toString()
          }
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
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
  .weekly-slaughter-section-content {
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
