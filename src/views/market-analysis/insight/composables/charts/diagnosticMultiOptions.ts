// 审计#9批次3: 类型错误已修复
/**
 * diagnosticMultiOptions.ts
 * 多模型叠加诊断图表 ECharts option 构建函数（9个 Multi-*）
 * 纯函数，无副作用，不依赖 Store
 */
import { getCssVar } from '@/utils/ui/colors'
import type { EChartsCoreOption } from '@/plugins/echarts'
import type { ModelDiagnosticsMap } from '@/api/market/market-insight'
import {
  SHARED_GRID,
  sharedTooltip,
  chartColors,
  computeQQData,
  buildLegend,
  buildMultiLagBar
} from './diagnosticUtils'

/** Multi-1: 多模型残差直方图（KDE 曲线叠加） */
export function buildMultiResidualHistogramOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key)) continue
    if (!data) continue
    const kdeX = data.residual_kde_x ?? []
    const kdeY = data.residual_kde_y ?? []
    if (kdeX.length === 0 || kdeX.length !== kdeY.length) continue
    series.push({
      name: labelOf(key),
      type: 'line',
      data: kdeX.map((x, i) => [x, kdeY[i]]),
      smooth: true,
      showSymbol: false,
      lineStyle: { color: colorOf(key), width: 1.6 }
    })
  }
  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('axis'),
    legend: buildLegend(series.length),
    xAxis: {
      type: 'value',
      name: '残差值',
      axisLabel: { fontSize: 10 }
    },
    yAxis: {
      type: 'value',
      name: 'KDE 密度',
      axisLabel: { fontSize: 10 }
    },
    series
  } as EChartsCoreOption
}

/** Multi-2: 多模型残差时序（line 叠加） */
export function buildMultiResidualTimelineOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  const xSet = new Set<string>()
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const dates = data.residual_dates ?? []
    const residuals = data.residuals ?? []
    if (dates.length === 0 || dates.length !== residuals.length) continue
    dates.forEach((d) => xSet.add(d))
    series.push({
      name: labelOf(key),
      type: 'line',
      data: dates.map((d, i) => [d, residuals[i]]),
      showSymbol: false,
      lineStyle: { color: colorOf(key), width: 1.4 }
    })
  }
  const xAxisData = Array.from(xSet).sort()
  const indexedSeries = series.map((s) => {
    const idxMap = new Map<string, number>()
    xAxisData.forEach((d, i) => idxMap.set(d, i))
    return {
      ...s,
      data: s.data.map(([d, v]: [string, number]) => [idxMap.get(d) ?? 0, v])
    }
  })
  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('axis'),
    legend: buildLegend(series.length),
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: { fontSize: 10, rotate: 45 }
    },
    yAxis: {
      type: 'value',
      name: '残差',
      axisLabel: { fontSize: 10 }
    },
    series: indexedSeries
  } as EChartsCoreOption
}

/** Multi-3: 多模型 ACF 分组柱状图 */
export function buildMultiACFOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  return buildMultiLagBar(
    map,
    visible,
    colorOf,
    labelOf,
    (d) => ({ lags: d.residual_acf_lags ?? [], values: d.residual_acf_values ?? [] }),
    'ACF',
    -1,
    1
  )
}

/** Multi-4: 多模型滚动绝对误差（line 叠加） */
export function buildMultiRollingAEOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  const xSet = new Set<string>()
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const months = data.rolling_ae_months ?? []
    const values = data.rolling_ae_values ?? []
    if (months.length === 0 || months.length !== values.length) continue
    months.forEach((m) => xSet.add(m))
    series.push({
      name: labelOf(key),
      type: 'line',
      data: months.map((m, i) => [m, values[i]]),
      showSymbol: false,
      lineStyle: { color: colorOf(key), width: 1.4 }
    })
  }
  const xAxisData = Array.from(xSet).sort()
  const indexedSeries = series.map((s) => {
    const idxMap = new Map<string, number>()
    xAxisData.forEach((m, i) => idxMap.set(m, i))
    return {
      ...s,
      data: s.data.map(([m, v]: [string, number]) => [idxMap.get(m) ?? 0, v])
    }
  })
  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('axis'),
    legend: buildLegend(series.length),
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: { fontSize: 10, rotate: 45 }
    },
    yAxis: {
      type: 'value',
      name: '|误差|',
      axisLabel: { fontSize: 10 }
    },
    series: indexedSeries
  } as EChartsCoreOption
}

