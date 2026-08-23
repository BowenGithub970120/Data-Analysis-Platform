<!--
  PastureNassSection — 美国牧场状况 (NASS) Section

  展示 USDA NASS 周度牧场状况评级分布（EXCELLENT/GOOD/FAIR/POOR/VERY_POOR）。
  堆叠面积图 + 州选择器，直接消费 NassPastureConditionPoint[]。
-->
<template>
  <ChainSection
    chain="drought"
    title="美国牧场状况"
    :count="1"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="pasture-nass-controls">
      <div class="control-group">
        <span class="control-label">州：</span>
        <el-select
          v-model="selectedState"
          filterable
          placeholder="全美平均"
          size="small"
          style="width: 200px"
          @change="onFilterChange"
        >
          <el-option label="全美 (US)" value="US" />
          <el-option
            v-for="state in availableStates"
            :key="state.code"
            :label="`${state.name} (${state.code})`"
            :value="state.code"
          />
        </el-select>
      </div>
    </div>

    <ChartTableCard
      v-if="chartOption"
      title="牧场状况评级分布"
      badge="原始数据"
      :meta="{
        frequency: '周度',
        source: 'USDA NASS',
        unit: '%',
        updateFrequency: '每周二（周一美东16:00发布）'
      }"
      :option="chartOption"
      height="400px"
    />

    <div v-else class="section-empty">
      <span class="empty-text">暂无 NASS 牧场状况数据</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassPastureConditionPoint } from '@/types/cattle-global'
  import { US_CATTLE_STATE_NAMES as STATE_NAMES } from '@/utils/cattle-global/constants'
  import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

  defineOptions({ name: 'PastureNassSection' })

  const props = defineProps<{
    data?: NassPastureConditionPoint[] | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const selectedState = ref<string>('US')

  const availableStates = computed(() => {
    if (!props.data) return []
    const map = new Map<string, string>()
    for (const p of props.data) {
      if (p.stateCode !== 'US' && p.stateName && !map.has(p.stateCode)) {
        map.set(p.stateCode, p.stateName)
      }
    }
    return Array.from(map.entries())
      .filter(([code]) => code in STATE_NAMES)
      .map(([code, name]) => ({
        code,
        name: STATE_NAMES[code] || name
      }))
      .sort((a, b) => a.code.localeCompare(b.code))
  })

  const CONDITION_CLASSES = ['EXCELLENT', 'GOOD', 'FAIR', 'POOR', 'VERY_POOR'] as const

  const CONDITION_COLORS: Record<string, string> = {
    EXCELLENT: '#22c55e',
    GOOD: '#84cc16',
    FAIR: '#eab308',
    POOR: '#f97316',
    VERY_POOR: '#ef4444'
  }

  const CONDITION_LABELS: Record<string, string> = {
    EXCELLENT: '优秀',
    GOOD: '良好',
    FAIR: '一般',
    POOR: '差',
    VERY_POOR: '很差'
  }

  const chartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    const filtered = props.data.filter((p) => p.stateCode === selectedState.value)
    if (filtered.length === 0) return null

    // 按日期分组，对每个 conditionClass 取均值
    const dateMap = new Map<string, Map<string, number[]>>()
    for (const p of filtered) {
      if (!dateMap.has(p.date)) dateMap.set(p.date, new Map())
      const classMap = dateMap.get(p.date)!
      if (!classMap.has(p.conditionClass)) classMap.set(p.conditionClass, [])
      classMap.get(p.conditionClass)!.push(p.value)
    }

    const dates = Array.from(dateMap.keys()).sort()
    const isMultiYear = dates.length > 52 * 2 // > 2 years of weekly data

    const series = CONDITION_CLASSES.map((cls) => {
      const data = dates.map((d) => {
        const classMap = dateMap.get(d)
        const vals = classMap?.get(cls)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      return {
        name: CONDITION_LABELS[cls] || cls,
        type: 'line',
        data,
        stack: 'total',
        areaStyle: {},
        smooth: false,
        symbol: 'none',
        lineStyle: { width: 1, color: CONDITION_COLORS[cls] },
        itemStyle: { color: CONDITION_COLORS[cls] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const date = params[0].axisValue
          let html = `<div style="font-weight:600;margin-bottom:4px">${formatTooltipDate(date, dates)}</div>`
          for (const item of params) {
            const val = typeof item.data === 'number' ? item.data.toFixed(1) : '--'
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val}%</div>`
          }
          return html
        }
      },
      legend: {
        type: 'scroll',
        bottom: 0,
        textStyle: { fontSize: 11 }
      },
      grid: isMultiYear
        ? { left: '3%', right: '4%', bottom: 80, top: 40, containLabel: true }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear
        ? {
            dataZoom: [{ type: 'slider', bottom: 30, height: 16 }, { type: 'inside' }]
          }
        : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 52 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '%',
        max: 100,
        axisLabel: {
          formatter: (v: number) => `${v}%`
        }
      },
      series
    } as EChartsCoreOption
  })

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .pasture-nass-controls {
    display: flex;
    flex-wrap: wrap;
    grid-column: 1 / -1;
    gap: 16px;
    align-items: center;
    padding: 4px 0;

    .control-group {
      display: flex;
      gap: 6px;
      align-items: center;

      .control-label {
        font-size: 13px;
        color: var(--text-secondary, #666);
        white-space: nowrap;
      }
    }
  }

  .section-empty {
    display: flex;
    grid-column: 1 / -1;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }
</style>
