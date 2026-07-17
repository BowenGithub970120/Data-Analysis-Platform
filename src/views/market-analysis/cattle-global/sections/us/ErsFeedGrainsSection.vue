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
      :meta="{ frequency: '年度', source: 'USDA ERS Feed Grains Yearbook', unit: '百万蒲式耳' }"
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
  import type { ErsFeedGrainPoint } from '@/types/cattle-global'

  defineOptions({ name: 'ErsFeedGrainsSection' })

  const COMMODITY_CN: Record<string, string> = {
    'Corn': '玉米',
    'Sorghum': '高粱',
    'Barley': '大麦',
    'Oats': '燕麦',
    'Wheat': '小麦',
    'Soybeans': '大豆',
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
          itemStyle: { color: colors[idx % colors.length], borderRadius: [4, 4, 0, 0] }
        }
      })

      return {
        tooltip: {
          trigger: 'axis',
          backgroundColor: 'var(--default-box-color, #fff)',
          borderColor: 'var(--art-gray-300, #e6eaeb)',
          textStyle: { color: 'var(--text-primary, #323251)', fontSize: 12 },
          formatter: (params: any) => {
            const items = Array.isArray(params) ? params : [params]
            if (items.length === 0) return ''
            let html = `<div style="font-weight:bold;margin-bottom:4px">${items[0].axisValue}年</div>`
            for (const p of items) {
              html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${p.value != null ? p.value.toFixed(1) : '-'}</strong></div>`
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
          data: allYears.map(String),
          axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
          axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
          splitLine: { show: false }
        },
        yAxis: {
          type: 'value',
          name: '百万蒲式耳',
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
        itemStyle: { color: colors[idx % colors.length], borderRadius: [4, 4, 0, 0] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)', fontSize: 12 },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          let html = `<div style="font-weight:bold;margin-bottom:4px">${items[0].axisValue}年</div>`
          for (const p of items) {
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${p.value != null ? p.value.toFixed(1) : '-'}</strong></div>`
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
        data: years.map(String),
        axisLabel: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '百万蒲式耳',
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
