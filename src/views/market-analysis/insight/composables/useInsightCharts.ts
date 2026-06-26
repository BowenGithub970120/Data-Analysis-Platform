/**
 * useInsightCharts
 * 行情分析页：ECharts 图表配置、双图联动、watch 触发重绘
 *
 * 所有响应式状态通过 Pinia Store (useMarketInsightStore) 访问
 * 依赖 useInsightComputed 提供的 computed
 */
import { nextTick, ref, watch, computed, onUnmounted, getCurrentInstance } from 'vue'
import { useChart } from '@/hooks'
import type { EChartsCoreOption } from '@/plugins/echarts'
import type {
  MarketInsightChartRow,
  MarketInsightForecastBreakdownRow as _MarketInsightForecastBreakdownRow,
  MarketInsightSeriesDecomposition as _MarketInsightSeriesDecomposition,
  MarketInsightSummary as _MarketInsightSummary
} from '@/api/market/market-insight'
import type { MarketInsightBackcastRow as _MarketInsightBackcastRow } from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { SERIES_LABELS, SERIES_COLORS, COUNTRY_KEYS } from './useInsightState'
import { useInsightFormatters } from './useInsightFormatters'
import type { useInsightComputed } from './useInsightComputed'

/** 传入 computed 模块的关键 computed 即可 */
interface InsightChartsExternals {
  dualChartMonths: ReturnType<typeof useInsightComputed>['dualChartMonths']
  topCountryShareSummary: ReturnType<typeof useInsightComputed>['topCountryShareSummary']
  selectedSeasonalKeys: ReturnType<typeof useInsightComputed>['selectedSeasonalKeys']
}

