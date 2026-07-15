<!--
  BoxedBeefCutoutSection — USDA MARS Boxed Beef 分割肉价格 Section (Phase 2)

  展示 Choice/Select 等各分割部位的 cutout_value 价格趋势（$/cwt）。
  双折线图：Choice 在左轴，Select 在右轴（可选叠加其他 cutout）。

  数据源：后端 /api/v1/cattle-global/boxed-beef/cutout
-->
<template>
  <ChainSection
    chain="boxed-beef"
    title="Boxed Beef 分割肉价格"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="boxed-beef-section-content">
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
          title="Boxed Beef Cutout（$/cwt）"
          :meta="{ frequency: '周度', source: 'USDA AMS MARS', unit: '$/cwt' }"
          :option="chartOption"
          height="400px"
        />
      </template>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { BoxedBeefPoint } from '@/types/cattle-global'
  import { makeTooltipFormatter, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'BoxedBeefCutoutSection' })

  const props = defineProps<{
    data?: BoxedBeefPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const hasData = computed(() => {
    return props.data && props.data.length > 0
  })

  /** 按 cutout_name 分组并构建 ECharts 多折线图 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按 cutout_name 分组
    const groups = new Map<string, Map<string, number>>()
    for (const point of props.data) {
      const name = point.cutout_name || 'Unknown'
      if (!groups.has(name)) {
        groups.set(name, new Map())
      }
      groups.get(name)!.set(point.report_date, point.price_dollars_per_cwt)
    }

    // 收集所有唯一日期（排序）
    const allDates = Array.from(new Set(props.data.map((p) => p.report_date))).sort()

    // 为每个 cutout_name 构建 series
    const cutoutNames = Array.from(groups.keys()).sort()
    const colors = [
      '#3b82f6',
      '#f59e0b',
      '#10b981',
      '#ef4444',
      '#8b5cf6',
      '#ec4899',
      '#06b6d4',
      '#f97316'
    ]

    const series = cutoutNames.map((name, idx) => {
      const dateMap = groups.get(name)!
      const data = allDates.map((d) => dateMap.get(d) ?? null)
      return {
        name,
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 2, color: colors[idx % colors.length] },
        areaStyle: {
          color: {
            type: 'linear' as const,
            x: 0,
            y: 0,
            x2: 0,
            y2: 1,
            colorStops: [
              { offset: 0, color: colors[idx % colors.length] + '33' },
              { offset: 1, color: colors[idx % colors.length] + '05' }
            ]
          }
        }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: makeTooltipFormatter(allDates)
      },
      legend: {
        data: cutoutNames,
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 },
        type: 'scroll'
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: '3%',
        top: 40,
        containLabel: true
      },
      xAxis: {
        type: 'category',
        data: allDates,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          rotate: allDates.length > 30 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, allDates)
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '$/cwt',
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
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
