<!--
  NassCropProgressSection — NASS 作物进度 Section (Phase 2)

  展示美国各州玉米/大豆的种植进度。
  支持双模式切换：
  - "按州对比"：单阶段 × 多州折线图（Phase 1 逻辑）
  - "按阶段趋势"：多阶段 × 州均值折线图（从 PastureCropProgressSection 迁移）

  数据源：后端 /api/v1/cattle-global/climate/nass-crop
  不再自行包裹 ChainSection，由父 Composite 统一包裹。
-->
<template>
  <div class="nass-crop-section-content" style="display: contents">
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
      <span class="empty-text">暂无 NASS 作物进度数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <!-- 模式切换 -->
      <div class="crop-controls">
        <div class="control-group">
          <span class="control-label">模式：</span>
          <el-radio-group v-model="viewMode" size="small" @change="onFilterChange">
            <el-radio-button value="by_state">按州对比</el-radio-button>
            <el-radio-button value="by_stage">按阶段趋势</el-radio-button>
          </el-radio-group>
        </div>
      </div>

      <!-- 按州对比模式 -->
      <template v-if="viewMode === 'by_state'">
        <div class="crop-controls">
          <div class="control-group">
            <span class="control-label">作物：</span>
            <el-select
              v-model="selectedCommodity"
              size="small"
              style="width: 160px"
              @change="onFilterChange"
            >
              <el-option
                v-for="commodity in availableCommodities"
                :key="commodity"
                :label="commodity"
                :value="commodity"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">阶段：</span>
            <el-select
              v-model="selectedStage"
              size="small"
              style="width: 200px"
              @change="onFilterChange"
            >
              <el-option
                v-for="stage in availableStages"
                :key="stage"
                :label="stage"
                :value="stage"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">年份：</span>
            <el-select
              v-model="selectedYear"
              size="small"
              style="width: 120px"
              clearable
              @change="onFilterChange"
            >
              <el-option
                v-for="year in availableYears"
                :key="year"
                :label="String(year)"
                :value="year"
              />
            </el-select>
          </div>
        </div>
        <ChartTableCard
          v-if="byStateChartOption"
          :title="byStateChartTitle"
          :meta="{ frequency: '周度', source: 'USDA NASS', unit: '%' }"
          :option="byStateChartOption"
          height="420px"
          :hide-interpretation="true"
        />
        <div v-else class="section-empty">
          <span class="empty-text">当前筛选条件下无数据</span>
        </div>
      </template>

      <!-- 按阶段趋势模式 -->
      <template v-else>
        <div class="crop-controls">
          <div class="control-group">
            <span class="control-label">品种：</span>
            <el-radio-group v-model="selectedCommodity" size="small" @change="onFilterChange">
              <el-radio-button v-for="c in availableCommodities" :key="c" :label="c" :value="c">
                {{ COMMODITY_LABELS[c] || c }}
              </el-radio-button>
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
              <el-option
                v-for="state in stateOptions"
                :key="state.value"
                :label="state.label"
                :value="state.value"
              />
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
                v-for="stage in stageOptions"
                :key="stage"
                :label="STAGE_LABELS[stage] || stage"
                :value="stage"
              />
            </el-select>
          </div>
          <div class="control-group">
            <span class="control-label">年份：</span>
            <el-select
              v-model="selectedYear"
              size="small"
              style="width: 120px"
              clearable
              @change="onFilterChange"
            >
              <el-option
                v-for="year in availableYears"
                :key="year"
                :label="String(year)"
                :value="year"
              />
            </el-select>
          </div>
        </div>
        <ChartTableCard
          v-if="byStageChartOption"
          :title="byStageChartTitle"
          :meta="{ frequency: '周度', source: 'USDA NASS', unit: '%' }"
          :option="byStageChartOption"
          height="420px"
          :hide-interpretation="true"
        />
        <div v-else class="section-empty">
          <span class="empty-text">当前筛选条件下无数据</span>
        </div>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, watch } from 'vue'
  import type { EChartsCoreOption } from 'echarts/core'
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import type { NassCropProgressPoint } from '@/types/cattle-global'
  import { formatXAxisDate } from '@/utils/cattle-global/date-format'
  import {
    STAGE_LABELS,
    COMMODITY_LABELS,
    STAGE_COLORS,
    MAIN_STAGES,
    STAGE_ORDER,
    US_STATE_LABELS
  } from './crop-progress-labels'

  defineOptions({ name: 'NassCropProgressSection' })

  const props = defineProps<{
    data?: NassCropProgressPoint[] | null
    loading?: boolean
    error?: string | null
    open: boolean
  }>()

  // ============ 模式 ============
  const viewMode = ref<'by_state' | 'by_stage'>('by_state')

  // ============ 共享筛选器 ============
  const selectedCommodity = ref<string>('Corn')
  const selectedYear = ref<number | ''>('')

  // ============ 按州对比模式专用 ============
  const selectedStage = ref<string>('Planted')

  // ============ 按阶段趋势模式专用 ============
  const selectedStates = ref<string[]>([])
  const selectedStages = ref<string[]>([])

  // ============ 基础派生 ============
  const hasData = computed(() => props.data && props.data.length > 0)

  const availableCommodities = computed(() => {
    if (!props.data) return ['Corn', 'Soybeans']
    const set = new Set<string>()
    for (const p of props.data) {
      set.add(p.commodity)
    }
    const arr = Array.from(set).sort()
    return arr.length > 0 ? arr : ['Corn', 'Soybeans']
  })

  const availableYears = computed(() => {
    if (!props.data) return []
    const set = new Set<number>()
    for (const p of props.data) {
      set.add(p.year)
    }
    return Array.from(set).sort((a, b) => b - a)
  })

  /** 按州对比：当前品种下的所有阶段 */
  const availableStages = computed(() => {
    if (!props.data)
      return STAGE_ORDER.filter(
        (s) =>
          !s.includes('_RATING') &&
          !s.includes('GOOD') &&
          !s.includes('FAIR') &&
          !s.includes('POOR')
      )
    const commodityFiltered = props.data.filter((p) => p.commodity === selectedCommodity.value)
    const set = new Set<string>()
    for (const p of commodityFiltered) {
      set.add(p.stage)
    }
    const arr = Array.from(set).sort((a, b) => {
      const ia = STAGE_ORDER.indexOf(a)
      const ib = STAGE_ORDER.indexOf(b)
      if (ia >= 0 && ib >= 0) return ia - ib
      if (ia >= 0) return -1
      if (ib >= 0) return 1
      return a.localeCompare(b)
    })
    return arr
  })

  /** 按阶段趋势：品种过滤后的数据 */
  const filteredByCommodity = computed(() => {
    if (!props.data) return []
    return props.data.filter((p) => p.commodity === selectedCommodity.value)
  })

  /** 按阶段趋势：州选项（从数据中提取唯一 state_name，去重，中文标签） */
  const stateOptions = computed(() => {
    const seen = new Set<string>()
    const options: { value: string; label: string }[] = []
    for (const p of filteredByCommodity.value) {
      if (!p.state_name || seen.has(p.state_name)) continue
      seen.add(p.state_name)
      options.push({
        value: p.state_name,
        label: US_STATE_LABELS[p.state_name] || `${p.state_code} ${p.state_name}`
      })
    }
    return options.sort((a, b) => a.label.localeCompare(b.label))
  })

  /** 按阶段趋势：阶段选项（从数据中提取唯一 stage，中文标签） */
  const stageOptions = computed(() => {
    const set = new Set<string>()
    for (const p of filteredByCommodity.value) {
      set.add(p.stage)
    }
    return Array.from(set).sort((a, b) => {
      const ia = STAGE_ORDER.indexOf(a)
      const ib = STAGE_ORDER.indexOf(b)
      if (ia >= 0 && ib >= 0) return ia - ib
      if (ia >= 0) return -1
      if (ib >= 0) return 1
      return a.localeCompare(b)
    })
  })

  // ============ 默认值初始化 ============
  function initDefaults() {
    // 共享：品种默认
    if (
      availableCommodities.value.length > 0 &&
      !availableCommodities.value.includes(selectedCommodity.value)
    ) {
      selectedCommodity.value = availableCommodities.value[0]
    }
    // 按州对比：阶段默认
    if (availableStages.value.length > 0 && !availableStages.value.includes(selectedStage.value)) {
      selectedStage.value = availableStages.value[0]
    }
    // 年份默认
    if (selectedYear.value && !availableYears.value.includes(selectedYear.value as number)) {
      selectedYear.value = ''
    }
    // 按阶段趋势：阶段默认（MAIN_STAGES ∩ 可用）
    if (selectedStages.value.length === 0 && stageOptions.value.length > 0) {
      const mainAvailable = MAIN_STAGES.filter((s) => stageOptions.value.includes(s))
      if (mainAvailable.length > 0) {
        selectedStages.value = [...mainAvailable]
      }
    }
  }

  // 数据就绪后初始化默认值
  watch(
    () => hasData.value,
    (ready) => {
      if (ready) initDefaults()
    },
    { immediate: true }
  )

  // ============ 按州对比图表 ============
  const byStateChartTitle = computed(() => {
    const parts = [selectedCommodity.value, selectedStage.value]
    if (selectedYear.value) parts.push(String(selectedYear.value))
    return parts.join(' · ')
  })

  const byStateChartOption = computed<EChartsCoreOption | null>(() => {
    if (!props.data || props.data.length === 0) return null
    if (viewMode.value !== 'by_state') return null

    // 过滤数据
    let filtered = props.data.filter(
      (p) => p.commodity === selectedCommodity.value && p.stage === selectedStage.value
    )
    if (selectedYear.value) {
      filtered = filtered.filter((p) => p.year === selectedYear.value)
    }

    if (filtered.length === 0) return null

    // 按 state 分组，每个 state 一条线
    const stateMap = new Map<string, Map<string, number>>()
    for (const p of filtered) {
      const key = `${p.state_code} (${p.state_name})`
      if (!stateMap.has(key)) stateMap.set(key, new Map())
      stateMap.get(key)!.set(p.week_ending, p.value)
    }

    // 收集所有 week_ending 并排序
    const allWeeks = new Set<string>()
    for (const [, weekMap] of stateMap) {
      for (const w of weekMap.keys()) {
        allWeeks.add(w)
      }
    }
    const weeks = Array.from(allWeeks).sort()

    // 按数据量排序，Top 15 州
    const stateEntries = Array.from(stateMap.entries())
      .sort((a, b) => b[1].size - a[1].size)
      .slice(0, 15)

    // 统一配色
    const palette = [
      '#5470c6',
      '#91cc75',
      '#fac858',
      '#ee6666',
      '#73c0de',
      '#3ba272',
      '#fc8452',
      '#9a60b4',
      '#ea7ccc',
      '#c1232b',
      '#8b5cf6',
      '#ec4899',
      '#06b6d4',
      '#f97316',
      '#84cc16'
    ]

    const series = stateEntries.map(([stateName, weekMap], idx) => {
      const data = weeks.map((w) => weekMap.get(w) ?? null)
      return {
        name: stateName,
        type: 'line',
        data,
        smooth: false,
        symbol: 'none',
        lineStyle: { width: 2, color: palette[idx % palette.length] },
        connectNulls: false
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
          const dateLabel = formatXAxisDate(items[0].axisValue, weeks)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${p.value != null ? p.value.toFixed(1) + '%' : '-'}</strong></div>`
          }
          return html
        }
      },
      legend: {
        type: 'scroll',
        bottom: 34,
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: { left: 48, right: 24, top: 48, bottom: 68 },
      xAxis: {
        type: 'category',
        data: weeks,
        axisLabel: {
          fontSize: 10,
          color: 'var(--text-secondary, #7987a1)',
          rotate: weeks.length > 30 ? 45 : 0,
          interval: Math.max(1, Math.floor(weeks.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, weeks)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '%',
        min: 0,
        max: 100,
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: '{value}%'
        },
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

  // ============ 按阶段趋势图表 ============
  const byStageChartTitle = computed(() => {
    const parts = [COMMODITY_LABELS[selectedCommodity.value] || selectedCommodity.value]
    parts.push(stateLabel.value)
    if (selectedYear.value) parts.push(String(selectedYear.value))
    return parts.join(' · ')
  })

  const stateLabel = computed(() => {
    if (selectedStates.value.length === 0) return '全美均值'
    if (selectedStates.value.length <= 3) {
      return selectedStates.value.map((s) => US_STATE_LABELS[s] || s).join(', ')
    }
    return `${selectedStates.value.length} 个州`
  })

  const byStageChartOption = computed<EChartsCoreOption | null>(() => {
    if (viewMode.value !== 'by_stage') return null
    if (filteredByCommodity.value.length === 0) return null

    // 确定目标州
    const targetStates =
      selectedStates.value.length > 0
        ? selectedStates.value
        : stateOptions.value.map((s) => s.value)

    // 确定目标阶段：用户选择 > MAIN_STAGES ∩ 可用 > 全部可用
    let targetStages: string[]
    if (selectedStages.value.length > 0) {
      targetStages = selectedStages.value
    } else {
      const mainAvailable = MAIN_STAGES.filter((s) => stageOptions.value.includes(s))
      targetStages = mainAvailable.length > 0 ? mainAvailable : stageOptions.value
    }

    // 按年份过滤
    let dataSlice = filteredByCommodity.value
    if (selectedYear.value) {
      dataSlice = dataSlice.filter((p) => p.year === selectedYear.value)
    }

    if (dataSlice.length === 0) return null

    // 按 (stage, week_ending) 聚合所有选定州的均值
    const stageDateMap = new Map<string, Map<string, number[]>>()
    for (const p of dataSlice) {
      if (!targetStates.includes(p.state_name)) continue
      if (!targetStages.includes(p.stage)) continue
      if (!stageDateMap.has(p.stage)) stageDateMap.set(p.stage, new Map())
      const dateMap = stageDateMap.get(p.stage)!
      if (!dateMap.has(p.week_ending)) dateMap.set(p.week_ending, [])
      dateMap.get(p.week_ending)!.push(p.value)
    }

    // 收集所有 week_ending 并排序
    const allDates = new Set<string>()
    for (const [, dateMap] of stageDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()
    const isMultiYear = dates.length > 52

    // 构建 series：每个阶段一条折线（州均值）
    const series = targetStages.map((stage) => {
      const dateMap = stageDateMap.get(stage)
      const data = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      const color = STAGE_COLORS[stage] || '#94a3b8'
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
        backgroundColor: 'var(--default-box-color, #fff)',
        borderColor: 'var(--art-gray-300, #e6eaeb)',
        textStyle: { color: 'var(--text-primary, #323251)', fontSize: 12 },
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
        bottom: 34,
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: isMultiYear
        ? { left: 48, right: 24, bottom: 80, top: 48 }
        : { left: 48, right: 24, bottom: 68, top: 48 },
      ...(isMultiYear
        ? { dataZoom: [{ type: 'slider', bottom: 30, height: 16 }, { type: 'inside' }] }
        : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          fontSize: 10,
          color: 'var(--text-secondary, #7987a1)',
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        name: '%',
        min: 0,
        max: 100,
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          fontSize: 11,
          color: 'var(--text-secondary, #7987a1)',
          formatter: (v: number) => v + '%'
        },
        axisLine: { lineStyle: { color: 'var(--art-gray-300, #e6eaeb)' } },
        splitLine: { show: false }
      },
      series
    } as EChartsCoreOption
  })

  function onFilterChange() {
    // 触发 computed 重新计算
  }
</script>

<style scoped lang="scss">
  .nass-crop-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .crop-view-mode {
    padding: 4px 0;
  }

  .crop-controls {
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
