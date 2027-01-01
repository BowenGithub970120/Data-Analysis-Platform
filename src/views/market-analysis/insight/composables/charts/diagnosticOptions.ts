// 审计#9批次3: 类型错误已修复
/**
 * diagnosticOptions.ts
 * 单模型诊断图表 ECharts option 构建函数（9个）
 * 纯函数，无副作用，不依赖 Store
 */
import { getCssVar } from '@/utils/ui/colors'
import type { EChartsCoreOption } from '@/plugins/echarts'
import type {
  ModelDiagnosticsData,
  BootstrapBandData,
  LagCoefficient
} from '@/api/market/market-insight'
import { SHARED_GRID, sharedTooltip, chartColors } from './diagnosticUtils'

/** P0-1a: 残差直方图 + 重叠 KDE 曲线 */
export function buildResidualHistogramOption(data: ModelDiagnosticsData): EChartsCoreOption {
  const bins = data.residual_histogram_bins ?? []
  const counts = data.residual_histogram_counts ?? []
  const kdeX = data.residual_kde_x ?? []
  const kdeY = data.residual_kde_y ?? []

  const binLabels: string[] = []
  for (let i = 0; i < bins.length - 1; i++) {
    binLabels.push(((bins[i] + bins[i + 1]) / 2).toFixed(1))
  }

  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('item'),
    xAxis: {
      type: 'category',
      data: binLabels,
      axisLabel: { fontSize: 10, rotate: 0 },
      name: '残差值区间',
      nameLocation: 'middle',
      nameGap: 24
    },
    yAxis: {
      type: 'value',
      name: '频数',
      axisLabel: { fontSize: 10 }
    },
    series: [
      {
        name: '频数',
        type: 'bar',
        data: counts,
        barWidth: '80%',
        itemStyle: { color: chartColors.ACCENT, opacity: 0.75 }
      },
      {
        name: 'KDE',
        type: 'line',
        data: kdeX.map((x, i) => [x, kdeY[i]]),
        smooth: true,
        showSymbol: false,
        lineStyle: { color: chartColors.ACCENT_WARM, width: 2 },
        xAxisIndex: 0
      }
    ]
  } as EChartsCoreOption
}

/** P0-1b: 残差时序图（零线 markLine，正负不同色） */
export function buildResidualTimelineOption(data: ModelDiagnosticsData): EChartsCoreOption {
  const dates = data.residual_dates ?? []
  const residuals = data.residuals ?? []
  const posData = residuals.map((v) => (v >= 0 ? v : null))
  const negData = residuals.map((v) => (v < 0 ? v : null))

  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('axis'),
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { fontSize: 10, rotate: 45 }
    },
    yAxis: {
      type: 'value',
      name: '残差',
      axisLabel: { fontSize: 10 }
    },
    series: [
      {
        name: '正残差',
        type: 'bar',
        data: posData,
        barWidth: '60%',
        itemStyle: { color: chartColors.ACCENT },
        stack: 'residual'
      },
      {
        name: '负残差',
        type: 'bar',
        data: negData,
        barWidth: '60%',
        itemStyle: { color: chartColors.DANGER },
        stack: 'residual'
      }
    ],
    markLine: {
      silent: true,
      symbol: 'none',
      data: [{ yAxis: 0, lineStyle: { type: 'dashed', color: chartColors.NEUTRAL } }]
    }
  } as EChartsCoreOption
}

/** P0-2: 残差 ACF 柱状图（置信带 markLine） */
export function buildACFBarOption(
  lags: number[],
  values: number[],
  ciUpper: number[],
  _ciLower: number[]
): EChartsCoreOption {
  const ciVal = ciUpper.length > 0 ? ciUpper[0] : 0.2

  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('item'),
    xAxis: {
      type: 'category',
      data: lags.map(String),
      name: '滞后阶数',
      nameLocation: 'middle',
      nameGap: 24,
      axisLabel: { fontSize: 10 }
    },
    yAxis: {
      type: 'value',
      name: 'ACF',
      min: -1,
      max: 1,
      axisLabel: { fontSize: 10 }
    },
    series: [
      {
        name: 'ACF',
        type: 'bar',
        data: values,
        barWidth: '60%',
        itemStyle: {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
          color: (params: any) => {
            const v = params.value
            return v != null && Math.abs(v) > ciVal ? chartColors.ACCENT : chartColors.NEUTRAL
          }
        }
      }
    ],
    markLine: {
      silent: true,
      symbol: 'none',
      data: [
        { yAxis: ciVal, lineStyle: { type: 'dashed', color: chartColors.NEUTRAL } },
        { yAxis: -ciVal, lineStyle: { type: 'dashed', color: chartColors.NEUTRAL } }
      ]
    }
  } as EChartsCoreOption
}

