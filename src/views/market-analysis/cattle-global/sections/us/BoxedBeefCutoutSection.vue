<!--
  BoxedBeefCutoutSection — USDA MARS Boxed Beef 分割肉价格 Section (Phase 2)

  展示 Choice/Select 等各分割部位的 cutout_value 价格趋势（$/cwt）。
  双折线图：Choice 在左轴，Select 在右轴（可选叠加其他 cutout）。

  数据源：后端 /api/v1/cattle-global/boxed-beef/cutout
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="boxed-beef-section-content" style="display: contents">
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
      <span class="empty-text">暂无 Boxed Beef 分割肉价格数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <ChartTableCard
        title="分割肉价格（$/cwt）"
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
  import type { BoxedBeefPoint } from '@/types/cattle-global'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'BoxedBeefCutoutSection' })

  const props = defineProps<{
    data?: BoxedBeefPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /** 将 cutout_name 英文映射为中文 */
  const CUTOUT_CN: Record<string, string> = {
    Choice: '精选级',
    Select: '优选级',
    'Choice/Select Spread': '精选/优选价差',
    Chuck: '肩肉',
    Round: '后腿肉',
    Rib: '肋排',
    Loin: '腰肉',
    Brisket: '胸肉',
    'Ground Beef': '碎牛肉',
    'Lean Beef': '瘦牛肉',
    '50% Lean': '50%瘦牛肉',
    '90% Lean': '90%瘦牛肉',
    Ribeye: '肉眼',
    Tenderloin: '里脊',
    'Strip Loin': '西冷',
    'Short Rib': '牛小排',
    Flank: '腹肉',
    Plate: '胸腹肉',
    Shank: '牛腱',
    Sirloin: '外脊'
  }

  function translateCutoutName(name: string): string {
    return CUTOUT_CN[name] || name
  }

  /** 按 cutout_name 分组并构建 ECharts 多折线图 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 cutout_name 分组，同时保留 load_count 和变化率字段
    const groups = new Map<
      string,
      Map<
        string,
        {
          price: number
          loadCount: number
          changePrevDay: number | null
          changeWeekAgo: number | null
          changeYearAgo: number | null
          cutoutType: string
        }
      >
    >()
    for (const point of props.data) {
      const name = point.cutout_name || 'Unknown'
      if (!groups.has(name)) {
        groups.set(name, new Map())
      }
      groups.get(name)!.set(point.report_date, {
        price: point.price_dollars_per_cwt,
        loadCount: point.load_count,
        changePrevDay: point.change_prev_day,
        changeWeekAgo: point.change_week_ago,
        changeYearAgo: point.change_year_ago,
        cutoutType: point.cutout_type
      })
    }

    // 收集所有唯一日期（排序）
    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()

    // 为每个 cutout_name 构建 series
    const cutoutNames = Array.from(groups.keys()).sort()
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

    const series = cutoutNames.map((name, idx) => {
      const dateMap = groups.get(name)!
      const data = allDates.map((d) => {
        const agg = dateMap.get(d)
        return agg
          ? {
              value: agg.price,
              loadCount: agg.loadCount,
              changePrevDay: agg.changePrevDay,
              changeWeekAgo: agg.changeWeekAgo,
              changeYearAgo: agg.changeYearAgo,
              cutoutType: agg.cutoutType
            }
          : null
      })
      const color = colors[idx % colors.length]
      return {
        name: translateCutoutName(name),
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
              if (pt.cutoutType) {
                html += `<div style="margin-left:14px;font-size:11px;color:var(--text-secondary,#7987a1)">类型: ${pt.cutoutType}</div>`
              }
              if (pt.loadCount != null) {
                html += `<div style="margin-left:14px;font-size:11px;color:var(--text-secondary,#7987a1)">装运量: ${pt.loadCount}</div>`
              }
              if (pt.changePrevDay != null) {
                const sign = pt.changePrevDay >= 0 ? '+' : ''
                const color = pt.changePrevDay >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">日环比: ${sign}${pt.changePrevDay.toFixed(2)}</div>`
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
  .boxed-beef-section-content {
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
