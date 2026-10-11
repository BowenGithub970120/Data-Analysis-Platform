<!--
  PasturePdsiSection — 美国 PDSI 干旱指数 Section

  展示美国 15 个主要养牛州的 PDSI（帕默尔干旱指数）月度时间序列。
  PDSI 是干旱黄金标准指标，范围 -10 ~ +10：
    ≤ -4.0  极端干旱
    -3.99 ~ -3.0  严重干旱
    -2.99 ~ -2.0  中度干旱
    -1.99 ~ -1.0  轻微干旱
    -0.99 ~ +0.99  正常
    +1.0 ~ +1.99  轻微湿润
    +2.0 ~ +2.99  中度湿润
    +3.0 ~ +3.99  严重湿润
    ≥ +4.0  极端湿润

  支持两种显示模式（默认折线图，保持既有行为）：
    - 折线图：多州折线 + 州选择器 + 干旱/湿润阈值参考线
    - 热力图：州×月均值热力图（复用 utils/cattle-global/pdsi-heatmap.ts）
-->
<template>
  <div class="pasture-pdsi-section">
    <!-- 显示模式切换（仅数据态展示） -->
    <div v-if="hasData" class="section-controls">
      <div class="control-group">
        <span class="control-label">显示模式：</span>
        <el-radio-group v-model="viewMode" size="small" @change="onViewModeChange">
          <el-radio-button value="heatmap">热力图</el-radio-button>
          <el-radio-button value="line">折线图</el-radio-button>
        </el-radio-group>
      </div>
    </div>

    <!-- 热力图模式：州×月均值矩阵 -->
    <ChartTableCard
      v-if="viewMode === 'heatmap' && heatmapOption"
      title="美国15州 PDSI 干旱指数热力图"
      badge="原始数据"
      :meta="CARD_META"
      :option="heatmapOption"
      height="500px"
    />

    <!-- 折线图模式（默认，保留原有行为） -->
    <ChartTableCard
      v-else-if="viewMode === 'line' && pdsiOption"
      :title="`PDSI 干旱指数 — ${stateLabel}`"
      badge="原始数据"
      :meta="CARD_META"
      :option="pdsiOption"
      height="380px"
    >
      <template #title-extra>
        <div class="control-group">
          <span class="control-label">州：</span>
          <el-select
            v-model="selectedStates"
            multiple
            collapse-tags
            collapse-tags-tooltip
            placeholder="全部养牛州"
            size="small"
            style="width: 320px"
            @change="onFilterChange"
          >
            <el-option
              v-for="state in availableStates"
              :key="state.code"
              :label="`${state.name} (${state.code})`"
              :value="state.code"
            />
          </el-select>
        </div>
      </template>
    </ChartTableCard>

    <!-- 空态 -->
    <div v-else class="section-empty">
      <span class="empty-text">暂无 PDSI 数据</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, computed } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { PdsiStatePoint } from '@/types/cattle-global'
  import { US_CATTLE_STATE_NAMES as STATE_NAMES } from '@/utils/cattle-global/constants'
  import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'
  import { buildPdsiHeatmapOption, type PdsiHeatmapPoint } from '@/utils/cattle-global/pdsi-heatmap'

  defineOptions({ name: 'PasturePdsiSection' })

  const props = defineProps<{
    data?: PdsiStatePoint[] | null
  }>()

  /** 显示模式：折线图（默认）| 热力图 */
  const viewMode = ref<'heatmap' | 'line'>('line')

  /** 卡片 meta（两种模式共用，保持既有数据来源口径） */
  const CARD_META = {
    frequency: '月度',
    source: 'NOAA NCEI / USDA',
    unit: '指数',
    updateFrequency: '每月3-5号（NCEI发布）'
  }

  const hasData = computed(() => !!props.data && props.data.length > 0)

  const selectedStates = ref<string[]>([])

  const availableStates = computed(() => {
    if (!props.data) return []
    const set = new Set<string>()
    for (const p of props.data) {
      set.add(p.stateCode)
    }
    return Array.from(set)
      .sort()
      .map((code) => ({ code, name: STATE_NAMES[code] || code }))
  })

  const stateLabel = computed(() => {
    if (selectedStates.value.length === 0) return '全部养牛州均值'
    if (selectedStates.value.length <= 4)
      return selectedStates.value.map((c) => STATE_NAMES[c] || c).join(', ')
    return `${selectedStates.value.length} 个州`
  })

  /**
   * 热力图 option：将 PdsiStatePoint[]（date:'yyyy-mm'）映射为
   * PdsiHeatmapPoint[]（state=stateCode, month=date 的月份, value=pdsi），
   * 再交给公共 buildPdsiHeatmapOption 构建州×月均值矩阵。
   */
  const heatmapOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null
    const points: PdsiHeatmapPoint[] = props.data.map((p) => ({
      state: p.stateCode,
      month: Number(p.date.split('-')[1]),
      value: p.pdsi
    }))
    return buildPdsiHeatmapOption(points)
  })

  const STATE_COLORS: Record<string, string> = {
    TX: '#ef4444',
    OK: '#f97316',
    MO: '#84cc16',
    NE: '#10b981',
    SD: '#8b5cf6',
    KS: '#f59e0b',
    MT: '#06b6d4',
    KY: '#6366f1',
    FL: '#ec4899',
    ND: '#14b8a6',
    AR: '#a855f7',
    TN: '#eab308',
    IA: '#3b82f6',
    CO: '#64748b',
    WY: '#d946ef'
  }

  const DEFAULT_PALETTE = [
    '#3b82f6',
    '#ef4444',
    '#10b981',
    '#f59e0b',
    '#8b5cf6',
    '#ec4899',
    '#06b6d4',
    '#f97316',
    '#84cc16',
    '#14b8a6',
    '#a855f7',
    '#eab308',
    '#64748b'
  ]

  const pdsiOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null

    const targetStates =
      selectedStates.value.length > 0
        ? selectedStates.value
        : availableStates.value.map((s) => s.code)

    if (targetStates.length === 0) return null

    // 为每个州构建时间序列
    const stateDateMap = new Map<string, Map<string, number[]>>()
    for (const p of props.data) {
      if (!targetStates.includes(p.stateCode)) continue
      if (!stateDateMap.has(p.stateCode)) stateDateMap.set(p.stateCode, new Map())
      const dateMap = stateDateMap.get(p.stateCode)!
      if (!dateMap.has(p.date)) dateMap.set(p.date, [])
      dateMap.get(p.date)!.push(p.pdsi)
    }

    const allDates = new Set<string>()
    for (const [, dateMap] of stateDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()
    const isMultiYear = dates.length > 24

    const series = targetStates.map((code, idx) => {
      const dateMap = stateDateMap.get(code)
      const data = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      const color = STATE_COLORS[code] || DEFAULT_PALETTE[idx % DEFAULT_PALETTE.length]
      return {
        name: `${STATE_NAMES[code] || code} (${code})`,
        type: 'line',
        data,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color }
      }
    })

    // PDSI 参考线：-4(极端干旱), -2(中度干旱), 0(正常), +2(中度湿润), +4(极端湿润)
    const markLines = {
      silent: true,
      symbol: 'none',
      lineStyle: { type: 'dashed', width: 1 },
      data: [
        {
          yAxis: -4,
          label: { formatter: '极端干旱 -4', position: 'start' },
          lineStyle: { color: '#991b1b' }
        },
        {
          yAxis: -2,
          label: { formatter: '中度干旱 -2', position: 'start' },
          lineStyle: { color: getCssVar('--art-error') || '#ef4444' }
        },
        {
          yAxis: 0,
          label: { formatter: '正常 0', position: 'start' },
          lineStyle: { color: '#94a3b8' }
        },
        {
          yAxis: 2,
          label: { formatter: '中度湿润 +2', position: 'start' },
          lineStyle: { color: getCssVar('--art-success') || '#22c55e' }
        },
        {
          yAxis: 4,
          label: { formatter: '极端湿润 +4', position: 'start' },
          lineStyle: { color: '#166534' }
        }
      ]
    }

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const date = params[0].axisValue
          let html = `<div style="font-weight:600;margin-bottom:4px">${formatTooltipDate(String(date), dates)}</div>`
          for (const item of params) {
            const val = typeof item.data === 'number' ? item.data.toFixed(2) : '--'
            const severity = getPdsiSeverity(typeof item.data === 'number' ? item.data : 0)
            html += `<div style="margin-top:2px">${item.marker} ${item.seriesName}：${val} (${severity})</div>`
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
        axisLabel: {
          rotate: dates.length > 40 ? 45 : 0,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: 'PDSI 指数',
        min: -10,
        max: 10,
        axisLabel: {
          formatter: (v: number) => v.toFixed(0)
        }
      },
      series: series.map((s) => ({
        ...s,
        markLine: markLines
      }))
    } as EChartsCoreOption
  })

  function getPdsiSeverity(pdsi: number): string {
    if (pdsi <= -4.0) return '极端干旱'
    if (pdsi <= -3.0) return '严重干旱'
    if (pdsi <= -2.0) return '中度干旱'
    if (pdsi <= -1.0) return '轻微干旱'
    if (pdsi <= 1.0) return '正常'
    if (pdsi <= 2.0) return '轻微湿润'
    if (pdsi <= 3.0) return '中度湿润'
    if (pdsi <= 4.0) return '严重湿润'
    return '极端湿润'
  }

  /** 切换显示模式时重置州选择（避免热力图遗留筛选状态） */
  function onViewModeChange() {
    selectedStates.value = []
  }

  function onFilterChange() {}
</script>

<style scoped lang="scss">
  .pasture-pdsi-section {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .section-controls {
    display: flex;
    flex-wrap: wrap;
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

  .section-empty {
    display: flex;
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
