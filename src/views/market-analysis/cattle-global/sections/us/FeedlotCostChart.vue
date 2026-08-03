<!--
  FeedlotCostChart — 育肥成本折线图 (T03 P1)

  展示按成本类型（Total Cost of Gain 等）分组的折线图（$/head 和 $/cwt 双轴）。

  数据由父组件 USAFeedComposite 预处理后传入。
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="feedlot-cost-section-content" style="display: contents">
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
      <span class="empty-text">暂无育肥成本数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      title="育肥成本"
      :meta="{
        frequency: '周度',
        source: 'USDA AMS MARS',
        unit: '美元/百磅 + 美元/头',
        updateFrequency: '每月15号左右'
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

  /** USDA MARS 育肥成本类型 → 中文标签 */
  const FEEDLOT_COST_LABELS: Record<string, string> = {
    'Total Cost of Gain': '总增重成本',
    'Feed Cost': '饲料成本',
    Interest: '利息',
    Yardage: '场地费',
    Veterinary: '兽医费',
    'Death Loss': '死淘损失',
    'Other Costs': '其他成本',
    'Total Feed & Yardage': '饲料与场地费合计',
    'Total Non-Feed': '非饲料成本合计',
    'Total All Costs': '全部成本合计',
    Unknown: '未知'
  }

  /** USDA MARS 成本类别 → 中文标签 */
  const COST_CATEGORY_LABELS: Record<string, string> = {
    Feed: '饲料',
    'Non-Feed': '非饲料',
    Total: '合计',
    Interest: '利息',
    Yardage: '场地费',
    Veterinary: '兽医费',
    'Death Loss': '死淘损失',
    Other: '其他'
  }

  /** 翻译成本类型，无匹配时返回原文 */
  function translateCostType(ct: string): string {
    return FEEDLOT_COST_LABELS[ct] ?? ct
  }

  /** 翻译成本类别，无匹配时返回原文 */
  function translateCostCategory(cc: string): string {
    return COST_CATEGORY_LABELS[cc] ?? cc
  }

  /** 单位中文标签（$/cwt → 美元/百磅，$/head → 美元/头） */
  const UNIT_CN = {
    cwt: '美元/百磅',
    head: '美元/头'
  }

  defineOptions({ name: 'FeedlotCostChart' })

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

    // 按 cost_type 分组，同时保留原始字段用于 tooltip
    const groups = new Map<
      string,
      Map<
        string,
        {
          perHead: number
          perCwt: number
          costCategory: string
          changePrevWeek: number | null
          changePrevYear: number | null
        }
      >
    >()
    for (const point of props.data) {
      const ct = point.cost_type || 'Unknown'
      if (!groups.has(ct)) {
        groups.set(ct, new Map())
      }
      const dateMap = groups.get(ct)!
      const date = point.report_date
      if (!dateMap.has(date)) {
        dateMap.set(date, {
          perHead: point.cost_dollars_per_head,
          perCwt: point.cost_dollars_per_cwt,
          costCategory: point.cost_category,
          changePrevWeek: point.change_prev_week,
          changePrevYear: point.change_prev_year
        })
      }
    }

    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()
    const costTypes = Array.from(groups.keys()).sort()

    // 主 Y 轴：$/cwt 折线
    const series = costTypes.map((ct, idx) => {
      const dateMap = groups.get(ct)!
      const data = allDates.map((d) => {
        const agg = dateMap.get(d)
        return agg
          ? {
              value: agg.perCwt,
              isCwt: true,
              perHead: agg.perHead,
              costCategory: agg.costCategory,
              changePrevWeek: agg.changePrevWeek,
              changePrevYear: agg.changePrevYear
            }
          : null
      })
      return {
        name: translateCostType(ct) + '（' + UNIT_CN.cwt + '）',
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
        yAxisIndex: 0
      }
    })

    // 右侧 Y 轴：$/head 虚线系列
    const headSeries = costTypes.map((ct, idx) => {
      const dateMap = groups.get(ct)!
      const data = allDates.map((d) => {
        const agg = dateMap.get(d)
        return agg
          ? {
              value: agg.perHead,
              isCwt: false,
              perHead: agg.perHead,
              costCategory: agg.costCategory,
              changePrevWeek: agg.changePrevWeek,
              changePrevYear: agg.changePrevYear
            }
          : null
      })
      return {
        name: translateCostType(ct) + '（' + UNIT_CN.head + '）',
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 1.5, color: PALETTE[idx % PALETTE.length], type: 'dashed' as const },
        yAxisIndex: 1
      }
    })

    const isMultiYear = allDates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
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
            const displayVal = typeof rawVal === 'number' ? `美元 ${rawVal.toFixed(2)}` : rawVal
            html += `<div style="margin:2px 0">${marker} ${name}: <strong>${displayVal}</strong></div>`
            // 展示变化率（仅 $/cwt 系列，避免重复）
            const pt = p.value && typeof p.value === 'object' ? p.value : null
            if (pt?.isCwt) {
              if (pt.costCategory) {
                html += `<div style="margin-left:14px;font-size:11px;color:var(--text-secondary,#7987a1)">类别: ${translateCostCategory(pt.costCategory)}</div>`
              }
              if (pt.changePrevWeek != null) {
                const sign = pt.changePrevWeek >= 0 ? '+' : ''
                const color = pt.changePrevWeek >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">周环比: ${sign}${pt.changePrevWeek.toFixed(2)}</div>`
              }
              if (pt.changePrevYear != null) {
                const sign = pt.changePrevYear >= 0 ? '+' : ''
                const color = pt.changePrevYear >= 0 ? '#e34d59' : '#00a870'
                html += `<div style="margin-left:14px;font-size:11px;color:${color}">同比: ${sign}${pt.changePrevYear.toFixed(2)}</div>`
              }
            }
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
        ? { ...ZOOM_GRID, right: 60 }
        : { left: 60, right: 60, top: 40, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        }
      },
      yAxis: [
        {
          type: 'value',
          name: UNIT_CN.cwt,
          scale: true
        },
        {
          type: 'value',
          name: UNIT_CN.head,
          scale: true
        }
      ],
      ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {}),
      series: [...series, ...headSeries]
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .feedlot-cost-section-content {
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
