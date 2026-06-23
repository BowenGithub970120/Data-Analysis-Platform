/**
 * useDiagnosticCharts
 * 诊断图表 ECharts option 构建器 + Q-Q 图前端计算
 *
 * 所有函数均为纯函数，无副作用，不依赖 Pinia Store。
 */
import type { EChartsCoreOption } from '@/plugins/echarts'
import type {
  ModelDiagnosticsData,
  BootstrapBandData,
  LagCoefficient
} from '@/api/market/market-insight'

// ── 共享 grid / tooltip ──────────────────────────────────────────────

const SHARED_GRID = {
  left: 48,
  right: 16,
  top: 24,
  bottom: 32,
  containLabel: false
} as const

function sharedTooltip(trigger: 'axis' | 'item' = 'axis') {
  return { trigger, confine: true }
}

// ── 颜色令牌（通过 CSS 变量引用，此处用 ECharts 可识别的色值）───────
const ACCENT = '#4f8ef7'
const ACCENT_WARM = '#f2994a'
const NEUTRAL = '#93a3b8'
const DANGER = '#ef4444'

// ── Abramowitz-Stegun 正态分位数近似 ─────────────────────────────────

function normalQuantile(p: number): number {
  // Abramowitz & Stegun approximation for probit
  if (p <= 0 || p >= 1) return 0
  const a1 = -39.6968302866538
  const a2 = 220.9460984245205
  const a3 = -275.9285104469687
  const a4 = 138.357751867269
  const a5 = -30.6647980661472
  const a6 = 2.50662827745924
  const b1 = -54.4760987982241
  const b2 = 161.5858368580409
  const b3 = -155.6989798598866
  const b4 = 66.8013118877197
  const b5 = -13.2806815528857

  const q = p - 0.5
  if (Math.abs(q) < 0.42) {
    const r = q * q
    return (
      (q * ((((a1 * r + a2) * r + a3) * r + a4) * r + a5)) /
      (((((b1 * r + b2) * r + b3) * r + b4) * r + b5) * r + 1)
    )
  }
  const r = Math.sqrt(-Math.log(q > 0 ? 1 - p : p))
  const sign = q > 0 ? 1 : -1
  const val =
    ((((a1 * r + a2) * r + a3) * r + a4) * r + a5) /
    (((((b1 * r + b2) * r + b3) * r + b4) * r + b5) * r + 1)
  return sign * val
}

// ── Q-Q 图数据计算 ───────────────────────────────────────────────────

interface QQRawData {
  sample: number[]
  theoretical: number[]
}

export function computeQQData(residuals: number[]): QQRawData {
  if (!residuals || residuals.length < 3) {
    return { sample: [], theoretical: [] }
  }
  const sorted = [...residuals].sort((a, b) => a - b)
  const n = sorted.length
  const sample: number[] = []
  const theoretical: number[] = []
  for (let i = 0; i < n; i++) {
    // Blom position: (i + 0.375) / (n + 0.25)
    const p = (i + 0.375) / (n + 0.25)
    sample.push(sorted[i])
    theoretical.push(normalQuantile(p))
  }
  return { sample, theoretical }
}

// ── 9 个 ECharts option 构建函数 ─────────────────────────────────────

/** P0-1a: 残差直方图 + 重叠 KDE 曲线 */
export function buildResidualHistogramOption(data: ModelDiagnosticsData): EChartsCoreOption {
  const bins = data.residual_histogram_bins ?? []
  const counts = data.residual_histogram_counts ?? []
  const kdeX = data.residual_kde_x ?? []
  const kdeY = data.residual_kde_y ?? []

  // bin 中心作为 x 轴标签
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
        itemStyle: { color: ACCENT, opacity: 0.75 }
      },
      {
        name: 'KDE',
        type: 'line',
        data: kdeX.map((x, i) => [x, kdeY[i]]),
        smooth: true,
        showSymbol: false,
        lineStyle: { color: ACCENT_WARM, width: 2 },
        xAxisIndex: 0
      }
    ]
  } as EChartsCoreOption
}