/** Multi-5: 多模型 ACF + PACF 分组柱状图（双系列/模型） */
export function buildMultiACFPACFOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  const xSet = new Set<string>()
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const acfLags = data.series_acf_lags ?? []
    const acfValues = data.series_acf_values ?? []
    const pacfLags = data.series_pacf_lags ?? []
    const pacfValues = data.series_pacf_values ?? []
    if (acfLags.length === 0 || acfLags.length !== acfValues.length) continue
    acfLags.forEach((l) => xSet.add(String(l)))
    const idxMap = new Map<string, number>()
    Array.from(xSet).forEach((l, i) => idxMap.set(l, i))
    series.push({
      name: `${labelOf(key)} · ACF`,
      type: 'bar',
      data: acfLags.map((l, i) => [idxMap.get(String(l)) ?? 0, acfValues[i]]),
      itemStyle: { color: colorOf(key), opacity: 0.85 }
    })
    if (pacfLags.length === pacfValues.length && pacfLags.length > 0) {
      series.push({
        name: `${labelOf(key)} · PACF`,
        type: 'bar',
        data: pacfLags.map((l, i) => [idxMap.get(String(l)) ?? 0, pacfValues[i]]),
        itemStyle: { color: colorOf(key), opacity: 0.45 }
      })
    }
  }
  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('axis'),
    legend: buildLegend(series.length, 28),
    xAxis: {
      type: 'category',
      data: Array.from(xSet).sort((a, b) => Number(a) - Number(b)),
      name: '滞后阶数',
      nameLocation: 'middle',
      nameGap: 24,
      axisLabel: { fontSize: 10 }
    },
    yAxis: {
      type: 'value',
      name: '相关系数',
      min: -1,
      max: 1,
      axisLabel: { fontSize: 10 }
    },
    series
  } as EChartsCoreOption
}

/** Multi-6: 多模型相空间（仅散点） */
export function buildMultiPhaseSpaceOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const x = data.phase_space_x ?? []
    const y = data.phase_space_y ?? []
    if (x.length !== y.length || x.length < 2) continue
    series.push({
      name: labelOf(key),
      type: 'scatter',
      data: x.map((xi, i) => [xi, y[i]]),
      symbolSize: 4,
      itemStyle: { color: colorOf(key), opacity: 0.6 }
    })
  }
  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('item'),
    legend: buildLegend(series.length),
    xAxis: {
      type: 'value',
      name: 'y_t',
      axisLabel: { fontSize: 10 }
    },
    yAxis: {
      type: 'value',
      name: 'y_{t-1}',
      axisLabel: { fontSize: 10 }
    },
    series
  } as EChartsCoreOption
}

/** Multi-7: 多模型 Q-Q 图 */
export function buildMultiQQOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  let xMin = Infinity
  let xMax = -Infinity
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const residuals = data.residuals ?? []
    if (residuals.length < 3) continue
    const qq = computeQQData(residuals)
    if (qq.sample.length === 0) continue
    xMin = Math.min(xMin, ...qq.theoretical)
    xMax = Math.max(xMax, ...qq.theoretical)
    series.push({
      name: labelOf(key),
      type: 'scatter',
      data: qq.theoretical.map((t, i) => [t, qq.sample[i]]),
      symbolSize: 4,
      itemStyle: { color: colorOf(key), opacity: 0.7 }
    })
  }
  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('item'),
    legend: buildLegend(series.length),
    xAxis: {
      type: 'value',
      name: '理论分位数',
      axisLabel: { fontSize: 10 }
    },
    yAxis: {
      type: 'value',
      name: '样本分位数',
      axisLabel: { fontSize: 10 }
    },
    series,
    markLine:
      Number.isFinite(xMin) && Number.isFinite(xMax)
        ? {
            silent: true,
            symbol: 'none',
            data: [
              [
                { coord: [xMin, xMin] },
                { coord: [xMax, xMax], lineStyle: { type: 'dashed', color: chartColors.NEUTRAL } }
              ]
            ]
          }
        : undefined
  } as EChartsCoreOption
}

