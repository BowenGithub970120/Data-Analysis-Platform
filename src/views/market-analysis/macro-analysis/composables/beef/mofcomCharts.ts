// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * 商务部图表 computed（到港/装船走势 + 多口径对比）
 */
import { computed, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { CHART_COLORS } from './chartColors'
import {
  createBaseOption,
  getEmptyChartOption,
  extractAllSeries,
  getUnifiedDates,
  alignToDates,
  type ImportTimeSeries,
  type SheetData
} from './chartOptions'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'

/** 到港数量可选口径 */
export const ARRIVAL_CALIBERS = ['当期值', '当月值(当月预报)', '下月预报', '下期预报'] as const

/** 装船数量可选口径 */
export const SHIPMENT_CALIBERS = ['当期值', '当月值(当月预报)', '下月预报'] as const

/** 口径 → 展示标签映射 */
export const CALIBER_LABELS: Record<string, string> = {
  '当期值': '当期值',
  '当月值(当月预报)': '当月值(当月预报)',
  '下月预报': '下月预报',
  '下期预报': '下期预报'
}

/** 多口径聚合：将某个口径下所有 series 按日期汇总为单一折线 */
function aggregateCaliberToSingle(sheet: SheetData, unifiedDates: string[]): (number | null)[] {
  const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
  if (!all.length) return unifiedDates.map(() => null)

  const aligned = all.map((s) => alignToDates(s, unifiedDates))
  return unifiedDates.map((_, di) => {
    let sum = 0
    let hasAny = false
    for (const ad of aligned) {
      if (ad[di] != null) {
        sum += ad[di]!
        hasAny = true
      }
    }
    return hasAny ? Math.round(sum * 100) / 100 : null
  })
}

/** 从多口径数据中收集所有系列名称（排除合计），供地区筛选下拉使用 */
export function collectRegionNames(
  sheets: Record<string, SheetData>,
  calibers: readonly string[],
  prefix: string
): string[] {
  const seen = new Set<string>()
  const names: string[] = []
  for (const caliber of calibers) {
    const sheet = sheets[`${prefix}-${caliber}`]
    if (!sheet) continue
    for (const s of extractAllSeries(sheet.pivotRows)) {
      if (s.name !== '合计' && !seen.has(s.name)) {
        seen.add(s.name)
        names.push(s.name)
      }
    }
  }
  names.sort((a, b) => {
    if (a === '合计') return -1
    if (b === '合计') return 1
    return a.localeCompare(b)
  })
  if (!seen.has('合计')) names.unshift('合计')
  return names
}

// ==================== Composable ====================

export function useMofcomCharts(
  chartDataSheets: Ref<Record<string, SheetData>>,
  arrivalCaliber: Ref<string>,
  shipmentCaliber: Ref<string>,
  multiArrivalRegion: Ref<string>,
  multiShipmentRegion: Ref<string>
) {
  const cpiStore = useMacroAnalysisStore()

  // ---- 图1：商务部到港走势（堆积面积图，排除合计）----
  const mofcomArrivalOption = computed<EChartsCoreOption>(() => {
    const dataKey = `mofcom-arrival-${arrivalCaliber.value}`
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return getEmptyChartOption('到港数量')
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return getEmptyChartOption('到港数量')
    const dates = getUnifiedDates(all)
    return createBaseOption(
      '到港数量',
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates),
        color: CHART_COLORS[i % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      })),
      {
        subtitle: `数据源：商务部 | 口径：${CALIBER_LABELS[arrivalCaliber.value] || arrivalCaliber.value} | 更新频率：月度`
      }
    )
  })

  // ---- 图2：商务部装船走势（堆积面积图，排除合计）----
  const mofcomShipmentOption = computed<EChartsCoreOption>(() => {
    const dataKey = `mofcom-shipment-${shipmentCaliber.value}`
    const sheet = chartDataSheets.value[dataKey]
    if (!sheet) return getEmptyChartOption('装船数量')
    const all = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
    if (!all.length) return getEmptyChartOption('装船数量')
    const dates = getUnifiedDates(all)
    return createBaseOption(
      '装船数量',
      dates,
      all.map((s, i) => ({
        name: s.name,
        data: alignToDates(s, dates),
        color: CHART_COLORS[(i + 4) % CHART_COLORS.length],
        stack: 'total',
        areaStyle: true
      })),
      {
        subtitle: `数据源：商务部 | 口径：${CALIBER_LABELS[shipmentCaliber.value] || shipmentCaliber.value} | 更新频率：月度`
      }
    )
  })

  // ---- 图3：到港数量多口径对比（普通折线，非堆叠，按地区筛选）----
  const mofcomArrivalMultiOption = computed<EChartsCoreOption>(() => {
    const sheets = chartDataSheets.value
    const region = multiArrivalRegion.value

    const allCaliberSeries: ImportTimeSeries[] = []
    const validCalibers: string[] = []

    for (const caliber of ARRIVAL_CALIBERS) {
      const dataKey = `mofcom-arrival-${caliber}`
      const sheet = sheets[dataKey]
      if (sheet) {
        const series = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
        allCaliberSeries.push(...series)
        validCalibers.push(caliber)
      }
    }

    if (!allCaliberSeries.length) return getEmptyChartOption('到港数量（多口径对比）')

    const allDates = getUnifiedDates(allCaliberSeries)
    const dateStart = cpiStore.displayDateStart || ''
    const dateEnd = cpiStore.displayDateEnd || ''
    const trimmedDates = allDates
      .filter((d) => !dateStart || d >= dateStart)
      .filter((d) => !dateEnd || d <= dateEnd)
    const startIdx = trimmedDates.findIndex((d) =>
      validCalibers.some((caliber) => {
        const s = sheets[`mofcom-arrival-${caliber}`]
        if (!s) return false
        const target =
          region === '合计'
            ? null
            : extractAllSeries(s.pivotRows).find((ser) => ser.name === region)
        if (region === '合计') {
          const aggregated = aggregateCaliberToSingle(s, trimmedDates)
          return aggregated[trimmedDates.indexOf(d)] != null
        }
        const data = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
        return data[trimmedDates.indexOf(d)] != null
      })
    )
    const dates = startIdx >= 0 ? trimmedDates.slice(startIdx) : trimmedDates

    if (!dates.length) return getEmptyChartOption('到港数量（多口径对比）')

    const seriesConfigs = validCalibers.map((caliber, i) => {
      const dataKey = `mofcom-arrival-${caliber}`
      const sheet = sheets[dataKey]
      const label = CALIBER_LABELS[caliber] || caliber
      if (!sheet) {
        return {
          name: label,
          data: dates.map(() => null),
          color: CHART_COLORS[i % CHART_COLORS.length],
          lineWidth: 2
        }
      }
      let rawData: (number | null)[]
      if (region === '合计') {
        rawData = aggregateCaliberToSingle(sheet, trimmedDates)
      } else {
        const target = extractAllSeries(sheet.pivotRows).find((s) => s.name === region)
        rawData = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
      }
      const data = startIdx >= 0 ? rawData.slice(startIdx) : rawData
      return {
        name: label,
        data,
        color: CHART_COLORS[i % CHART_COLORS.length],
        lineWidth: 2
      }
    })

    if (!seriesConfigs.length) return getEmptyChartOption('到港数量（多口径对比）')

    return createBaseOption('到港数量（多口径对比）', dates, seriesConfigs as any, {
      subtitle: `数据源：商务部 | 地区：${region} | 更新频率：月度`
    })
  })

  // ---- 图4：装船数量多口径对比（普通折线，非堆叠，按地区筛选）----
  const mofcomShipmentMultiOption = computed<EChartsCoreOption>(() => {
    const sheets = chartDataSheets.value
    const region = multiShipmentRegion.value

    const allCaliberSeries: ImportTimeSeries[] = []
    const validCalibers: string[] = []

    for (const caliber of SHIPMENT_CALIBERS) {
      const dataKey = `mofcom-shipment-${caliber}`
      const sheet = sheets[dataKey]
      if (sheet) {
        const series = extractAllSeries(sheet.pivotRows).filter((s) => s.name !== '合计')
        allCaliberSeries.push(...series)
        validCalibers.push(caliber)
      }
    }

    if (!allCaliberSeries.length) return getEmptyChartOption('装船数量（多口径对比）')

    const allDates = getUnifiedDates(allCaliberSeries)
    const dateStart = cpiStore.displayDateStart || ''
    const dateEnd = cpiStore.displayDateEnd || ''
    const trimmedDates = allDates
      .filter((d) => !dateStart || d >= dateStart)
      .filter((d) => !dateEnd || d <= dateEnd)
    const startIdx = trimmedDates.findIndex((d) =>
      validCalibers.some((caliber) => {
        const s = sheets[`mofcom-shipment-${caliber}`]
        if (!s) return false
        const target =
          region === '合计'
            ? null
            : extractAllSeries(s.pivotRows).find((ser) => ser.name === region)
        if (region === '合计') {
          const aggregated = aggregateCaliberToSingle(s, trimmedDates)
          return aggregated[trimmedDates.indexOf(d)] != null
        }
        const data = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
        return data[trimmedDates.indexOf(d)] != null
      })
    )
    const dates = startIdx >= 0 ? trimmedDates.slice(startIdx) : trimmedDates

    if (!dates.length) return getEmptyChartOption('装船数量（多口径对比）')

    const seriesConfigs = validCalibers.map((caliber, i) => {
      const dataKey = `mofcom-shipment-${caliber}`
      const sheet = sheets[dataKey]
      const label = CALIBER_LABELS[caliber] || caliber
      if (!sheet) {
        return {
          name: label,
          data: dates.map(() => null),
          color: CHART_COLORS[(i + 2) % CHART_COLORS.length],
          lineWidth: 2
        }
      }
      let rawData: (number | null)[]
      if (region === '合计') {
        rawData = aggregateCaliberToSingle(sheet, trimmedDates)
      } else {
        const target = extractAllSeries(sheet.pivotRows).find((s) => s.name === region)
        rawData = target ? alignToDates(target, trimmedDates) : trimmedDates.map(() => null)
      }
      const data = startIdx >= 0 ? rawData.slice(startIdx) : rawData
      return {
        name: label,
        data,
        color: CHART_COLORS[(i + 2) % CHART_COLORS.length],
        lineWidth: 2
      }
    })

    if (!seriesConfigs.length) return getEmptyChartOption('装船数量（多口径对比）')

    return createBaseOption('装船数量（多口径对比）', dates, seriesConfigs as any, {
      subtitle: `数据源：商务部 | 地区：${region} | 更新频率：月度`
    })
  })

  return {
    mofcomArrivalOption,
    mofcomShipmentOption,
    mofcomArrivalMultiOption,
    mofcomShipmentMultiOption
  }
}