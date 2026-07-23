<!--
  FeederCattleSection — USDA MARS Feeder Cattle 育肥牛拍卖价格 Section (Phase 2)

  展示按重量段分组的加权均价趋势（$/cwt）。
  多折线图：每个 weight_class 一条线。

  数据源：后端 /api/v1/cattle-global/feeder-cattle/prices
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="feeder-cattle-section-content" style="display: contents">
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
      <span class="empty-text">暂无育肥牛拍卖价格数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <ChartTableCard
        title="育肥牛拍卖价格（$/cwt，按重量段）"
        :meta="{ frequency: '周度', source: 'USDA AMS MARS', unit: '$/cwt' }"
        :option="chartOption || {}"
        height="400px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { FeederCattlePoint } from '@/types/cattle-global'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'FeederCattleSection' })

  const props = defineProps<{
    data?: FeederCattlePoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /** 将 weight_class 英文映射为中文 */
  const WEIGHT_CLASS_CN: Record<string, string> = {
    '750-800 lbs': '750-800磅',
    '800-850 lbs': '800-850磅',
    '850-900 lbs': '850-900磅',
    '900-950 lbs': '900-950磅',
    '950-1000 lbs': '950-1000磅',
    '700-750 lbs': '700-750磅',
    '650-700 lbs': '650-700磅',
    '600-650 lbs': '600-650磅',
    '550-600 lbs': '550-600磅',
    '500-550 lbs': '500-550磅',
    '450-500 lbs': '450-500磅',
    '400-450 lbs': '400-450磅'
  }

  function translateWeightClass(wc: string): string {
    if (WEIGHT_CLASS_CN[wc]) return WEIGHT_CLASS_CN[wc]
    // 通用规则：将 "lbs" 替换为 "磅"
    return wc.replace(/\blbs\b/g, '磅')
  }

  /** 按 weight_class 分组并构建 ECharts 多折线图 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 weight_class 分组（取全国加权均价，state 聚合后按日期平均）
    // 同时保留 head_count 和变化率字段（取第一个非空值）
    const groups = new Map<
      string,
      Map<
        string,
        {
          sum: number
          count: number
          headCount: number
          changePrevWeek: number | null
          changeWeekAgo: number | null
          changeYearAgo: number | null
        }
      >
    >()
    for (const point of props.data) {
      const wc = point.weight_class || 'Unknown'
      if (!groups.has(wc)) {
        groups.set(wc, new Map())
      }
      const dateMap = groups.get(wc)!
      const date = point.report_date
      if (!dateMap.has(date)) {
        dateMap.set(date, {
          sum: 0,
          count: 0,
          headCount: 0,
          changePrevWeek: null,
          changeWeekAgo: null,
          changeYearAgo: null
        })
      }
      const agg = dateMap.get(date)!
      agg.sum += point.price_dollars_per_cwt
      agg.count += 1
      agg.headCount += point.head_count
      if (agg.changePrevWeek == null && point.change_prev_week != null)
        agg.changePrevWeek = point.change_prev_week
      if (agg.changeWeekAgo == null && point.change_week_ago != null)
        agg.changeWeekAgo = point.change_week_ago
      if (agg.changeYearAgo == null && point.change_year_ago != null)
        agg.changeYearAgo = point.change_year_ago
    }

    // 收集所有唯一日期（排序）
    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()

    // 为每个 weight_class 构建 series
    const weightClasses = Array.from(groups.keys()).sort()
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

    const series = weightClasses.map((wc, idx) => {
      const dateMap = groups.get(wc)!
      const data = allDates.map((d) => {
        const agg = dateMap.get(d)
        if (!agg || agg.count === 0) return null
        return {
          value: +(agg.sum / agg.count).toFixed(2),
          headCount: agg.headCount,
          changePrevWeek: agg.changePrevWeek,
          changeWeekAgo: agg.changeWeekAgo,
          changeYearAgo: agg.changeYearAgo
        }
      })
      const color = colors[idx % colors.length]
      return {
        name: translateWeightClass(wc),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color },
        areaStyle: {
          color: {
            type: 'linear' as const,
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: color + '33' },
              { offset: 1, color: color + '05' }
            ]
          }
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
            const displayVal = typeof rawVal === 'number' ? `$${rawVal.toFixed(2)}/cwt` : rawVal
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
            if (pt) {
              if (pt.headCount != null && pt.headCount > 0) {
                html += `<div style="margin-left:14px;font-size:11px;color:var(--text-secondary,#7987a1)">交易量: ${pt.headCount.toLocaleString()}头</div>`
              }
              if (pt.changePrevWeek != null) {
                const sign = pt.changePrevWeek >= 0 ? '+' : ''
                const color = pt.changePrevWeek >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">周环比: ${sign}${pt.changePrevWeek.toFixed(2)}</div>`
              }
              if (pt.changeWeekAgo != null) {
                const sign = pt.changeWeekAgo >= 0 ? '+' : ''
                const color = pt.changeWeekAgo >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">周同比: ${sign}${pt.changeWeekAgo.toFixed(2)}</div>`
              }
              if (pt.changeYearAgo != null) {
                const sign = pt.changeYearAgo >= 0 ? '+' : ''
                const color = pt.changeYearAgo >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">年同比: ${sign}${pt.changeYearAgo.toFixed(2)}</div>`
              }
            }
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
        name: '$/cwt',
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
  .feeder-cattle-section-content {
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
