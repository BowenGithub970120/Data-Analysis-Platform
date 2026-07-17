<!--
  PastureCropProgressSection — 玉米/大豆种植进度 Section

  展示美国各州玉米（CORN）和大豆（SOYBEANS）的种植进度周度数据。
  支持品种选择（CORN/SOYBEANS）、州选择、阶段选择。
  按阶段（PLANTED/EMERGED/GOOD_EXCELLENT/HARVESTED 等）分组折线图。
-->
<template>
  <ChainSection
    chain="drought"
    title="玉米/大豆种植进度"
    :count="1"
    :open="open"
    @update:open="(v: boolean) => $emit('update:open', v)"
  >
    <div class="pasture-crop-controls">
      <div class="control-group">
        <span class="control-label">品种：</span>
        <el-radio-group v-model="selectedCommodity" size="small" @change="onFilterChange">
          <el-radio-button label="CORN">玉米</el-radio-button>
          <el-radio-button label="SOYBEANS">大豆</el-radio-button>
        </el-radio-group>
      </div>
      <div class="control-group">
        <span class="control-label">州：</span>
        <el-select
          v-model="selectedStates"
          multiple
          collapse-tags
          collapse-tags-tooltip
          placeholder="全部州"
          size="small"
          style="width: 320px"
          @change="onFilterChange"
        >
          <el-option v-for="state in availableStates" :key="state" :label="state" :value="state" />
        </el-select>
      </div>
      <div class="control-group">
        <span class="control-label">阶段：</span>
        <el-select
          v-model="selectedStages"
          multiple
          collapse-tags
          collapse-tags-tooltip
          placeholder="主要阶段"
          size="small"
          style="width: 320px"
          @change="onFilterChange"
        >
          <el-option
            v-for="stage in availableStages"
            :key="stage"
            :label="STAGE_LABELS[stage] || stage"
            :value="stage"
          />
        </el-select>
      </div>
    </div>

    <ChartTableCard
      v-if="cropOption"
      :title="`${commodityLabel}种植进度 — ${stateLabel}`"
      :meta="{
        frequency: '周度',
        source: 'USDA NASS',
        unit: '%'
      }"
      :option="cropOption"
      height="420px"
    />

    <div v-else class="section-empty">
      <span class="empty-text">暂无种植进度数据</span>
    </div>
  </ChainSection>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChainSection from '../../components/charts/ChainSection.vue'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PastureCropProgressPoint } from '@/types/cattle-global'

  defineOptions({ name: 'PastureCropProgressSection' })

  const props = defineProps<{
    data?: PastureCropProgressPoint[] | null
    open: boolean
  }>()

  defineEmits<{
    (e: 'update:open', value: boolean): void
  }>()

  const selectedCommodity = ref<'CORN' | 'SOYBEANS'>('CORN')
  const selectedStates = ref<string[]>([])
  const selectedStages = ref<string[]>([])

  const COMMODITY_LABELS: Record<string, string> = { CORN: '玉米', SOYBEANS: '大豆' }
  const commodityLabel = computed(
    () => COMMODITY_LABELS[selectedCommodity.value] || selectedCommodity.value
  )

  // 阶段中文映射
  const STAGE_LABELS: Record<string, string> = {
    PLANTED: '已种植',
    EMERGED: '已出苗',
    SILKING: '抽丝期',
    DOUGHING: '蜡熟期',
    DENTED: '凹粒期',
    MATURE: '成熟期',
    HARVESTED: '已收获',
    GOOD_EXCELLENT: '优良率',
    VERY_POOR_POOR: '差劣率',
    FAIR: '一般率',
    BLOOMING: '开花期',
    SETTING_PODS: '结荚期',
    DROPPING_LEAVES: '落叶期',
    POOR: '差',
    VERY_POOR: '极差',
    GOOD: '良好',
    EXCELLENT: '优秀'
  }

  // 过滤当前品种的数据
  const filteredData = computed(() => {
    if (!props.data) return []
    return props.data.filter((p) => p.commodity === selectedCommodity.value)
  })

  const availableStates = computed(() => {
    const set = new Set<string>()
    for (const p of filteredData.value) {
      if (p.stateName) set.add(p.stateName)
    }
    return Array.from(set).sort()
  })

  const availableStages = computed(() => {
    const set = new Set<string>()
    for (const p of filteredData.value) {
      set.add(p.stage)
    }
    return Array.from(set).sort()
  })

  const stateLabel = computed(() => {
    if (selectedStates.value.length === 0) return '全美均值'
    if (selectedStates.value.length <= 3) return selectedStates.value.join(', ')
    return `${selectedStates.value.length} 个州`
  })

  const STAGE_COLORS: Record<string, string> = {
    PLANTED: '#3b82f6',
    EMERGED: '#10b981',
    GOOD_EXCELLENT: '#22c55e',
    HARVESTED: '#f59e0b',
    SILKING: '#8b5cf6',
    DOUGHING: '#a855f7',
    DENTED: '#7c3aed',
    MATURE: '#f97316',
    VERY_POOR_POOR: '#ef4444',
    FAIR: '#94a3b8',
    BLOOMING: '#ec4899',
    SETTING_PODS: '#db2777',
    DROPPING_LEAVES: '#eab308'
  }

  const DEFAULT_PALETTE = [
    '#3b82f6',
    '#10b981',
    '#22c55e',
    '#f59e0b',
    '#8b5cf6',
    '#ef4444',
    '#94a3b8',
    '#f97316',
    '#ec4899',
    '#06b6d4'
  ]

  const cropOption = computed<EChartsCoreOption | null>(() => {
    if (filteredData.value.length === 0) return null

    const targetStates =
      selectedStates.value.length > 0 ? selectedStates.value : availableStates.value

    // 默认展示主要阶段
    const mainStages = ['PLANTED', 'EMERGED', 'GOOD_EXCELLENT', 'HARVESTED']
    const targetStages =
      selectedStages.value.length > 0
        ? selectedStages.value
        : availableStages.value.filter((s) => mainStages.includes(s)).length > 0
          ? mainStages.filter((s) => availableStages.value.includes(s))
          : availableStages.value

    // 按 (stage, date) 聚合所有选定州的均值
    const stageDateMap = new Map<string, Map<string, number[]>>()
    for (const p of filteredData.value) {
      if (!targetStates.includes(p.stateName)) continue
      if (!targetStages.includes(p.stage)) continue
      if (!stageDateMap.has(p.stage)) stageDateMap.set(p.stage, new Map())
      const dateMap = stageDateMap.get(p.stage)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      dateMap.get(p.date)!.push(p.value)
    }

    const allDates = new Set<string>()
    for (const [, dateMap] of stageDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()
    const isMultiYear = dates.length > 52

    const series = targetStages.map((stage, idx) => {
      const dateMap = stageDateMap.get(stage)
      const data = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      const color = STAGE_COLORS[stage] || DEFAULT_PALETTE[idx % DEFAULT_PALETTE.length]
      return {
        name: STAGE_LABELS[stage] || stage,
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const date = params[0].axisValue
          let html = `<div style="font-weight:600;margin-bottom:4px">${date}</div>`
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
        ? { dataZoom: [{ type: 'slider', bottom: 30, height: 16 }, { type: 'inside' }] }
        : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: { rotate: dates.length > 40 ? 45 : 0 }
      },
      yAxis: {
        type: 'value',
        name: '%',
        min: 0,
        max: 100,
        axisLabel: { formatter: (v: number) => v + '%' }
      },
      series
    } as EChartsCoreOption
  })

  function onFilterChange() {}
</script>

<style scoped lang="scss">
  .pasture-crop-controls {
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