/** Multi-8: 多模型滞后项系数（分组柱状图） */
export function buildMultiLagCoefOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  const nameSet = new Set<string>()
  type CoefEntry = { name: string; coef: number; ciLower: number; ciUpper: number }
  const perModel: Record<string, CoefEntry[]> = {}
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const coeffs = data.lag_coefficients ?? []
    if (coeffs.length === 0) continue
    perModel[key] = coeffs.map((c) => ({
      name: c.name ?? `Lag ${c.lag ?? 0}`,
      coef: c.coef,
      ciLower: c.ci_lower,
      ciUpper: c.ci_upper
    }))
    coeffs.forEach((c) => nameSet.add(c.name ?? `Lag ${c.lag ?? 0}`))
  }
  const names = Array.from(nameSet)
  const idxMap = new Map<string, number>()
  names.forEach((n, i) => idxMap.set(n, i))
  for (const [key, entries] of Object.entries(perModel)) {
    const valueByName = new Map<string, CoefEntry>()
    for (const e of entries) valueByName.set(e.name, e)
    series.push({
      name: labelOf(key),
      type: 'bar',
      data: names.map((n) => {
        const e = valueByName.get(n)
        if (!e) return null
        return {
          value: [idxMap.get(n) ?? 0, e.coef],
          itemStyle: { color: colorOf(key) }
        }
      }),
      barWidth: '60%'
    })
  }
  return {
    grid: { ...SHARED_GRID },
    legend: buildLegend(series.length),
    tooltip: sharedTooltip('item'),
    xAxis: {
      type: 'category',
      data: names,
      name: '系数项',
      nameLocation: 'middle',
      nameGap: 24,
      axisLabel: { fontSize: 10, rotate: names.some((n) => n.length > 6) ? 30 : 0 }
    },
    yAxis: {
      type: 'value',
      name: '系数值',
      axisLabel: { fontSize: 10 }
    },
    series
  } as EChartsCoreOption
}

/** Multi-9: 多模型 Bootstrap 预测置信区间 */
export function buildMultiBootstrapBandOption(
  map: ModelDiagnosticsMap,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string
): EChartsCoreOption {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  const xSet = new Set<string>()
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const months = data.bootstrap_months ?? []
    const point = data.bootstrap_point_forecast ?? []
    if (months.length === 0 || months.length !== point.length) continue
    months.forEach((m) => xSet.add(m))
  }
  const xAxisData = Array.from(xSet).sort()
  const idxMap = new Map<string, number>()
  xAxisData.forEach((m, i) => idxMap.set(m, i))

  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const months = data.bootstrap_months ?? []
    const point = data.bootstrap_point_forecast ?? []
    const lower = data.bootstrap_lower_band ?? []
    const upper = data.bootstrap_upper_band ?? []
    if (months.length === 0 || months.length !== point.length) continue
    const color = colorOf(key)
    if (lower.length === months.length && upper.length === months.length) {
      series.push({
        name: `${labelOf(key)} · 95% CI`,
        type: 'line',
        data: months.map((m, i) => [idxMap.get(m) ?? 0, upper[i]]),
        showSymbol: false,
        lineStyle: { opacity: 0 },
        areaStyle: { color, opacity: 0.12 },
        stack: `band-${key}`,
        silent: true
      })
      series.push({
        name: `${labelOf(key)} · CI lower`,
        type: 'line',
        data: months.map((m, i) => [idxMap.get(m) ?? 0, lower[i]]),
        showSymbol: false,
        lineStyle: { opacity: 0 },
        areaStyle: { color: getCssVar('--art-gray-900'), opacity: 1 },
        stack: `band-${key}`,
        silent: true
      })
    }
    series.push({
      name: `${labelOf(key)} · 点预测`,
      type: 'line',
      data: months.map((m, i) => [idxMap.get(m) ?? 0, point[i]]),
      showSymbol: true,
      symbolSize: 4,
      smooth: true,
      lineStyle: { color, width: 1.6 },
      itemStyle: { color }
    })
  }
  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('axis'),
    legend: buildLegend(Math.ceil(series.length / 2), 28),
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: { fontSize: 10, rotate: 45 }
    },
    yAxis: {
      type: 'value',
      name: '预测值',
      axisLabel: { fontSize: 10 }
    },
    series
  } as EChartsCoreOption
}