/** P0-3: 滚动绝对误差折线图（含 MAE 水平参考线） */
export function buildRollingAELineOption(
  months: string[],
  values: number[],
  mae: number
): EChartsCoreOption {
  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('axis'),
    xAxis: {
      type: 'category',
      data: months,
      axisLabel: { fontSize: 10, rotate: 45 }
    },
    yAxis: {
      type: 'value',
      name: '|误差|',
      axisLabel: { fontSize: 10 }
    },
    series: [
      {
        name: '绝对误差',
        type: 'line',
        data: values,
        smooth: true,
        showSymbol: true,
        symbolSize: 4,
        lineStyle: { color: chartColors.ACCENT_WARM, width: 2 },
        itemStyle: { color: chartColors.ACCENT_WARM }
      }
    ],
    markLine: {
      silent: true,
      symbol: 'none',
      data: [
        {
          yAxis: mae,
          name: `MAE: ${mae.toFixed(0)}`,
          label: { formatter: `MAE: ${mae.toFixed(0)}`, fontSize: 10 },
          lineStyle: { type: 'dashed', color: chartColors.NEUTRAL }
        }
      ]
    }
  } as EChartsCoreOption
}

/** P1-1: ACF + PACF 双柱状图 */
export function buildACFPACFDualOption(
  acfLags: number[],
  acfValues: number[],
  pacfLags: number[],
  pacfValues: number[]
): EChartsCoreOption {
  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('axis'),
    legend: {
      data: ['ACF', 'PACF'],
      top: 0,
      textStyle: { fontSize: 10 }
    },
    xAxis: {
      type: 'category',
      data: acfLags.map(String),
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
    series: [
      {
        name: 'ACF',
        type: 'bar',
        data: acfValues,
        barWidth: '40%',
        barGap: '20%',
        itemStyle: { color: chartColors.ACCENT }
      },
      {
        name: 'PACF',
        type: 'bar',
        data: pacfValues,
        barWidth: '40%',
        itemStyle: { color: chartColors.ACCENT_WARM }
      }
    ]
  } as EChartsCoreOption
}

/** P1-2: 相空间散点 + 回归线 */
export function buildPhaseSpaceScatterOption(
  x: number[],
  y: number[],
  slope: number,
  intercept: number
): EChartsCoreOption {
  const scatterData = x.map((xi, i) => [xi, y[i]])
  const xMin = Math.min(...x)
  const xMax = Math.max(...x)
  const regLine = [
    [xMin, slope * xMin + intercept],
    [xMax, slope * xMax + intercept]
  ]

  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('item'),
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
    series: [
      {
        name: '相空间',
        type: 'scatter',
        data: scatterData,
        symbolSize: 6,
        itemStyle: { color: chartColors.ACCENT, opacity: 0.7 }
      },
      {
        name: '回归线',
        type: 'line',
        data: regLine,
        showSymbol: false,
        lineStyle: { color: chartColors.ACCENT_WARM, width: 1.5, type: 'dashed' },
        silent: true
      }
    ]
  } as EChartsCoreOption
}

/** P1-3: Q-Q 散点图 + 45°参考线 */
export function buildQQPlotOption(sample: number[], theoretical: number[]): EChartsCoreOption {
  const scatterData = sample.map((s, i) => [theoretical[i], s])
  const rangeMin = Math.min(...theoretical, ...sample)
  const rangeMax = Math.max(...theoretical, ...sample)

  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('item'),
    xAxis: {
      type: 'value',
      name: '理论分位数 (标准正态)',
      axisLabel: { fontSize: 10 }
    },
    yAxis: {
      type: 'value',
      name: '样本分位数',
      axisLabel: { fontSize: 10 }
    },
    series: [
      {
        name: 'Q-Q',
        type: 'scatter',
        data: scatterData,
        symbolSize: 5,
        itemStyle: { color: chartColors.ACCENT, opacity: 0.7 }
      }
    ],
    markLine: {
      silent: true,
      symbol: 'none',
      data: [
        [
          { coord: [rangeMin, rangeMin] },
          { coord: [rangeMax, rangeMax], lineStyle: { type: 'dashed', color: chartColors.NEUTRAL } }
        ]
      ]
    }
  } as EChartsCoreOption
}

