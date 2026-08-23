<!--
  NassCattleOnFeedSection — NASS 育肥牛存栏（on feed）图表

  数据源：extended.nassCattleOnFeed (NassCattleOnFeedItem[])
  展示：美国育肥牛（on feed）年度存栏量趋势
-->
<template>
  <div class="nass-on-feed-section-content" style="display: contents">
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
      <span class="empty-text">暂无 NASS 育肥牛存栏数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <ChartTableCard
        title="育肥牛存栏量"
        :meta="{
          frequency: '年度',
          source: 'USDA NASS',
          unit: '千头',
          updateFrequency: '每月15号左右（年中发布）'
        }"
        :option="chartOption"
        height="360px"
        :hide-interpretation="true"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCattleOnFeedItem } from '@/types/cattle-global'
  import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'

  defineOptions({ name: 'NassCattleOnFeedSection' })

  const props = defineProps<{
    data?: NassCattleOnFeedItem[] | null
    loading?: boolean
    error?: string | null
  }>()

  /** 仅保留 INVENTORY 类别（存栏量），排除 OPERATIONS（养殖场数） */
  const inventoryData = computed(() => {
    const raw = props.data ?? []
    return raw.filter((p) => p.category === 'INVENTORY')
  })

  const hasData = computed(() => inventoryData.value.length > 0)

  /** 按年份聚合存栏量 */
  const yearlyData = computed(() => {
    const items = inventoryData.value
    const byYear = new Map<number, number>()
    for (const item of items) {
      byYear.set(item.year, (byYear.get(item.year) || 0) + item.value)
    }
    return Array.from(byYear.entries())
      .sort((a, b) => a[0] - b[0])
      .map(([year, value]) => ({ year, value }))
  })

  const chartOption = computed<EChartsCoreOption>(() => {
    const data = yearlyData.value
    if (data.length === 0) return {} as EChartsCoreOption

    const years = data.map((d) => String(d.year))
    const values = data.map((d) => d.value / 1000) // 转为千头
    const isMultiYear = years.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          const p = Array.isArray(params) ? params[0] : params
          return `<div style="font-weight:bold;margin-bottom:4px">${p.axisValue}</div>
                  <div>${p.marker} 育肥牛存栏: <strong>${p.value?.toFixed(1)} 千头</strong></div>`
        }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID }
        : { left: 60, right: 20, top: 40, bottom: 40, containLabel: true },
      xAxis: {
        type: 'category',
        data: years,
        axisLabel: { fontSize: 11 }
      },
      yAxis: {
        type: 'value',
        name: '千头',
        nameTextStyle: { fontSize: 11, color: '#888' },
        axisLabel: {
          formatter: (val: number) => val.toFixed(0)
        }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(years) } : {}),
      series: [
        {
          name: '育肥牛存栏',
          type: 'bar',
          data: values,
          itemStyle: { color: PALETTE[0] },
          markLine: {
            silent: true,
            data: [{ type: 'average', name: '均值' }],
            lineStyle: { color: PALETTE[7], type: 'dashed' }
          }
        }
      ]
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .nass-on-feed-section-content {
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
