<!--
  DroughtMonitorChart — 美国干旱监测 Section (T05)

  展示美国本土 D0-D4 + None 六级干旱面积百分比堆叠面积图。
  - D4: 异常干旱 (Exceptional)
  - D3: 极端干旱 (Extreme)
  - D2: 严重干旱 (Severe)
  - D1: 中度干旱 (Moderate)
  - D0: 异常干燥 (Abnormally Dry)
  - None: 无干旱

  数据源：后端 /api/v1/cattle-global/drought/monitor
-->
<template>
  <ChainSection
    chain="drought"
    title="美国干旱监测"
    :count="hasData ? 1 : 0"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="drought-section-content">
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
        <span class="empty-text">暂无美国干旱监测数据</span>
      </div>

      <!-- 数据态 -->
      <template v-else>
        <ChartTableCard
          title="美国干旱面积百分比（D0-D4 六级堆叠）"
          :meta="{ frequency: '周度', source: 'U.S. Drought Monitor', unit: '% 面积' }"
          :option="chartOption"
          height="420px"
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
  import type { DroughtMonitorPoint } from '@/types/cattle-global'

  defineOptions({ name: 'DroughtMonitorChart' })

  const props = defineProps<{
    data?: DroughtMonitorPoint[] | null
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

  /** D0-D4 + None 六级堆叠面积图 */
  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    // 按日期排序
    const sorted = [...props.data].sort(
      (a, b) => a.date.localeCompare(b.date)
    )

    const dates = sorted.map((p) => p.date)

    // 六级颜色：D4(最深红) → D3 → D2 → D1 → D0 → None(绿)
    const levels: Array<{
      key: keyof Pick<DroughtMonitorPoint, 'd4' | 'd3' | 'd2' | 'd1' | 'd0' | 'none'>
      name: string
      color: string
    }> = [
      { key: 'd4', name: 'D4 异常干旱', color: '#730000' },
      { key: 'd3', name: 'D3 极端干旱', color: '#e60000' },
      { key: 'd2', name: 'D2 严重干旱', color: '#ff8400' },
      { key: 'd1', name: 'D1 中度干旱', color: '#ffd551' },
      { key: 'd0', name: 'D0 异常干燥', color: '#ffff72' },
      { key: 'none', name: '无干旱', color: '#4daf4a' }
    ]

    const series = levels.map((level) => {
      const data = sorted.map((p) => p[level.key] as number)
      return {
        name: level.name,
        type: 'line' as const,
        data,
        smooth: true,
        symbol: 'none' as const,
        lineStyle: { width: 0, color: level.color },
        itemStyle: { color: level.color },
        areaStyle: { color: level.color },
        stack: 'total',
        emphasis: {
          focus: 'series' as const
        }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--border-color, #e0e0e0)',
        textStyle: { color: 'var(--text-primary, #333)', fontSize: 12 },
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const rawDate = params[0].axisValue
          const parts = (rawDate || '').split('-')
          const dateLabel = parts.length === 3 ? `${parts[0]}年${parts[1]}月${parts[2]}日` : rawDate
          let html = `<strong>${dateLabel}</strong><br/>`
          for (const item of params) {
            html += `<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${item.color};margin-right:6px;"></span>`
            html += `${item.seriesName}: ${item.value != null ? item.value.toFixed(1) + '%' : '-'}<br/>`
          }
          return html
        }
      },
      legend: {
        data: levels.map((l) => l.name),
        top: 0,
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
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
        data: dates,
        boundaryGap: false,
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 10,
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => {
            const parts = value.split('-')
            return parts.length === 3 ? `${parts[1]}-${parts[2]}` : value
          }
        },
        axisLine: { lineStyle: { color: 'var(--border-color, #e0e0e0)' } }
      },
      yAxis: {
        type: 'value',
        name: '%',
        max: 100,
        nameTextStyle: { color: 'var(--text-secondary, #666)', fontSize: 11 },
        axisLabel: {
          color: 'var(--text-secondary, #666)',
          fontSize: 11,
          formatter: '{value}%'
        },
        splitLine: { lineStyle: { color: 'var(--border-color-light, #f0f0f0)' } }
      },
      series
    } as EChartsCoreOption
  })
</script>

<style scoped lang="scss">
  .drought-section-content {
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
    color: var(--el-color-danger, #f56c6c);
    font-size: 14px;
  }

  .empty-text {
    color: var(--text-muted, #999);
    font-size: 14px;
  }
</style>
