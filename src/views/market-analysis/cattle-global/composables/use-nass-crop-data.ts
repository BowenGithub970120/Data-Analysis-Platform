/**
 * useNassCropData — NASS 作物进度数据逻辑
 *
 * 从 NassCropProgressSection 提取：
 * - 数据过滤与默认值初始化
 * - 按州对比图表 option 计算
 * - 按阶段趋势图表 option 计算
 *
 * 标准化方案（对齐 PPI buildMultiLineChart）：
 * - 颜色用 PALETTE，不手写色板
 * - grid 用 containLabel: true，不手写 splitLine/axisLine/axisLabel 自定义样式
 * - dataZoom 用 ZOOM_GRID + createDataZoom
 * - legend/tooltip 中文化
 * - 默认年份选中当前年份
 */
import { ref, computed, watch } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import type { NassCropProgressPoint } from '@/types/cattle-global'
import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'
import { PALETTE, ZOOM_GRID, createDataZoom } from '@/utils/cattle-global/echarts/common'
import {
  STAGE_LABELS,
  COMMODITY_LABELS,
  MAIN_STAGES,
  STAGE_ORDER,
  US_STATE_LABELS
} from '@/views/market-analysis/cattle-global/sections/us/crop-progress-labels'

/** 当前年份 */
const CURRENT_YEAR = new Date().getFullYear()

export function useNassCropData(data: () => NassCropProgressPoint[] | null | undefined) {
  // ============ 模式 ============
  const viewMode = ref<'by_state' | 'by_stage'>('by_state')

  // ============ 共享筛选器 ============
  const selectedCommodity = ref<string>('Corn')
  const selectedYear = ref<number | ''>(CURRENT_YEAR)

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
    // 默认选中当前年份；若数据中无当前年份则选最新
    if (selectedYear.value) {
      if (!availableYears.value.includes(selectedYear.value as number)) {
        selectedYear.value = availableYears.value.length > 0 ? availableYears.value[0] : ''
      }
    } else {
      selectedYear.value = availableYears.value.length > 0 ? availableYears.value[0] : ''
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

  // ============ 按州对比图表标题（中文化） ============
  const byStateChartTitle = computed(() => {
    const commodityLabel = COMMODITY_LABELS[selectedCommodity.value] || selectedCommodity.value
    const stageLabel = STAGE_LABELS[selectedStage.value] || selectedStage.value
    const parts = [commodityLabel, stageLabel]
    if (selectedYear.value) parts.push(String(selectedYear.value))
    return parts.join(' · ')
  })

  // ============ 按州对比图表 ============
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

    const isMultiYear = weeks.length > 52

    const series = stateEntries.map(([stateName, weekMap], idx) => {
      const chartData = weeks.map((w) => weekMap.get(w) ?? null)
      // 中文化 series name: "TX (Texas)" → "德克萨斯州"
      const stateEnglishName = stateName.replace(/^[A-Z]{2}\s\(/, '').replace(/\)$/, '')
      const cnName = US_STATE_LABELS[stateEnglishName] || stateName
      return {
        name: cnName,
        type: 'line' as const,
        data: chartData,
        smooth: false,
        symbol: 'none',
        lineStyle: { width: 2, color: PALETTE[idx % PALETTE.length] },
        connectNulls: false
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          if (items.length === 0) return ''
          const dateLabel = formatTooltipDate(items[0].axisValue, weeks)
          let html = `<div style="font-weight:bold;margin-bottom:4px">${dateLabel}</div>`
          for (const p of items) {
            html += `<div style="margin:2px 0">${p.marker} ${p.seriesName}: <strong>${p.value != null ? p.value.toFixed(1) + '%' : '-'}</strong></div>`
          }
          return html
        }
      },
      legend: {
        type: 'scroll',
        bottom: 0,
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID, bottom: 80, top: 20 }
        : { left: 48, right: 24, top: 20, bottom: 60, containLabel: true },
      xAxis: {
        type: 'category',
        data: weeks,
        axisLabel: {
          rotate: weeks.length > 30 ? 45 : 0,
          interval: Math.max(1, Math.floor(weeks.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, weeks)
        }
      },
      yAxis: {
        type: 'value',
        name: '%',
        min: 0,
        max: 100,
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          formatter: '{value}%'
        }
      },
      ...(isMultiYear ? { dataZoom: createDataZoom(weeks) } : {}),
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

    const series = targetStages.map((stage, idx) => {
      const dateMap = stageDateMap.get(stage)
      const chartData = dates.map((d) => {
        const vals = dateMap?.get(d)
        if (!vals || vals.length === 0) return null
        return vals.reduce((a, b) => a + b, 0) / vals.length
      })
      return {
        name: STAGE_LABELS[stage] || stage,
        type: 'line' as const,
        data: chartData,
        smooth: true,
        symbol: 'none',
        lineStyle: { width: 1.5, color: PALETTE[idx % PALETTE.length] }
      }
    })

    return {
      tooltip: {
        trigger: 'axis',
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const date = params[0].axisValue
          const dateLabel = formatTooltipDate(date, dates)
          let html = `<div style="font-weight:600;margin-bottom:4px">${dateLabel}</div>`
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
        icon: 'circle',
        itemWidth: 8,
        itemHeight: 8,
        itemGap: 14,
        textStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' }
      },
      grid: isMultiYear
        ? { ...ZOOM_GRID, bottom: 80, top: 20 }
        : { left: 48, right: 24, bottom: 60, top: 20, containLabel: true },
      ...(isMultiYear ? { dataZoom: createDataZoom(dates) } : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: dates.length > 40 ? 45 : 0,
          interval: Math.max(1, Math.floor(dates.length / 20)),
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: '%',
        min: 0,
        max: 100,
        nameTextStyle: { fontSize: 11, color: 'var(--text-secondary, #7987a1)' },
        axisLabel: {
          formatter: (v: number) => v + '%'
        }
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