/** P0-1b: 残差时序图（零线 markLine，正负不同色） */
export function buildResidualTimelineOption(data: ModelDiagnosticsData): EChartsCoreOption {
  const dates = data.residual_dates ?? []
  const residuals = data.residuals ?? []

  // 正/负分色数据
  const posData = residuals.map((v, i) => (v >= 0 ? v : null))
  const negData = residuals.map((v, i) => (v < 0 ? v : null))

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
        itemStyle: { color: ACCENT },
        stack: 'residual'
      },
      {
        name: '负残差',
        type: 'bar',
        data: negData,
        barWidth: '60%',
        itemStyle: { color: DANGER },
        stack: 'residual'
      }
    ],
    markLine: {
      silent: true,
      symbol: 'none',
      data: [{ yAxis: 0, lineStyle: { type: 'dashed', color: NEUTRAL } }]
    }
  } as EChartsCoreOption
}

/** P0-2: 残差 ACF 柱状图（置信带 markLine） */
export function buildACFBarOption(
  lags: number[],
  values: number[],
  ciUpper: number[],
  ciLower: number[]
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
          color: (params: any) => {
            const v = params.value
            return v != null && Math.abs(v) > ciVal ? ACCENT : NEUTRAL
          }
        }
      }
    ],
    markLine: {
      silent: true,
      symbol: 'none',
      data: [
        { yAxis: ciVal, lineStyle: { type: 'dashed', color: NEUTRAL } },
        { yAxis: -ciVal, lineStyle: { type: 'dashed', color: NEUTRAL } }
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
        lineStyle: { color: ACCENT_WARM, width: 2 },
        itemStyle: { color: ACCENT_WARM }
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
          lineStyle: { type: 'dashed', color: NEUTRAL }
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
        itemStyle: { color: ACCENT }
      },
      {
        name: 'PACF',
        type: 'bar',
        data: pacfValues,
        barWidth: '40%',
        itemStyle: { color: ACCENT_WARM }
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
        itemStyle: { color: ACCENT, opacity: 0.7 }
      },
      {
        name: '回归线',
        type: 'line',
        data: regLine,
        showSymbol: false,
        lineStyle: { color: ACCENT_WARM, width: 1.5, type: 'dashed' },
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
        itemStyle: { color: ACCENT, opacity: 0.7 }
      }
    ],
    markLine: {
      silent: true,
      symbol: 'none',
      data: [
        [
          { coord: [rangeMin, rangeMin] },
          { coord: [rangeMax, rangeMax], lineStyle: { type: 'dashed', color: NEUTRAL } }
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
        areaStyle: { color: ACCENT, opacity: 0.15 },
        showSymbol: false,
        stack: 'band',
        silent: true
      },
      {
        name: '置信区间下界',
        type: 'line',
        data: lower,
        lineStyle: { opacity: 0 },
        areaStyle: { color: '#fff', opacity: 1 },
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
        lineStyle: { color: ACCENT, width: 2 },
        itemStyle: { color: ACCENT }
      }
    ]
  } as EChartsCoreOption
}

/** 系数 category → 配色（与 ECharts 默认 palette 协调） */
const CATEGORY_COLORS: Record<string, string> = {
  ar: '#5470c6',
  ma: '#ee6666',
  sar: '#91cc75',
  sma: '#fac858',
  feature: '#73c0de',
  intercept: '#999999',
  weight: '#9a60b4',
  importance: '#3ba272',
  residual: '#c23531',
  exog: '#d48265',
  info: '#cccccc'
}

/** P2-2: 滞后项系数柱状图 + 误差棒（按 category 配色） */
export function buildLagCoefBarOption(coeffs: LagCoefficient[]): EChartsCoreOption {
  const labels = coeffs.map((c) => c.name ?? `Lag ${c.lag ?? 0}`)
  const errorBars = coeffs.map((c) => [c.ci_lower, c.ci_upper])
  // 收集出现的 category 集合（用于 legend）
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
          color: (params: any) => {
            const c = coeffs[params.dataIndex]
            return CATEGORY_COLORS[c?.category ?? 'feature'] ?? ACCENT
          }
        }
      },
      {
        name: 'CI 上限',
        type: 'scatter',
        data: errorBars.map(([lo, hi]) => hi),
        symbolSize: 4,
        itemStyle: { color: NEUTRAL },
        silent: true
      },
      {
        name: 'CI 下限',
        type: 'scatter',
        data: errorBars.map(([lo, hi]) => lo),
        symbolSize: 4,
        itemStyle: { color: NEUTRAL },
        silent: true
      }
    ]
  } as EChartsCoreOption
}
