<!--
  ErsFeedGrainsSection — USDA ERS Feed Grains Yearbook 饲料谷物柱状图

  展示玉米/高粱/大麦/燕麦饲料用量，按 commodity 分组堆叠柱状图。
  数据由 usa-extended-aggregator 拉取后传入。
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="ers-feed-grains-section-content" style="display: contents">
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
      <span class="empty-text">暂无饲料谷物数据</span>
    </div>

    <!-- 数据态 -->
    <ChartTableCard
      v-else
      title="饲料谷物年度用量（按品种）"
      :meta="{
        frequency: '年度（历史数据，不含预测值）',
        source: 'USDA ERS Feed Grains Yearbook',
        unit: '百万蒲式耳'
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
  import type { ErsFeedGrainPoint } from '@/types/cattle-global'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'ErsFeedGrainsSection' })

  const COMMODITY_CN: Record<string, string> = {
    Corn: '玉米',
    Sorghum: '高粱',
    Barley: '大麦',
    Oats: '燕麦',
    Wheat: '小麦',
    Soybeans: '大豆'
  }

  const props = defineProps<{
    data?: ErsFeedGrainPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  const chartOption = computed<EChartsCoreOption>(() => {
    if (!props.data || props.data.length === 0) return {} as EChartsCoreOption

    // 年度数据通常跨多个年份，多年度时启用 ZOOM_GRID + dataZoom，
    // 与同段兄弟图（DroughtMonitor / NassCropProgress）布局一致，避免底部空白。
    const yearsAll = Array.from(new Set(props.data.map((p) => p.year))).sort()
    const isMultiYear = yearsAll.length > 24

    // 过滤出 "Feed and residual use" 指标，按 commodity 分组
    const feedData = props.data.filter((p) => p.metric.includes('Feed'))
    if (feedData.length === 0) {
      // 如果没有 Feed 指标，展示所有数据按 commodity+metric 分组
      const allCommodities = Array.from(new Set(props.data.map((p) => p.commodity))).sort()
      const allYears = Array.from(new Set(props.data.map((p) => p.year))).sort()

      const series = allCommodities.map((comm, idx) => {
        const data = allYears.map((yr) => {
          const point = props.data!.find((p) => p.commodity === comm && p.year === yr)
          return point ? point.value : null
        })
        return {
          name: COMMODITY_CN[comm] || comm,
          type: 'bar' as const,
          data,
          itemStyle: { color: PALETTE[idx % PALETTE.length], borderRadius: [4, 4, 0, 0] }
        }
      })

      return {
        tooltip: {
          trigger: 'axis',
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
          formatter: (params: any) => {
            const items = Array.isArray(params) ? params : [params]
            if (items.length === 0) return ''
            let html = `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(items[0].axisValue, allYears.map(String))}</div>`
            for (const p of items) {
              html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${p.value != null ? p.value.toFixed(1) : '-'}</strong></div>`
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
          data: allYears.map(String),
          axisLabel: {
            formatter: (value: string) => formatXAxisDate(value, allYears.map(String))
          }
        },
        yAxis: {
          type: 'value',
          name: '百万蒲式耳',
          nameTextStyle: { fontSize: 11, color: '#888' }
        },
        ...(isMultiYear ? { dataZoom: createDataZoom(allYears.map(String)) } : {}),
        series
      } as EChartsCoreOption
    }

    // 按 commodity 分组
    const groups = new Map<string, Map<number, number>>()
    const yearsSet = new Set<number>()
    for (const p of feedData) {
      yearsSet.add(p.year)
      if (!groups.has(p.commodity)) groups.set(p.commodity, new Map())
      groups.get(p.commodity)!.set(p.year, p.value)
    }

    const commodities = Array.from(groups.keys()).sort()
    const years = Array.from(yearsSet).sort()

    const series = commodities.map((comm, idx) => {
      const yearMap = groups.get(comm)!
      const data = years.map((yr) => yearMap.get(yr) ?? null)
      return {
        name: COMMODITY_CN[comm] || comm,
        type: 'bar' as const,
        data,
        itemStyle: { color: PALETTE[idx % PALETTE.length], borderRadius: [4, 4, 0, 0] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          let html = `<div style="font-weight:bold;margin-bottom:4px">${formatTooltipDate(items[0].axisValue, years.map(String))}</div>`
          for (const p of items) {
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${p.value != null ? p.value.toFixed(1) : '-'}</strong></div>`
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
        data: years.map(String),
        axisLabel: {
          formatter: (value: string) => formatXAxisDate(value, years.map(String))
        }
      },
      yAxis: {
        type: 'value',
        name: '百万蒲式耳',
        nameTextStyle: { fontSize: 11, color: '#888' }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(years.map(String)) } : {}),
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .ers-feed-grains-section-content {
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
