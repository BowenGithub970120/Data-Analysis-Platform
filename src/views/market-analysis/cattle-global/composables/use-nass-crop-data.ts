/**
 * useNassCropData — NASS 作物进度数据逻辑
 *
 * 从 NassCropProgressSection 提取：
 * - 数据过滤与默认值初始化
 * - 按州对比图表 option 计算
 * - 按阶段趋势图表 option 计算
 */
import { ref, computed, watch } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import type { NassCropProgressPoint } from '@/types/cattle-global'
import { formatXAxisDate } from '@/utils/cattle-global/date-format'
import {
  STAGE_LABELS,
  COMMODITY_LABELS,
  STAGE_COLORS,
  MAIN_STAGES,
  STAGE_ORDER,
  US_STATE_LABELS
} from '@/views/market-analysis/cattle-global/sections/us/crop-progress-labels'

export function useNassCropData(data: () => NassCropProgressPoint[] | null | undefined) {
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
  const hasData = computed(() => {
    const d = data()
    return d != null && d.length > 0
  })

  const availableCommodities = computed(() => {
    const d = data()
    if (!d) return ['Corn', 'Soybeans']
    const set = new Set<string>()
    for (const p of d) {
      set.add(p.commodity)
    }
    const arr = Array.from(set).sort()
    return arr.length > 0 ? arr : ['Corn', 'Soybeans']
  })

  const availableYears = computed(() => {
    const d = data()
    if (!d) return []
    const set = new Set<number>()
    for (const p of d) {
      set.add(p.year)
    }
    return Array.from(set).sort((a, b) => b - a)
  })

  /** 按州对比：当前品种下的所有阶段 */
  const availableStages = computed(() => {
    const d = data()
    if (!d)
      return STAGE_ORDER.filter(
        (s) =>
          !s.includes('_RATING') &&
          !s.includes('GOOD') &&
          !s.includes('FAIR') &&
          !s.includes('POOR')
      )
    const commodityFiltered = d.filter((p) => p.commodity === selectedCommodity.value)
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
    const d = data()
    if (!d) return []
    return d.filter((p) => p.commodity === selectedCommodity.value)
  })

  /** 按阶段趋势：州选项 */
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

  /** 按阶段趋势：阶段选项 */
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
    if (
      availableCommodities.value.length > 0 &&
      !availableCommodities.value.includes(selectedCommodity.value)
    ) {
      selectedCommodity.value = availableCommodities.value[0]
    }
    if (availableStages.value.length > 0 && !availableStages.value.includes(selectedStage.value)) {
      selectedStage.value = availableStages.value[0]
    }
    if (selectedYear.value && !availableYears.value.includes(selectedYear.value as number)) {
      selectedYear.value = ''
    }
    if (selectedStages.value.length === 0 && stageOptions.value.length > 0) {
      const mainAvailable = MAIN_STAGES.filter((s) => stageOptions.value.includes(s))
      if (mainAvailable.length > 0) {
        selectedStages.value = [...mainAvailable]
      }
    }
  }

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
    const d = data()
    if (!d || d.length === 0) return null
    if (viewMode.value !== 'by_state') return null

    let filtered = d.filter(
      (p) => p.commodity === selectedCommodity.value && p.stage === selectedStage.value
    )
    if (selectedYear.value) {
      filtered = filtered.filter((p) => p.year === selectedYear.value)
    }
    if (filtered.length === 0) return null

    const stateMap = new Map<string, Map<string, number>>()
    for (const p of filtered) {
      const key = `${p.state_code} (${p.state_name})`
      if (!stateMap.has(key)) stateMap.set(key, new Map())
      stateMap.get(key)!.set(p.week_ending, p.value)
    }

    const allWeeks = new Set<string>()
    for (const [, weekMap] of stateMap) {
      for (const w of weekMap.keys()) allWeeks.add(w)
    }
    const weeks = Array.from(allWeeks).sort()

    const stateEntries = Array.from(stateMap.entries())
      .sort((a, b) => b[1].size - a[1].size)
      .slice(0, 15)

    const palette = [
      '#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de',
      '#3ba272', '#fc8452', '#9a60b4', '#ea7ccc', '#c1232b',
      '#8b5cf6', '#ec4899', '#06b6d4', '#f97316', '#84cc16'
    ]

    const series = stateEntries.map(([stateName, weekMap], idx) => {
      const chartData = weeks.map((w) => weekMap.get(w) ?? null)
      return {
        name: stateName,
        type: 'line',
        data: chartData,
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
  const stateLabel = computed(() => {
    if (selectedStates.value.length === 0) return '全美均值'
    if (selectedStates.value.length <= 3) {
      return selectedStates.value.map((s) => US_STATE_LABELS[s] || s).join(', ')
    }
    return `${selectedStates.value.length} 个州`
  })

  const byStageChartTitle = computed(() => {
    const parts = [COMMODITY_LABELS[selectedCommodity.value] || selectedCommodity.value]
    parts.push(stateLabel.value)
    if (selectedYear.value) parts.push(String(selectedYear.value))
    return parts.join(' · ')
  })

  const byStageChartOption = computed<EChartsCoreOption | null>(() => {
    if (viewMode.value !== 'by_stage') return null
    if (filteredByCommodity.value.length === 0) return null

    const targetStates =
      selectedStates.value.length > 0
        ? selectedStates.value
        : stateOptions.value.map((s) => s.value)

    let targetStages: string[]
    if (selectedStages.value.length > 0) {
      targetStages = selectedStages.value
    } else {
      const mainAvailable = MAIN_STAGES.filter((s) => stageOptions.value.includes(s))
      targetStages = mainAvailable.length > 0 ? mainAvailable : stageOptions.value
    }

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

    const allDates = new Set<string>()
    for (const [, dateMap] of stageDateMap) {
      for (const d of dateMap.keys()) allDates.add(d)
    }
    const dates = Array.from(allDates).sort()
    const isMultiYear = dates.length > 52

    const series = targetStages.map((stage) => {
      const dateMap = stageDateMap.get(stage)
      const chartData = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      const color = STAGE_COLORS[stage] || '#94a3b8'
      return {
        name: STAGE_LABELS[stage] || stage,
        type: 'line',
        data: chartData,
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

  return {
    // 模式
    viewMode,
    // 共享筛选器
    selectedCommodity,
    selectedYear,
    // 按州对比
    selectedStage,
    // 按阶段趋势
    selectedStates,
    selectedStages,
    // 派生
    hasData,
    availableCommodities,
    availableYears,
    availableStages,
    filteredByCommodity,
    stateOptions,
    stageOptions,
    stateLabel,
    // 图表
    byStateChartTitle,
    byStateChartOption,
    byStageChartTitle,
    byStageChartOption,
    // 常量
    COMMODITY_LABELS,
    STAGE_LABELS,
    US_STATE_LABELS,
    // 方法
    onFilterChange
  }
}
