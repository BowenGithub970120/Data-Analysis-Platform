<!--
  SteerPriceChart — ERS Steer 活畜价格折线图

  展示 ERS Livestock Prices 的 Steer（阉公牛）活畜价格（美元/百磅）。
  按 cost_type 分组，每种 Steer 类型一条折线。

  数据由父组件 USAFeedComposite 预处理后传入。
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="steer-price-section-content" style="display: contents">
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
      <span class="empty-text">暂无 Steer 活畜价格数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      title="Steer 活畜价格"
      :meta="{
        frequency: '月度',
        source: 'USDA ERS Livestock Prices',
        unit: '美元/百磅',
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
  import type { FeedlotCostPoint } from '@/types/cattle-global'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  /** ERS Steer 类型 → 中文标签 */
  const STEER_LABELS: Record<string, string> = {
    'NE Steers 65-80% Choice': '东北部阉公牛 65-80% Choice',
    'TX/OK/NM Steers 35-65% Choice': '德州/俄克拉荷马/新墨西哥阉公牛 35-65% Choice'
  }

  /** 翻译 Steer 类型，无匹配时返回原文 */
  function translateSteerType(ct: string): string {
    return STEER_LABELS[ct] ?? ct
  }

  defineOptions({ name: 'SteerPriceChart' })

  const props = defineProps<{
    data?: FeedlotCostPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  const chartOption = computed<EChartsCoreOption>(() => {
    if (!props.data || props.data.length === 0) return {} as EChartsCoreOption

    // 按 cost_type 分组
    const groups = new Map<string, Map<string, number>>()
    for (const point of props.data) {
      const ct = point.cost_type || 'Unknown'
      if (!groups.has(ct)) {
        groups.set(ct, new Map())
      }
      const dateMap = groups.get(ct)!
      const date = point.report_date
      if (!dateMap.has(date)) {
        dateMap.set(date, point.cost_dollars_per_cwt)
      }
    }

    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()
    const costTypes = Array.from(groups.keys()).sort()

    // 只展示 $/cwt 折线（ERS 数据没有 $/head）
    const series = costTypes.map((ct, idx) => {
      const dateMap = groups.get(ct)!
      const data = allDates.map((d) => {
        const val = dateMap.get(d)
        return val != null ? val : null
      })
      return {
        name: translateSteerType(ct),
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] }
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
          const dateLabel = formatTooltipDate(items[0].axisValue, allDates)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            const marker = p.marker || ''
            const name = p.seriesName || ''
            const rawVal =
              p.value != null ? (typeof p.value === 'object' ? p.value.value : p.value) : ''
            const displayVal =
              typeof rawVal === 'number' ? `${rawVal.toFixed(2)} 美元/百磅` : rawVal
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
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
        : { left: 60, right: 30, top: 40, bottom: 60, containLabel: true },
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
        name: '美元/百磅',
        scale: true
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {}),
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .steer-price-section-content {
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
