/**
 * useCountryLineChart.ts
 * 多国进口量走势图 composable
 *
 * 核心逻辑：
 * - 重用 chartUtils 的 buildSeriesTimeline / buildLineTriplet 构建 10 条系列
 * - 总计线 3.5px 青色粗线 + 9 国 2px 彩色线
 * - 预测区标记竖线 + Bootstrap 置信区间带（如有）
 *
 * 接入点：Phase 3 → InsightOverviewTab.vue 替换旧 combined chart
 */
import { nextTick, watch, onUnmounted, type Ref } from 'vue'
import type { EChartsCoreOption } from '@/plugins/echarts'
import { useChart } from '@/hooks'
import { SERIES_LABELS, COUNTRY_KEYS, type TooltipParam } from './chartUtils'
import {
  buildSeriesTimeline,
  buildLineTriplet,
  buildReconciliationLines,
  computeMaxForecastMonth,
  hasCountrySeriesData
} from './chartUtils'

export interface CountryLineChartFormatters {
  formatDecimal: (v: number) => string
  formatMonthAxis: (m: string) => string
  normalizeMonthText: (m: string) => string
  buildMonthRangeFromList: (months: string[]) => string[]
}

export function useCountryLineChart(
  store: any,
  formatters: CountryLineChartFormatters,
  monthsRef: Ref<string[]>
) {
  const { formatDecimal, formatMonthAxis, normalizeMonthText, buildMonthRangeFromList } = formatters

  const {
    chartRef,
    initChart,
    updateChart,
    destroyChart,
    getChartInstance,
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getLegendStyle,
    getGridWithLegend
  } = useChart()

  // ── 构建图表配置 ──────────────────────────────────────────────
  function buildOption(): EChartsCoreOption {
    const allMonths = monthsRef.value
    const latestActualMonth =
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      ''
    const currentTargetMonth = (store.targetMonth || store.summary?.target_month || '') as string
    const historyWindow = Math.max(3, store.historyWindow || 18)
    const forecastHorizon = Math.max(1, store.forecastHorizon || 1)

    // ── 总计系列 ────────────────────────────────────────────────
    const totalTimeline = buildSeriesTimeline(
      'total_import',
      store,
      {
        normalizeMonthText,
        buildMonthRangeFromList
      },
      { historyWindowOverride: 999 }
    )
    const timelineMonthSet = new Set(totalTimeline.map((p) => p.month))
    const months = allMonths.filter((m) => timelineMonthSet.has(m))

    const totalTriplet = buildLineTriplet('total_import', months, totalTimeline, {
      lineWidth: 3.5,
      showArea: true
    })

    const forecastData0 = totalTriplet[2]?.data as (number | null)[] | undefined
    const firstForecastMonth =
      forecastData0 && Array.isArray(forecastData0)
        ? (months.find((_, i) => forecastData0[i] !== null) ?? null)
        : null

    // ── 分国系列 ────────────────────────────────────────────────
    const visibleCountryKeys = COUNTRY_KEYS.filter((key) => hasCountrySeriesData(store, key))

    const countryTriplets = visibleCountryKeys.flatMap((key) => {
      const timeline = buildSeriesTimeline(
        key,
        store,
        {
          normalizeMonthText,
          buildMonthRangeFromList
        },
        { historyWindowOverride: 999 }
      )
      const timelineSet = new Set(timeline.map((p) => p.month))
      const alignedMonths = months.filter((m) => timelineSet.has(m))
      return buildLineTriplet(key, alignedMonths, timeline, { lineWidth: 2 })
    })

    // ── DataZoom ────────────────────────────────────────────────
    const showDataZoom = months.length > 12
    const forecastEndMonth = computeMaxForecastMonth(currentTargetMonth, forecastHorizon)
    const forecastEndIndex = months.includes(forecastEndMonth)
      ? months.indexOf(forecastEndMonth)
      : months.length - 1

    // ── Bootstrap 置信区间带 ────────────────────────────────────
    const bootstrapSeries: any[] = []
    if (store.diagnosticsBootstrap?.lower && store.diagnosticsBootstrap?.upper) {
      const lowerData = store.diagnosticsBootstrap.lower as number[]
      const upperData = store.diagnosticsBootstrap.upper as number[]
      const dataStartIndex = months.findIndex((m) => m === firstForecastMonth)
      const forecastStart = dataStartIndex >= 0 ? dataStartIndex : months.length - forecastHorizon
      const forecastMonths = months.slice(forecastStart)
      const bandData = forecastMonths.map((_, i) => {
        if (i < lowerData.length && i < upperData.length) {
          return [lowerData[i], upperData[i]]
        }
        return null
      })
      if (bandData.some((v) => v !== null)) {
        bootstrapSeries.push({
          name: '置信区间',
          type: 'line',
          data: bandData,
          lineStyle: { opacity: 0 },
          areaStyle: { color: 'rgba(20,184,255,0.12)' },
          showSymbol: false,
          silent: true,
          z: 0
        })
      }
    }

    // ── 层次调和线（叠加到多国走势图）───────────────────────────
    const reconciliationLines = (() => {
      const results = store.reconciliationResults as Record<string, any> | null
      const algo = (store.reconciliationAlgorithm || 'ols') as string
      if (!results || !results[algo] || results[algo].status !== 'success') return []
      const reconciledTotal = results[algo].reconciled_total as number | null
      if (reconciledTotal == null) return []
      const historyTotal = results[algo].reconciled_history_total as number[] | null | undefined
      const historyMonths = results[algo].history_months as string[] | null | undefined
      // 找到最后一个有实际值的月份
      let buLastMonth = ''
      if (store.forecastTimelineRows && store.forecastTimelineRows.length > 0) {
        for (let i = store.forecastTimelineRows.length - 1; i >= 0; i--) {
          if (store.forecastTimelineRows[i].actual_value != null) {
            buLastMonth = store.forecastTimelineRows[i].month
            break
          }
        }
      }
      if (!buLastMonth) buLastMonth = latestActualMonth
      const forecastMonth =
        currentTargetMonth || (months.length > 0 ? months[months.length - 1] : '')
      if (
        historyTotal &&
        historyMonths &&
        historyTotal.length > 0 &&
        historyMonths.length === historyTotal.length
      ) {
        return buildReconciliationLines(
          algo as any,
          historyMonths,
          historyTotal,
          reconciledTotal,
          buLastMonth,
          forecastMonth
        )
      }
      // 回退：仅在预测月显示一个校准点
      const forecastData = totalTriplet[2]?.data as (number | null)[] | undefined
      const forecastMonths = months.filter((_m: string, i: number) => {
        return forecastData && i < forecastData.length && forecastData[i] !== null
      })
      const rcData = months.map((m: string) => {
        const fIdx = forecastMonths.indexOf(m)
        if (fIdx === forecastMonths.length - 1) return reconciledTotal
        return null
      })
      const algoLabel = algo === 'proportional' ? '比例' : algo === 'ols' ? 'OLS' : 'MinT'
      return [
        {
          name: `校准后总量 (${algoLabel})`,
          type: 'line' as const,
          data: rcData,
          lineStyle: { type: 'dashed' as const, width: 2, color: '#10b981' },
          itemStyle: { color: '#10b981' },
          symbol: 'diamond',
          symbolSize: 8,
          showInLegend: true,
          legendHoverLink: true,
          z: 5,
          tooltip: {
            valueFormatter: (value: any) =>
              value != null ? `${Number(value).toLocaleString('zh-CN')} 吨` : '-'
          }
        }
      ]
    })()

    // ── Legend 选中态 ────────────────────────────────────────────
    const legendSelected: Record<string, boolean> = {
      [SERIES_LABELS.total_import]: true,
      [`${SERIES_LABELS.total_import}（预测）`]: true
    }
    visibleCountryKeys.forEach((key) => {
      legendSelected[SERIES_LABELS[key]] = true
      legendSelected[`${SERIES_LABELS[key]}（预测）`] = true
    })
    reconciliationLines.forEach((line: any) => {
      legendSelected[line.name] = true
    })

    // ── Tooltip ──────────────────────────────────────────────────
    const tooltipFormatter = (params: TooltipParam[] | TooltipParam) => {
      const arr = Array.isArray(params) ? params : [params]
      if (arr.length === 0) return ''
      const label = arr[0].axisValue || arr[0].name || ''
      const isForecasting =
        firstForecastMonth && String(label) >= formatMonthAxis(firstForecastMonth)
      const lines: string[] = []
      const seen = new Set<string>()
      arr.forEach((item) => {
        if (!item.seriesName) return
        if (item.value === null || item.value === undefined) return
        const key = item.seriesName
        if (seen.has(key)) return
        seen.add(key)
        lines.push(`${item.marker}${item.seriesName}: ${formatDecimal(item.value as number)} 吨`)
      })
      return [`${label}`, `阶段：${isForecasting ? '预测区' : '历史区'}`, ...lines].join('<br/>')
    }

    // ── 组装 Option ─────────────────────────────────────────────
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
          `${SERIES_LABELS.total_import}（预测）`,
          ...visibleCountryKeys.flatMap((k) => [SERIES_LABELS[k], `${SERIES_LABELS[k]}（预测）`]),
          ...reconciliationLines.map((l: any) => l.name)
        ],
        selected: legendSelected
      },
      grid: getGridWithLegend(true, 'top', { left: 16, right: 24, bottom: showDataZoom ? 84 : 18 }),
      dataZoom: showDataZoom
        ? [
            {
              type: 'slider',
              xAxisIndex: 0,
              filterMode: 'none',
              startValue: months[0],
              endValue: months[months.length - 1],
              height: 20,
              bottom: 12
            },
            { type: 'inside', filterMode: 'none' }
          ]
        : undefined,
      xAxis: {
        type: 'category',
        data: months,
        axisLabel: {
          ...getAxisLabelStyle(),
          rotate: months.length > 18 ? 45 : 0,
          formatter: (value: string) => formatMonthAxis(value)
        },
        axisLine: getAxisLineStyle(),
        axisTick: getAxisTickStyle()
      },
      yAxis: {
        type: 'value',
        name: '进口量（吨）',
        nameLocation: 'middle',
        nameGap: 48,
        axisLabel: getAxisLabelStyle(),
        splitLine: getSplitLineStyle()
      },
      series: [
        ...totalTriplet,
        ...countryTriplets,
        ...reconciliationLines,
        ...bootstrapSeries,
        // 预测区分界线（markLine）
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
                    fontWeight: 600 as const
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
      ],
      animation: true,
      animationDuration: 600
    } as EChartsCoreOption
  }

  // ── 初始化图表 ────────────────────────────────────────────────
  let isDisposed = false

  async function initCountryLineChart() {
    await nextTick()
    if (isDisposed) return

    const option = buildOption()
    const hasNoData = monthsRef.value.length === 0
    initChart(option, hasNoData)
  }

  function refreshCountryLineChart() {
    if (isDisposed) return

    const option = buildOption()
    updateChart(option)
  }

  // ── 响应式刷新 ────────────────────────────────────────────────
  watch(monthsRef, () => refreshCountryLineChart(), { deep: false })

  // 层次调和算法切换时也刷新
  watch(
    () => [store.reconciliationAlgorithm, JSON.stringify(store.reconciliationResults)],
    () => refreshCountryLineChart()
  )

  // ── 清理 ──────────────────────────────────────────────────────
  onUnmounted(() => {
    isDisposed = true
    destroyChart()
  })

  return {
    countryLineChartRef: chartRef as Ref<HTMLDivElement | null>,
    initCountryLineChart,
    refreshCountryLineChart,
    buildOption
  }
}
