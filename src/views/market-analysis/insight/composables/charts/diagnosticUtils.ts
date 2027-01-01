// 审计#9批次3: 类型错误已修复
/**
 * diagnosticUtils.ts
 * 诊断图表共享常量、类型、工具函数
 */
import { tokenMap } from '../chartTokens'

// ── 共享 grid / tooltip ──────────────────────────────────────────────
export const SHARED_GRID = {
  left: 48,
  right: 16,
  top: 36,
  bottom: 32,
  containLabel: false
} as const

export function sharedTooltip(trigger: 'axis' | 'item' = 'axis') {
  return { trigger, confine: true }
}

// ── 颜色令牌（全部来自设计令牌，禁止硬编码）────────────────────────
// ACCENT / ACCENT_WARM / NEUTRAL / DANGER 为语义名，
// ar…info 为滞后项系数分类色，两者共存于同一张色表。
export const chartColors: Record<string, string> = tokenMap({
  ACCENT: '--chart-1',
  ACCENT_WARM: '--chart-3',
  NEUTRAL: '--art-gray-400',
  DANGER: '--art-danger',
  ar: '--chart-1',
  ma: '--chart-5',
  sar: '--chart-2',
  sma: '--chart-3',
  feature: '--chart-6',
  intercept: '--art-gray-500',
  weight: '--chart-4',
  importance: '--chart-2',
  residual: '--art-danger',
  exog: '--chart-3',
  info: '--art-gray-400'
})

// ── Abramowitz-Stegun 正态分位数近似 ─────────────────────────────────
export function normalQuantile(p: number): number {
  if (p <= 0 || p >= 1) return 0
  const a1 = -39.6968302866538
  const a2 = 220.9460984245205
  const a3 = -275.9285104469687
  const a4 = 138.357751867269
  const a5 = -30.6647980661472
  const _a6 = 2.50662827745924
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
export interface QQRawData {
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
    const p = (i + 0.375) / (n + 0.25)
    sample.push(sorted[i])
    theoretical.push(normalQuantile(p))
  }
  return { sample, theoretical }
}

// ── Multi 内部辅助 ───────────────────────────────────────────────────
export function buildLegend(count: number, _extraHeight = 0) {
  if (count === 0) return undefined
  return {
    top: 0,
    type: count > 6 ? ('scroll' as const) : ('plain' as const),
    textStyle: { fontSize: 10 },
    itemWidth: 10,
    itemHeight: 8
  }
}

export function buildMultiLagBar(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  map: any,
  visible: Set<string>,
  colorOf: (k: string) => string,
  labelOf: (k: string) => string,
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  extract: (d: any) => { lags: number[]; values: number[] },
  yName: string,
  yMin: number,
  yMax: number
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): any {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const series: any[] = []
  const lagSet = new Set<number>()
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const { lags, values } = extract(data)
    if (lags.length === 0 || lags.length !== values.length) continue
    lags.forEach((l) => lagSet.add(l))
  }
  const xAxisData = Array.from(lagSet).sort((a, b) => a - b)
  const idxMap = new Map<number, number>()
  xAxisData.forEach((l, i) => idxMap.set(l, i))
  for (const [key, data] of Object.entries(map)) {
    if (!visible.has(key) || !data) continue
    const { lags, values } = extract(data)
    if (lags.length === 0 || lags.length !== values.length) continue
    series.push({
      name: labelOf(key),
      type: 'bar',
      data: lags.map((l, i) => [idxMap.get(l) ?? 0, values[i]]),
      barWidth: '60%',
      itemStyle: { color: colorOf(key), opacity: 0.85 }
    })
  }
  return {
    grid: { ...SHARED_GRID },
    tooltip: sharedTooltip('axis'),
    legend: buildLegend(series.length),
    xAxis: {
      type: 'category',
      data: xAxisData.map(String),
      name: '滞后阶数',
      nameLocation: 'middle',
      nameGap: 24,
      axisLabel: { fontSize: 10 }
    },
    yAxis: {
      type: 'value',
      name: yName,
      min: yMin,
      max: yMax,
      axisLabel: { fontSize: 10 }
    },
    series
  }
}