export function useInsightCharts(externals: InsightChartsExternals) {
  const store = useMarketInsightStore()
  const { dualChartMonths, topCountryShareSummary, selectedSeasonalKeys } = externals
  const { formatDecimal, formatMonthAxis, buildMonthRangeFromList, normalizeMonthText } =
    useInsightFormatters()

  // ── ECharts 通用类型 ─────────────────────────────────────────
  interface TooltipParam {
    axisValue?: string
    name?: string
    seriesName?: string
    seriesIndex?: number
    marker?: string
    value: number | null | undefined
  }

  interface SeriesItem {
    name: string
    type: string
    smooth?: boolean
    showSymbol?: boolean
    symbolSize?: number
    connectNulls?: boolean
    legendHoverLink?: boolean
    tooltip?: { show: boolean }
    lineStyle?: { width?: number; color?: string; type?: string; opacity?: number }
    itemStyle?: { color: string }
    emphasis?: { focus: string }
    areaStyle?: { color: string; opacity?: number }
    data: (number | null)[]
    stack?: string
    barWidth?: number | string
    barGap?: string
    xAxisIndex?: number
    yAxisIndex?: number
  }

  // ── useChart 实例 ─────────────────────────────────────────────
  const {
    chartRef: combinedChartRef,
    initChart: initCombinedChart,
    updateChart: updateCombinedChart,
    getChartInstance: getCombinedChartInstance,
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getTooltipStyle,
    getLegendStyle,
    getGridWithLegend
  } = useChart()

  const {
    chartRef: countryShareChartRef,
    initChart: initCountryShareChart,
    updateChart: updateCountryShareChart,
    getChartInstance: getCountryShareChartInstance
  } = useChart()

  const {
    chartRef: seasonalChartRef,
    initChart: initSeasonalChart,
    updateChart: updateSeasonalChart
  } = useChart()

  // ── 定时器清理（P1-10）────────────────────────────
  const structureTimerId = ref<number | null>(null)
  const seasonalTimerId = ref<number | null>(null)

  // ── 图表更新摘要（替代 deep:true 8 源监听）────────
  const chartUpdateDigest = computed(() => {
    // 仅依赖真正影响图表渲染的标量，浅监听即可触发
    const tl = store.forecastTimelineRows
    const ts = store.totalSeriesRows
    const cs = store.countryStructureRows
    const bc = store.backcastRows
    return [
      tl?.length ?? 0,
      ts?.length ?? 0,
      cs?.length ?? 0,
      bc?.length ?? 0,
      store.targetMonth,
      store.forecastHorizon,
      store.activeSection,
      store.chartShowForecastBand,
      store.chartShowCountryShare,
      // 修复：之前只追踪前 3 个月，新训练把新月份追加到数组末尾时 digest 不变，
      //      图表不重绘 → 用户看到旧的"2026-04 实际值"。
      // 现在同时追踪首尾各 3 个月 + 最后一条 month，确保 horizon 变化时强制刷新。
      JSON.stringify(tl?.slice(0, 3).map((r) => r?.month)),
      JSON.stringify(tl?.slice(-3).map((r) => r?.month)),
      JSON.stringify(ts?.slice(0, 3).map((r) => r?.month)),
      JSON.stringify(ts?.slice(-3).map((r) => r?.month)),
      JSON.stringify(cs?.slice(0, 3).map((r) => r?.month)),
      JSON.stringify(cs?.slice(-3).map((r) => r?.month))
    ].join('|')
  })

  // ── 双图联动 ──────────────────────────────────────
  const dualChartSyncLock = ref(false)

  const syncDualChartZoom = (source: 'top' | 'bottom') => {
    if (dualChartSyncLock.value) return
    const sourceChart =
      source === 'top' ? getCombinedChartInstance() : getCountryShareChartInstance()
    const targetChart =
      source === 'top' ? getCountryShareChartInstance() : getCombinedChartInstance()
    if (!sourceChart || !targetChart) return

    const sourceOption = sourceChart.getOption()
    const zoom = Array.isArray(sourceOption?.dataZoom) ? sourceOption.dataZoom[0] : null
    if (!zoom) return

    dualChartSyncLock.value = true
    try {
      targetChart.dispatchAction({
        type: 'dataZoom',
        start: typeof zoom.start === 'number' ? zoom.start : undefined,
        end: typeof zoom.end === 'number' ? zoom.end : undefined,
        startValue: zoom.startValue,
        endValue: zoom.endValue
      })
    } finally {
      window.setTimeout(() => {
        dualChartSyncLock.value = false
      }, 0)
    }
  }

  const bindDualChartSync = async () => {
    await nextTick()
    const topChart = getCombinedChartInstance()
    const bottomChart = getCountryShareChartInstance()
    if (!topChart || !bottomChart) return

    topChart.off('dataZoom')
    bottomChart.off('dataZoom')

    topChart.on('dataZoom', () => syncDualChartZoom('top'))
    bottomChart.on('dataZoom', () => syncDualChartZoom('bottom'))
  }

  // ── 数据辅助 ──────────────────────────────────────────────────
  const hasCountrySeriesData = (key: string) =>
    store.countryStructureRows.some((row) => row[key as keyof MarketInsightChartRow] !== undefined)

  /**
   * 计算"targetMonth + horizon"对应的 YYYY-MM（最远预测月份）。
   * 例：target=2026-05, horizon=3 → 2026-08（3 期预测：06/07/08）
   *     target=2026-12, horizon=3 → 2027-03
   *
   * 注意：horizon 表示预测"期数"（即 target 后 horizon 个月），所以
   * 最远月份 = target + horizon，不是 target + horizon - 1。
   */
  const computeMaxForecastMonth = (targetMonth: string, horizon: number): string => {
    if (!/^\d{4}-\d{2}$/.test(targetMonth)) return targetMonth
    const [yStr, mStr] = targetMonth.split('-')
    const year = parseInt(yStr, 10)
    const month = parseInt(mStr, 10) - 1 // 0-based
    // 修复：之前是 `+ (horizon - 1)`，off-by-one 错误。
    //      horizon=3 时实际是 3 期预测（target+1, +2, +3），
    //      应该是 `+ horizon`。
    const totalMonths = year * 12 + month + horizon
    const newYear = Math.floor(totalMonths / 12)
    const newMonth = (totalMonths % 12) + 1
    return `${newYear}-${String(newMonth).padStart(2, '0')}`
  }

  /**
   * 前端 historyWindow 过滤：确保图表显示的历史数据范围与设置一致。
   *
   * 后端虽已根据 history_window 截取数据，但缓存数据可能是旧窗口下训练的，
   * 前端二次过滤确保切换历史窗口后图表立即反映新范围，无需重新训练。
   *
   * 规则：
   *   - 有 actual 的行：仅保留最近 historyWindow 个月的
   *   - 只有 forecast 的行（预测/回测）：保留 month >= 截止月的（避免历史回测点被误删）
   */
  const filterByHistoryWindow = <
    T extends { month: string; actual?: number | null; forecast?: number | null }
  >(
    rows: T[],
    historyWindow: number
  ): T[] => {
    const normalizedRows = rows.map((row) => ({
      ...row,
      month: normalizeMonthText(row.month) || row.month
    }))
    const window = Math.max(1, historyWindow || 18)
    const actualMonths = normalizedRows
      .filter((r) => r.actual !== null && r.actual !== undefined)
      .map((r) => r.month)
      .sort()
    if (actualMonths.length <= window) return normalizedRows
    const cutoffMonth = actualMonths[actualMonths.length - window]
    return normalizedRows.filter((r) => {
      if (r.actual !== null && r.actual !== undefined) {
        return r.month >= cutoffMonth
      }
      // 纯预测行：保留截止月及之后的（避免把历史回测点也砍掉）
      return r.month >= cutoffMonth
    })
  }

  const buildSeriesTimeline = (seriesKey: string) => {
    const latestActualMonth =
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      ''
    const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string
    const isHistoryTarget = !!(
      latestActualMonth &&
      currentTargetMonth &&
      currentTargetMonth <= latestActualMonth
    )

    if (seriesKey === 'total_import') {
      const horizon = Math.max(1, store.forecastHorizon || 1)
      const rows = store.totalSeriesRows
        .map((row) => ({
          month: normalizeMonthText(row.month) || row.month,
          actual: row.actual ?? null,
          forecast: row.forecast ?? null
        }))
        .filter((row) => {
          // 修复：之前无条件丢掉 month > currentTargetMonth / latestActualMonth 的行，
          //      导致 horizon>1 时后端返回的 2026-06/07/08 三个未来预测点被砍掉，
          //      图表上只看到 1 期虚线预测。
          // 正确逻辑：
          //   - 有 actual 的行（真实历史）：仅保留 month <= latestActualMonth
          //   - 只有 forecast 的行（预测/回测）：保留 month <= currentTargetMonth + horizon
          // 修复 historyWindow：后端已经根据 historyWindow 截取了数据，这里不需要再根据 latestActualMonth 过滤历史数据，
          // 否则会导致 historyWindow 设置失效。
          if (row.actual !== null && row.actual !== undefined) {
            return true
          }
          if (row.forecast !== null && row.forecast !== undefined) {
            if (currentTargetMonth) {
              const horizonCap = computeMaxForecastMonth(currentTargetMonth, horizon)
              if (row.month > horizonCap) return false
            }
            return true
          }
          return false
        })

      store.forecastTimelineRows.forEach((row) => {
        const month = normalizeMonthText(row.month) || row.month
        if (row.country === 'total_import') {
          // 修复：不再因 month > currentTargetMonth 直接 return；
          //      未来的 forecast 行需要被合并进 rows，否则 horizon>1 看不到对应虚线点。
          if (currentTargetMonth) {
            const horizonCap = computeMaxForecastMonth(currentTargetMonth, horizon)
            if (month > horizonCap) return
          }
          const existing = rows.find((r) => r.month === month)
          if (existing) {
            existing.forecast = row.forecast_value ?? null
          } else if (row.forecast_value !== null) {
            rows.push({ month, actual: null, forecast: row.forecast_value })
          }
        }
      })

      if (isHistoryTarget && currentTargetMonth) {
        const backcastHit = store.backcastRows.find((r) => r.target_month === currentTargetMonth)
        if (backcastHit?.forecast_value != null) {
          const existing = rows.find((r) => r.month === currentTargetMonth)
          if (existing) {
            existing.forecast = backcastHit.forecast_value
          } else {
            rows.push({
              month: currentTargetMonth,
              actual: null,
              forecast: backcastHit.forecast_value
            })
            rows.sort((a, b) => a.month.localeCompare(b.month))
          }
        }
      }
      // ── 前端 historyWindow 过滤：切换历史窗口后无需重新训练即可立即看到效果 ──
      // 后端虽已根据 history_window 截取数据，但缓存数据可能是旧窗口下训练的，
      // 前端二次过滤确保图表始终与当前 historyWindow 设置一致。
      return filterByHistoryWindow(rows, store.historyWindow || 18)
    }

    const historyMap = new Map<string, number | null>()
    store.countryStructureRows.forEach((row) => {
      // 修复 historyWindow：后端已经根据 historyWindow 截取了数据，这里不需要再根据 latestActualMonth 过滤历史数据
      const value = row[seriesKey as keyof MarketInsightChartRow]
      const month = normalizeMonthText(row.month) || row.month
      if (typeof value === 'number' || value === null) {
        historyMap.set(month, value as number | null)
      }
    })

    const forecastMap = new Map<string, number | null>()
    const countryHorizonCap = computeMaxForecastMonth(
      currentTargetMonth,
      Math.max(1, store.forecastHorizon || 1)
    )
    store.forecastTimelineRows.forEach((row) => {
      const month = normalizeMonthText(row.month) || row.month
      if (row.country === seriesKey) {
        // 修复：不再以 currentTargetMonth 为硬上限，否则 horizon>1 时后续月份的虚线点全被吞。
        if (currentTargetMonth && month > countryHorizonCap) return
        forecastMap.set(month, row.forecast_value ?? null)
      }
    })

    const months = buildMonthRangeFromList(
      Array.from(new Set([...historyMap.keys(), ...forecastMap.keys()]))
    )
    const allRows = months.map((month) => ({
      month,
      actual: historyMap.has(month) ? (historyMap.get(month) ?? null) : null,
      forecast: forecastMap.has(month) ? (forecastMap.get(month) ?? null) : null
    }))
    return filterByHistoryWindow(allRows, store.historyWindow || 18)
  }

  /**
   * 为单个 series 生成 ECharts line series：
   *   实际值（实线） + 拟合值（实线，不同颜色） + 预测值（虚线）
   *   参考 CPI 图表样式，实现三线分离与桥接
   */
  const buildLineTriplet = (
    seriesKey: string,
    months: string[],
    timeline: { month: string; actual: number | null; forecast: number | null }[],
    opts: { lineWidth?: number; showArea?: boolean } = {}
  ) => {
    const color = SERIES_COLORS[seriesKey] || '#999'
    const label = SERIES_LABELS[seriesKey] || seriesKey
    const { lineWidth = 2.5, showArea = false } = opts

    // 拟合线颜色：如果是总计线，使用绿色（类似 CPI 拟合值），否则使用原色降低透明度
    const fittedColor =
      seriesKey === 'total_import' ? '#52c41a' : `color-mix(in srgb, ${color} 60%, transparent)`

    const pointMap = new Map(timeline.map((p) => [p.month, p]))

    // 1. 找到预测起始点（第一个 actual 为 null 且 forecast 不为 null 的点）
    let forecastStartIdx = -1
    for (let i = 0; i < months.length; i++) {
      const p = pointMap.get(months[i])
      if (
        p &&
        (p.actual === null || p.actual === undefined) &&
        p.forecast !== null &&
        p.forecast !== undefined
      ) {
        forecastStartIdx = i
        break
      }
    }

    // 桥接点：预测起始点的前一个点
    const bridgeIdx = forecastStartIdx > 0 ? forecastStartIdx - 1 : -1

    // 2. 拆分数据
    // 实际值：历史期（含桥接点）显示
    const actualData = months.map((m, i) => {
      const p = pointMap.get(m)
      if (!p || p.actual === null || p.actual === undefined) return null
      return bridgeIdx < 0 ? p.actual : i <= bridgeIdx ? p.actual : null
    })

    // 拟合值：历史期（含桥接点）显示
    const fittedData = months.map((m, i) => {
      const p = pointMap.get(m)
      if (!p || p.forecast === null || p.forecast === undefined) return null
      // 仅在历史区间（含桥接点）显示拟合值
      return bridgeIdx < 0 ? p.forecast : i <= bridgeIdx ? p.forecast : null
    })

    // 预测值：预测期（含桥接点）显示
    const forecastData = months.map((m, i) => {
      const p = pointMap.get(m)
      if (!p || p.forecast === null || p.forecast === undefined) return null
      // 仅在预测区间（含桥接点）显示预测值
      return bridgeIdx < 0 ? null : i >= bridgeIdx ? p.forecast : null
    })

    // 3. 强制桥接点对齐：为了消除视觉断层，将桥接点的拟合值和预测值都强制对齐到实际值
    if (bridgeIdx >= 0) {
      const bridgePoint = pointMap.get(months[bridgeIdx])
      if (bridgePoint && bridgePoint.actual !== null && bridgePoint.actual !== undefined) {
        fittedData[bridgeIdx] = bridgePoint.actual
        forecastData[bridgeIdx] = bridgePoint.actual
      }
    }

    // 4. 构建 Series
    const actualSeries: SeriesItem = {
      name: label,
      type: 'line',
      smooth: true,
      showSymbol: false,
      connectNulls: false,
      lineStyle: { width: lineWidth, color },
      itemStyle: { color },
      emphasis: { focus: 'series' },
      data: actualData,
      ...(showArea ? { areaStyle: { color: `color-mix(in srgb, ${color} 12%, transparent)` } } : {})
    }

    const fittedLabel = `${label}（拟合）`
    const fittedSeries: SeriesItem = {
      name: fittedLabel,
      type: 'line',
      smooth: true,
      showSymbol: false,
      connectNulls: true,
      lineStyle: { width: lineWidth, color: fittedColor },
      itemStyle: { color: fittedColor },
      emphasis: { focus: 'series' },
      data: fittedData
    }

    const forecastLabel = `${label}（预测）`
    const forecastSeries: SeriesItem = {
      name: forecastLabel,
      type: 'line',
      smooth: true,
      showSymbol: true,
      symbolSize: 5,
      connectNulls: true,
      legendHoverLink: false,
      tooltip: { show: true },
      lineStyle: { width: lineWidth, color, type: 'dashed' },
      itemStyle: { color },
      emphasis: { focus: 'series' },
      data: forecastData
    }

    return [actualSeries, fittedSeries, forecastSeries]
  }

  // ── 三大图表配置函数 ─────────────────────────────────────────

  const buildCombinedChartOption = (): EChartsCoreOption => {
    const allMonths = dualChartMonths.value
    const latestActualMonth =
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      ''
    const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string

    const totalTimeline = buildSeriesTimeline('total_import')
    // ── 关键修复：months 必须与 buildSeriesTimeline 的 filterByHistoryWindow 结果对齐 ──
    // 之前 months 取 dualChartMonths（全量月份），但 timeline 已被 filterByHistoryWindow 截断，
    // 导致 x 轴显示全量月份但数据为 null，dataZoom startValue/endValue 索引也基于全量计算，
    // historyWindow 设置形同虚设。
    const timelineMonthSet = new Set(totalTimeline.map((p) => p.month))
    const months = allMonths.filter((m) => timelineMonthSet.has(m))
    const visibleCountryKeys = COUNTRY_KEYS.filter((key) => hasCountrySeriesData(key))

    const totalTriplet = buildLineTriplet('total_import', months, totalTimeline, {
      lineWidth: 3.5,
      showArea: true
    })

    const forecastData0 = totalTriplet[2]?.data as (number | null)[] | undefined
    const firstForecastMonth =
      forecastData0 && Array.isArray(forecastData0)
        ? (months.find((m, i) => forecastData0[i] !== null) ?? null)
        : null
    const _forecastStartIndex = firstForecastMonth ? months.indexOf(firstForecastMonth) : -1

    const showDataZoom = months.length > 12
    const latestActualIndex =
      latestActualMonth && months.includes(latestActualMonth)
        ? months.indexOf(latestActualMonth)
        : 0
    // 根据用户设置的 historyWindow 调整初始数据窗口，固定显示最近 N 个月（N = historyWindow + 预测期）
    const historyWindow = Math.max(3, store.historyWindow || 18)
    const forecastHorizon = Math.max(1, store.forecastHorizon || 1)
    const totalWindow = historyWindow + forecastHorizon
    const forecastWindowStart = showDataZoom
      ? Math.max(latestActualIndex - (totalWindow - 1), 0)
      : 0
    const targetMonthIndex =
      currentTargetMonth && months.includes(currentTargetMonth)
        ? months.indexOf(currentTargetMonth)
        : months.length - 1
    // 修复：之前 dataZoom 的 endValue = targetMonthIndex（目标月份），
    //      当 months > 12 时 ECharts 默认就把可视范围钉死在 target 月份，
    //      → target+1 / target+horizon 这些未来预测点全在 dataZoom 窗口外，用户只看到 2026-05。
    //      现在把 endValue 改为"最远预测月"（target + horizon）的索引，
    //      用户改 horizon 之后，窗口自动扩到对应远端。
    const forecastEndMonth = computeMaxForecastMonth(
      currentTargetMonth,
      Math.max(1, store.forecastHorizon || 1)
    )
    const forecastEndIndex = months.includes(forecastEndMonth)
      ? months.indexOf(forecastEndMonth)
      : months.length - 1
    const zoomEndValue = Math.max(targetMonthIndex, forecastEndIndex)

    const countryTriplets = visibleCountryKeys.flatMap((key) => {
      const timeline = buildSeriesTimeline(key)
      // 确保国别线的 timeline 也被 filterByHistoryWindow 截断，并与 x 轴 months 对齐
      const timelineMonthSet = new Set(timeline.map((p) => p.month))
      const alignedMonths = months.filter((m) => timelineMonthSet.has(m))
      return buildLineTriplet(key, alignedMonths, timeline, { lineWidth: 2 })
    })

    const legendSelected: Record<string, boolean> = {
      [SERIES_LABELS.total_import]: true,
      [`${SERIES_LABELS.total_import}（拟合）`]: store.chartShowFittedLines,
      [`${SERIES_LABELS.total_import}（预测）`]: true
    }
    visibleCountryKeys.forEach((key) => {
      legendSelected[SERIES_LABELS[key]] = false
      legendSelected[`${SERIES_LABELS[key]}（拟合）`] = false
      legendSelected[`${SERIES_LABELS[key]}（预测）`] = false
    })

    const tooltipFormatter = (params: TooltipParam[]) => {
      if (!Array.isArray(params) || params.length === 0) return ''
      const label = params[0].axisValue || params[0].name || ''
      const isForecasting =
        firstForecastMonth && String(label) >= formatMonthAxis(firstForecastMonth)
      const lines: string[] = []
      const seen = new Set<string>()
      params.forEach((item: TooltipParam) => {
        if (!item.seriesName) return
        if (item.value === null || item.value === undefined) return
        const key = item.seriesName
        if (seen.has(key)) return
        seen.add(key)
        lines.push(`${item.marker}${item.seriesName}: ${formatDecimal(item.value)} 吨`)
      })
      return [`${label}`, `阶段：${isForecasting ? '预测区' : '历史区'}`, ...lines].join('<br/>')
    }

    // ── P1-10: 组件卸载时清理 timers ───────────────────────
    // 用 getCurrentInstance() 前置检查替代 try/catch：Vue 的 warn$1 不抛异常，try/catch 无效
    if (getCurrentInstance()) {
      onUnmounted(() => {
        if (structureTimerId.value !== null) {
          clearTimeout(structureTimerId.value)
          structureTimerId.value = null
        }
        if (seasonalTimerId.value !== null) {
          clearTimeout(seasonalTimerId.value)
          seasonalTimerId.value = null
        }
      })
    }

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'line' },
        formatter: tooltipFormatter
      },
      legend: {
        ...getLegendStyle('top', { top: 2 }),
        data: [
          SERIES_LABELS.total_import,
          `${SERIES_LABELS.total_import}（拟合）`,
          `${SERIES_LABELS.total_import}（预测）`,
          ...visibleCountryKeys.flatMap((k) => [
            SERIES_LABELS[k],
            `${SERIES_LABELS[k]}（拟合）`,
            `${SERIES_LABELS[k]}（预测）`
          ])
        ],
        selected: legendSelected
      },
      grid: getGridWithLegend(true, 'top', { left: 16, right: 24, bottom: showDataZoom ? 84 : 18 }),
      dataZoom: showDataZoom
        ? [
            {
              type: 'inside',
              xAxisIndex: 0,
              filterMode: 'none',
              startValue: forecastWindowStart,
              endValue: zoomEndValue,
              zoomLock: false,
              moveOnMouseMove: true
            },
            {
              type: 'slider',
              xAxisIndex: 0,
              height: 24,
              bottom: 18,
              filterMode: 'none',
              startValue: forecastWindowStart,
              endValue: zoomEndValue,
              brushSelect: false
            }
          ]
        : [],
      xAxis: {
        type: 'category',
        data: months.map((month) => formatMonthAxis(month)),
        // 修复：之前强制 { max: months.indexOf(currentTargetMonth) }，
        //      当 horizon>1 时，target 之后 1..horizon 个月被 X 轴 max 切掉，
        //      → 用户只看到 2026-05。
        //      现在改用"最远预测月"作为 xAxis.max：
        //        - horizon=1：max = target（保持原有"只看到目标月"体验）
        //        - horizon>1：max = target+horizon，2026-06/07/08 全部能展示
        //        - 跨年场景（target=2026-12, horizon=3 → 2027-03）也安全
        ...(() => {
          if (!currentTargetMonth || !months.includes(currentTargetMonth)) return {}
          const horizonCap = computeMaxForecastMonth(
            currentTargetMonth,
            Math.max(1, store.forecastHorizon || 1)
          )
          const maxIdx = months.includes(horizonCap)
            ? months.indexOf(horizonCap)
            : months.length - 1
          return { max: maxIdx }
        })(),
        axisLine: getAxisLineStyle(),
        axisLabel: getAxisLabelStyle(),
        axisTick: getAxisTickStyle(),
        axisPointer: { show: true, label: { show: true } }
      },
      yAxis: {
        type: 'value',
        axisLine: getAxisLineStyle(false),
        axisLabel: {
          ...getAxisLabelStyle(),
          formatter: (value: number) => `${Math.round(value).toLocaleString('zh-CN')}`
        },
        splitLine: getSplitLineStyle()
      },
      series: [
        ...totalTriplet,
        ...countryTriplets,
        ...(latestActualMonth
          ? [
              {
                name: '__forecast_divider__',
                type: 'line' as const,
                data: [],
                silent: true,
                legendHoverLink: false,
                tooltip: { show: false },
                markLine: {
                  silent: true,
                  symbol: 'none',
                  label: {
                    show: true,
                    formatter: '分界线',
                    color: '#ffffff',
                    backgroundColor: 'rgba(64, 158, 255, 0.85)',
                    borderColor: 'rgba(64, 158, 255, 1)',
                    borderWidth: 1,
                    padding: [4, 10],
                    borderRadius: 4,
                    fontWeight: 600
                  },
                  lineStyle: {
                    type: 'dashed' as const,
                    color: 'var(--el-color-primary)',
                    width: 2,
                    opacity: 0.9
                  },
                  data: [{ xAxis: formatMonthAxis(latestActualMonth) }]
                }
              }
            ]
          : [])
      ]
    }
  }

  const buildCountryShareChartOption = (): EChartsCoreOption => {
    const allMonths = dualChartMonths.value
    const latestActualMonth =
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      ''
    const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string
    const visibleCountryKeys = COUNTRY_KEYS.filter((key) => hasCountrySeriesData(key))
    const totalTimeline = buildSeriesTimeline('total_import')
    // ── 与进口量走势图一致：months 必须与 filterByHistoryWindow 结果对齐 ──
    const timelineMonthSet = new Set(totalTimeline.map((p) => p.month))
    const months = allMonths.filter((m) => timelineMonthSet.has(m))
    const totalPointMap = new Map(totalTimeline.map((point) => [point.month, point]))
    const historyCountryMap = new Map<string, Record<string, number | null>>()
    store.countryStructureRows.forEach((row) => {
      const month = normalizeMonthText(row.month) || row.month
      const normalizedRow = Object.fromEntries(
        Object.entries(row as Record<string, unknown>).map(([key, value]) => [
          key,
          typeof value === 'number' || value === null ? (value as number | null) : null
        ])
      ) as Record<string, number | null>
      historyCountryMap.set(month, normalizedRow)
    })
    const forecastCountryMap = new Map<string, Record<string, number | null>>()
    store.forecastTimelineRows.forEach((row) => {
      const month = normalizeMonthText(row.month) || row.month
      if (!COUNTRY_KEYS.includes(row.country)) return
      const existing = forecastCountryMap.get(month) || {}
      existing[row.country] = row.forecast_value ?? null
      forecastCountryMap.set(month, existing)
    })

    const series = visibleCountryKeys.map((seriesKey) => {
      return {
        name: SERIES_LABELS[seriesKey],
        type: 'bar' as const,
        stack: 'country-share',
        barMaxWidth: 20,
        itemStyle: { color: SERIES_COLORS[seriesKey], opacity: 0.92 },
        emphasis: { focus: 'series' as const },
        data: months.map((month) => {
          const totalPoint = totalPointMap.get(month)
          const isForecastMonth = totalPoint?.actual == null && totalPoint?.forecast != null
          const rawValue = isForecastMonth
            ? (forecastCountryMap.get(month)?.[seriesKey] ?? null)
            : (historyCountryMap.get(month)?.[seriesKey] ?? null)
          const totalValue = isForecastMonth
            ? (totalPoint?.forecast ?? null)
            : (totalPoint?.actual ?? null)
          if (
            rawValue === null ||
            rawValue === undefined ||
            totalValue === null ||
            totalValue === undefined ||
            !totalValue
          )
            return null
          return (rawValue / totalValue) * 100
        })
      }
    })
    const topThreeCountryKeys = topCountryShareSummary.value
      .slice(0, 3)
      .map((item) => Object.keys(SERIES_LABELS).find((key) => SERIES_LABELS[key] === item.label))
    const legendSelected = visibleCountryKeys.reduce<Record<string, boolean>>((acc, key) => {
      acc[SERIES_LABELS[key]] = store.chartShowCountryShare || topThreeCountryKeys.includes(key)
      return acc
    }, {})
    const showDataZoom = months.length > 12
    // 根据用户设置的 historyWindow 调整初始数据窗口，与进口量走势图一致
    const historyWindow = Math.max(3, store.historyWindow || 18)
    const forecastHorizon = Math.max(1, store.forecastHorizon || 1)
    const totalWindow = historyWindow + forecastHorizon
    const forecastWindowStart = showDataZoom ? Math.max(months.length - totalWindow, 0) : 0

    return {
      tooltip: {
        ...getTooltipStyle('axis'),
        axisPointer: {
          type: 'shadow',
          label: {
            backgroundColor: 'var(--el-fill-color)',
            color: 'var(--el-text-color-primary)',
            borderColor: 'var(--el-border-color)',
            borderWidth: 1,
            padding: [4, 8]
          }
        },
        formatter: (params: TooltipParam[]) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const label = params[0].axisValue || params[0].name || ''
          const stage =
            latestActualMonth && String(label) > formatMonthAxis(latestActualMonth)
              ? '预测区'
              : '历史区'
          const lines = params
            .filter((item: TooltipParam) => item.value !== null && item.value !== undefined)
            .sort((a: TooltipParam, b: TooltipParam) => Number(b.value) - Number(a.value))
            .map(
              (item: TooltipParam) =>
                `${item.marker}${item.seriesName}: ${formatDecimal(item.value)} %`
            )
          return [label, `阶段：${stage}`, ...lines].join('<br/>')
        }
      },
      axisPointer: {
        link: [{ xAxisIndex: 'all' }],
        label: { backgroundColor: 'var(--insight-surface-strong)' }
      },
      legend: {
        ...getLegendStyle('top', { top: 2 }),
        selected: legendSelected
      },
      grid: getGridWithLegend(true, 'top', { left: 12, right: 24, bottom: showDataZoom ? 84 : 18 }),
      dataZoom: showDataZoom
        ? [
            {
              type: 'inside',
              xAxisIndex: 0,
              filterMode: 'none',
              startValue: forecastWindowStart,
              endValue: months.length - 1,
              moveOnMouseMove: true
            },
            {
              type: 'slider',
              xAxisIndex: 0,
              height: 24,
              bottom: 18,
              filterMode: 'none',
              startValue: forecastWindowStart,
              endValue: months.length - 1,
              brushSelect: false
            }
          ]
        : [],
      xAxis: {
        type: 'category',
        data: months.map((month) => formatMonthAxis(month)),
        // 修复：与顶部图保持一致，xAxis.max 改为"最远预测月"而非目标月。
        //      否则 horizon>1 时 2026-06/07/08 也会被砍掉。
        ...(() => {
          if (!currentTargetMonth || !months.includes(currentTargetMonth)) return {}
          const horizonCap = computeMaxForecastMonth(
            currentTargetMonth,
            Math.max(1, store.forecastHorizon || 1)
          )
          const maxIdx = months.includes(horizonCap)
            ? months.indexOf(horizonCap)
            : months.length - 1
          return { max: maxIdx }
        })(),
        axisLine: getAxisLineStyle(),
        axisLabel: getAxisLabelStyle(),
        axisTick: getAxisTickStyle(),
        axisPointer: { show: true, label: { show: true } }
      },
      yAxis: {
        type: 'value',
        max: 100,
        axisLine: getAxisLineStyle(false),
        axisLabel: {
          ...getAxisLabelStyle(),
          formatter: (value: number) => `${Math.round(value)}%`
        },
        splitLine: getSplitLineStyle()
      },
      series,
      markLine:
        latestActualMonth && currentTargetMonth
          ? {
              silent: true,
              symbol: 'none',
              label: {
                show: true,
                formatter: '分界线',
                color: '#ffffff',
                backgroundColor: 'rgba(64, 158, 255, 0.85)',
                borderColor: 'rgba(64, 158, 255, 1)',
                borderWidth: 1,
                padding: [4, 10],
                borderRadius: 4,
                fontWeight: 600
              },
              lineStyle: {
                type: 'dashed' as const,
                color: 'var(--el-color-primary)',
                width: 2,
                opacity: 0.9
              },
              data: [{ xAxis: formatMonthAxis(latestActualMonth) }]
            }
          : undefined
    }
  }

  const buildSeasonalChartOption = (): EChartsCoreOption => {
    const decompMap = store.seasonalDecompositionMap
    const activeKeys = selectedSeasonalKeys.value

    const parseMonthValue = (value?: string | number | null) => {
      if (value === undefined || value === null) return null
      const text = String(value)
      const match = text.match(/(\d{4})-(\d{2})/)
      if (!match) return null
      return { year: Number(match[1]), month: Number(match[2]) }
    }

    const monthToText = (year: number, month: number) => `${year}-${String(month).padStart(2, '0')}`

    const allMonthValues = activeKeys
      .flatMap((key) => {
        const d: _MarketInsightSeriesDecomposition = decompMap[key]!
        return [
          ...d.trend.map((p) => p.date),
          ...d.seasonal.map((p) => p.date),
          ...d.residual.map((p) => p.date)
        ]
      })
      .map((v) => parseMonthValue(v))
      .filter((v): v is { year: number; month: number } => v !== null)

    if (allMonthValues.length === 0) {
      return {
        tooltip: getTooltipStyle('axis'),
        legend: { show: false },
        xAxis: [],
        yAxis: [],
        series: []
      }
    }

    const firstMonth = allMonthValues[0]
    const lastMonth = allMonthValues[allMonthValues.length - 1]
    const visibleDates: string[] = []
    let cursorYear = firstMonth.year
    let cursorMonth = firstMonth.month
    while (
      cursorYear < lastMonth.year ||
      (cursorYear === lastMonth.year && cursorMonth <= lastMonth.month)
    ) {
      visibleDates.push(monthToText(cursorYear, cursorMonth))
      cursorMonth += 1
      if (cursorMonth > 12) {
        cursorMonth = 1
        cursorYear += 1
      }
    }

    const showDataZoom = visibleDates.length > 12
    const PART_NAMES = ['趋势', '季节', '残差'] as const
    const series: SeriesItem[] = []
    const legendData: string[] = []

    activeKeys.forEach((countryKey) => {
      const decomp: _MarketInsightSeriesDecomposition = decompMap[countryKey]!
      const color = SERIES_COLORS[countryKey] || '#999'
      const label = SERIES_LABELS[countryKey] || decomp.source_label || countryKey

      // 一个系列名对应 3 条线，legend 只显示一条
      legendData.push(label)
      ;(
        [
          { points: decomp.trend, smooth: true, lineWidth: 2, areaAlpha: 0.15, axisIndex: 0 },
          { points: decomp.seasonal, smooth: true, lineWidth: 2, areaAlpha: 0.15, axisIndex: 1 },
          { points: decomp.residual, smooth: false, lineWidth: 1.5, areaAlpha: 0.1, axisIndex: 2 }
        ] as const
      ).forEach(({ points, smooth, lineWidth, areaAlpha, axisIndex }) => {
        const pointMap = new Map(points.map((p) => [p.date.slice(0, 7), p.value ?? null]))
        series.push({
          name: label,
          type: 'line' as const,
          xAxisIndex: axisIndex,
          yAxisIndex: axisIndex,
          smooth,
          showSymbol: false,
          connectNulls: false,
          lineStyle: { width: lineWidth, color, opacity: axisIndex === 2 ? 0.8 : 1 },
          areaStyle: areaAlpha ? { color, opacity: areaAlpha } : undefined,
          data: visibleDates.map((date) => pointMap.get(date) ?? null)
        })
      })
    })

    return {
      tooltip: {
        ...getTooltipStyle('axis'),
        trigger: 'axis' as const,
        formatter: (params: TooltipParam[] | TooltipParam) => {
          const arr = Array.isArray(params) ? params : [params]
          if (arr.length === 0) return ''
          const label = arr[0].axisValue || arr[0].name || ''
          const lines = arr
            .filter((p: TooltipParam) => p.value !== null && p.value !== undefined)
            .map(
              (p: TooltipParam) =>
                `${p.seriesName}${p.seriesIndex !== undefined ? `（${PART_NAMES[p.seriesIndex % 3]}）` : ''}: ${formatDecimal(p.value)}`
            )
          return lines.length ? `${label}<br/>${lines.join('<br/>')}` : label
        }
      },
      legend: {
        data: legendData,
        top: 2,
        height: 40,
        type: 'scroll',
        textStyle: { fontSize: 11, color: 'var(--insight-text-secondary)' },
        pageTextStyle: { color: 'var(--insight-text-secondary)' },
        icon: 'roundRect',
        itemWidth: 14,
        itemHeight: 8,
        selected: Object.fromEntries(legendData.map((k) => [k, true]))
      },
      grid: [
        { left: 80, right: 20, top: '11%', height: '20%' },
        { left: 80, right: 20, top: '37%', height: '20%' },
        { left: 80, right: 20, top: '63%', height: '20%' }
      ],
      dataZoom: showDataZoom
        ? [
            {
              type: 'inside' as const,
              xAxisIndex: [0, 1, 2],
              filterMode: 'none' as const
            },
            {
              type: 'slider' as const,
              xAxisIndex: [0, 1, 2],
              height: 24,
              bottom: 18,
              filterMode: 'none' as const
            }
          ]
        : [],
      title: [
        {
          text: '趋势项',
          left: 10,
          top: 14,
          textStyle: { fontSize: 12, fontWeight: 700, color: 'var(--insight-text-main)' }
        },
        {
          text: '季节项',
          left: 10,
          top: '29%',
          textStyle: { fontSize: 12, fontWeight: 700, color: 'var(--insight-text-main)' }
        },
        {
          text: '残差项',
          left: 10,
          top: '55%',
          textStyle: { fontSize: 12, fontWeight: 700, color: 'var(--insight-text-main)' }
        }
      ],
      xAxis: [0, 1, 2].map((gridIndex) => ({
        type: 'category' as const,
        gridIndex,
        data: visibleDates,
        axisLine: getAxisLineStyle(),
        axisLabel: getAxisLabelStyle(),
        axisTick: getAxisTickStyle()
      })),
      yAxis: [0, 1, 2].map((gridIndex) => ({
        type: 'value' as const,
        gridIndex,
        axisLine: getAxisLineStyle(false),
        axisLabel: {
          ...getAxisLabelStyle(),
          showMinLabel: false,
          showMaxLabel: true,
          formatter: (value: number) => Math.round(value).toLocaleString('zh-CN')
        },
        splitLine: getSplitLineStyle()
      })),
      series
    }
  }

  // ── refreshCharts ──────────────────────────────────────────────
  const refreshCharts = async () => {
    await nextTick()
    initCombinedChart(buildCombinedChartOption(), dualChartMonths.value.length === 0)
    initCountryShareChart(
      buildCountryShareChartOption(),
      COUNTRY_KEYS.every((key) => !hasCountrySeriesData(key))
    )
    await bindDualChartSync()
    const hasAnyDecomposition = Object.values(store.seasonalDecompositionMap).some(
      (d) => d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
    )
    initSeasonalChart(buildSeasonalChartOption(), !hasAnyDecomposition)
  }

  // ── watch（P1-10 优化：computed digest 替代 deep:true）──────────────────────

  watch(
    chartUpdateDigest,

    async () => {
      await nextTick()

      if (store.activeSection !== 'overview') return

      updateCombinedChart(buildCombinedChartOption())

      updateCountryShareChart(buildCountryShareChartOption())

      await bindDualChartSync()
    },

    { immediate: false }
  )

  watch(
    () => store.activeSection,
    async (section) => {
      if (section === 'overview') {
        await nextTick()
        initCombinedChart(buildCombinedChartOption(), dualChartMonths.value.length === 0)
        initCountryShareChart(
          buildCountryShareChartOption(),
          COUNTRY_KEYS.every((key) => !hasCountrySeriesData(key))
        )
        updateCombinedChart(buildCombinedChartOption())
        updateCountryShareChart(buildCountryShareChartOption())
        await bindDualChartSync()
      }
      if (section === 'structure') {
        // 双重 nextTick + setTimeout 确保 v-if 切换后 DOM 完成布局
        await nextTick()
        await nextTick()
        // P1-10: 清理上一轮 timer + 缓存新 timerId
        if (structureTimerId.value !== null) clearTimeout(structureTimerId.value)
        structureTimerId.value = window.setTimeout(() => {
          structureTimerId.value = null
          const hasAny = Object.values(store.seasonalDecompositionMap).some(
            (d) => d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
          )
          initSeasonalChart(buildSeasonalChartOption(), !hasAny)
          updateSeasonalChart(buildSeasonalChartOption())
        }, 80)
      }
    },
    { flush: 'post' }
  )

  watch(
    [
      () => store.selectedSeasonalSeries,
      () => store.seasonalDecompositionMap,
      () => store.availableColumns,
      () => store.activeSection
    ],
    async () => {
      if (store.activeSection !== 'structure') return
      await nextTick()
      await nextTick()
      // P1-10: 清理上一轮 timer + 缓存新 timerId
      if (seasonalTimerId.value !== null) clearTimeout(seasonalTimerId.value)
      seasonalTimerId.value = window.setTimeout(() => {
        seasonalTimerId.value = null
        // 每次都尝试 init，内部会判断是否需要真正初始化
        const hasAny = Object.values(store.seasonalDecompositionMap).some(
          (d: Record<string, unknown>) =>
            d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
        )
        initSeasonalChart(buildSeasonalChartOption(), !hasAny)
        updateSeasonalChart(buildSeasonalChartOption())
      }, 60)
    },
    { immediate: false }
  )

  // ── 专门等 DOM 就绪后再初始化季节分解图 ────────────────────
  // 解决：InsightStructureTab.vue 的 onMounted 可能在 watcher 之后才执行，
  // 导致 seasonalChartRef.value 还是 null，initSeasonalChart 直接 return
  watch(
    () => seasonalChartRef.value,
    (el, _prevEl) => {
      if (!el) return
      const hasAny = Object.values(store.seasonalDecompositionMap).some(
        (d: Record<string, unknown>) =>
          d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
      )
      initSeasonalChart(buildSeasonalChartOption(), !hasAny)
    },
    { immediate: true }
  )

  return {
    // chart refs（template 绑 ref）
    combinedChartRef,
    countryShareChartRef,
    seasonalChartRef,
    // 供 index.vue onActivated 调用
    updateCombinedChart,
    updateSeasonalChart,
    buildCombinedChartOption,
    buildSeasonalChartOption,
    // 供 useInsightActions 调用
    refreshCharts
  }
}