/** P2-1: Bootstrap 带状图（areaStyle 填充置信区间 + 点预测线） */
export function buildBootstrapBandOption(data: BootstrapBandData): EChartsCoreOption {
  const months = data.months ?? []
  const point = data.point_forecast ?? []
  const lower = data.lower_band ?? []
  const upper = data.upper_band ?? []

  return {
    grid: { ...SHARED_GRID, bottom: 36 },
    tooltip: sharedTooltip('axis'),
    xAxis: {
      type: 'category',
      data: months,
      axisLabel: { fontSize: 10, rotate: 45 }
    },
    yAxis: {
      type: 'value',
      name: '预测值',
      axisLabel: { fontSize: 10 }
    },
    series: [
      {
        name: '95% 置信区间',
        type: 'line',
        data: upper,
        lineStyle: { opacity: 0 },
        areaStyle: { color: chartColors.ACCENT, opacity: 0.15 },
        showSymbol: false,
        stack: 'band',
        silent: true
      },
      {
        name: '置信区间下界',
        type: 'line',
        data: lower,
        lineStyle: { opacity: 0 },
        areaStyle: { color: getCssVar('--art-gray-900'), opacity: 1 },
        showSymbol: false,
        stack: 'band',
        silent: true
      },
      {
        name: '点预测',
        type: 'line',
        data: point,
        smooth: true,
        showSymbol: true,
        symbolSize: 4,
        lineStyle: { color: chartColors.ACCENT, width: 2 },
        itemStyle: { color: chartColors.ACCENT }
      }
    ]
  } as EChartsCoreOption
}

/** P2-2: 滞后项系数柱状图 + 误差棒（按 category 配色） */
export function buildLagCoefBarOption(coeffs: LagCoefficient[]): EChartsCoreOption {
  const labels = coeffs.map((c) => c.name ?? `Lag ${c.lag ?? 0}`)
  const errorBars = coeffs.map((c) => [c.ci_lower, c.ci_upper])
  const presentCategories = Array.from(new Set(coeffs.map((c) => c.category ?? 'feature')))

  return {
    grid: { ...SHARED_GRID },
    legend:
      presentCategories.length > 1
        ? {
            bottom: 0,
            icon: 'roundRect',
            itemWidth: 10,
            itemHeight: 10,
            textStyle: { fontSize: 10 }
          }
        : undefined,
    tooltip: {
      trigger: 'item',
      confine: true,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        const idx = params.dataIndex
        if (idx == null || !coeffs[idx]) return ''
        const c = coeffs[idx]
        const title = c.name ?? `Lag ${c.lag ?? 0}`
        return `${title}<br/>分类: ${c.category ?? 'feature'}<br/>系数: ${c.coef.toFixed(4)}<br/>95% CI: [${c.ci_lower.toFixed(4)}, ${c.ci_upper.toFixed(4)}]`
      }
    },
    xAxis: {
      type: 'category',
      data: labels,
      name: '系数项',
      nameLocation: 'middle',
      nameGap: 24,
      axisLabel: { fontSize: 10, rotate: labels.some((l) => l.length > 6) ? 30 : 0 }
    },
    yAxis: {
      type: 'value',
      name: '系数值',
      axisLabel: { fontSize: 10 }
    },
    series: [
      {
        name: '系数',
        type: 'bar',
        data: coeffs.map((c) => c.coef),
        barWidth: '60%',
        itemStyle: {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
          color: (params: any) => {
            const c = coeffs[params.dataIndex]
            return chartColors[c?.category ?? 'feature'] ?? chartColors.ACCENT
          }
        }
      },
      {
        name: 'CI 上限',
        type: 'scatter',
        data: errorBars.map(([_lo, hi]) => hi),
        symbolSize: 4,
        itemStyle: { color: chartColors.NEUTRAL },
        silent: true
      },
      {
        name: 'CI 下限',
        type: 'scatter',
        data: errorBars.map(([lo, _hi]) => lo),
        symbolSize: 4,
        itemStyle: { color: chartColors.NEUTRAL },
        silent: true
      }
    ]
  } as EChartsCoreOption
}
