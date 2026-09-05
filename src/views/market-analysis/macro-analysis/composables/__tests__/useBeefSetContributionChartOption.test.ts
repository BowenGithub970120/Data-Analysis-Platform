/**
 * useBeefSetContributionChartOption —— 件套价值构成图 option 单元测试
 *
 * 验证（2025 语义改造后口径）：
 * 1. findPrevValidIndex：取 i 前最近的有效行（跳过中间无效/空行）
 * 2. toDailyDeltaValue：Δ_{i,t} = c'_{i,t} − c'_{i,prev}，c' = partContribs × k
 *    （k 随期变化，必须乘）；无前一行/缺失 → null
 * 3. deriveDailySummary：取最新两个有效行，ΔV / Δc'_i / pct_i 与手算一致；
 *    ΣΔ = setDelta（±0.01）；不足两有效行 valid=false；ΣΔ≈0 时 pct=null
 * 4. buildContributionChartOption gain 分支：type:'bar' + 同一 stack，
 *    单根柱 Σseries = setPrice_t − setPrice_prev（±0.01）；含负值用例；首行 null
 * 5. amount 分支保持原口径（aligned = partContribs × k + 件套成品价折线）
 * 6. chartOption 纯派生：同输入两次结果深度相等（结构除新闭包身份外完全一致）
 */
import { describe, it, expect } from 'vitest'
import {
  toDailyDeltaValue,
  toAlignedAmountValue,
  findPrevValidIndex,
  deriveDailySummary,
  buildContributionChartOption,
  sortPartsByWeightDesc,
  sortTooltipSeriesForDisplay,
  SET_PRICE_SERIES_NAME,
  type ContributionPartMeta,
  type ContributionViewMode
} from '../useBeefSetContributionChartOption'
import { CHART_COLORS } from '../beef/chartColors'
import type { DailyContributionRow } from '../useBeefSetArbitrage'

// ── 二部位 fixture（c' = partContribs × k，便于手算） ──
// prev（t_{-1}）：A 30、B 20，合成 50、件套 60 → k = 1.2；c'A = 36、c'B = 24，Σ = 60
// up（t_0）：A 33、B 22，合成 55、件套 77 → k = 1.4；c'A = 46.2、c'B = 30.8，Σ = 77
//   ΔA = 46.2 − 36 = 10.2；ΔB = 30.8 − 24 = 6.8；ΣΔ = 17 = setDelta（77 − 60）
const META: ContributionPartMeta[] = [
  { part: 'A', weight: 60 },
  { part: 'B', weight: 40 }
]

function contribsRow(overrides: Partial<DailyContributionRow> = {}): DailyContributionRow {
  return {
    date: '2024-01-01',
    setPrice: 60,
    synthPrice: 50,
    spread: -10,
    isSetFilled: false,
    isSynthFilled: false,
    partContribs: { A: 30, B: 20 },
    setPriceRaw: 60,
    synthTotalRaw: 50,
    k: 1.2,
    filledParts: [],
    ...overrides
  }
}

/** 环比基准行 / 前一日有效行 t_{-1} */
function prevRow(): DailyContributionRow {
  return contribsRow({})
}

/** 上行日（k 1.2→1.4 + 贡献变）：ΔA = 10.2、ΔB = 6.8 */
function upRow(): DailyContributionRow {
  return contribsRow({
    date: '2024-01-03',
    setPrice: 77,
    synthPrice: 55,
    spread: -22,
    partContribs: { A: 33, B: 22 },
    setPriceRaw: 77,
    synthTotalRaw: 55,
    k: 1.4
  })
}

/** 下行日（k 变 1.0）：c'A = 30、c'B = 20，Σ = 50 → ΔA = −6、ΔB = −4、ΣΔ = −10 */
function downRow(): DailyContributionRow {
  return contribsRow({
    date: '2024-01-04',
    setPrice: 50,
    synthPrice: 50,
    spread: 0,
    partContribs: { A: 30, B: 20 },
    setPriceRaw: 50,
    synthTotalRaw: 50,
    k: 1.0
  })
}

/** k 跳变日（k 1.2→1.6，贡献不变）：ΔA = 30×1.6 − 30×1.2 = 12 ≠ 0 → 证明 k 参与乘法 */
function kJumpRow(): DailyContributionRow {
  return contribsRow({
    date: '2024-01-05',
    setPrice: 80,
    synthPrice: 50,
    spread: -30,
    partContribs: { A: 30, B: 20 },
    setPriceRaw: 80,
    synthTotalRaw: 50,
    k: 1.6
  })
}

/** 零合计日：ΔA = 48 − 36 = 12、ΔB = 12 − 24 = −12、ΣΔ = 0 → pct 应标 null */
function zeroSumRow(): DailyContributionRow {
  return contribsRow({
    date: '2024-01-06',
    setPrice: 60,
    synthPrice: 50,
    spread: -10,
    partContribs: { A: 40, B: 10 },
    setPriceRaw: 60,
    synthTotalRaw: 50,
    k: 1.2
  })
}

/** 全空行（k null + partContribs null）—— 模拟不可算日 */
function brokenRow(): DailyContributionRow {
  return {
    date: '2024-01-02',
    setPrice: null,
    synthPrice: null,
    spread: null,
    isSetFilled: false,
    isSynthFilled: false,
    partContribs: null,
    setPriceRaw: null,
    synthTotalRaw: null,
    k: null,
    filledParts: []
  }
}

/** 跨越一个空日的上行日序列：prev → 空日 → up */
function upDaySeries(): DailyContributionRow[] {
  return [prevRow(), brokenRow(), upRow()]
}

function toPartsMeta(scrambled = false): ContributionPartMeta[] {
  return scrambled ? [...META].reverse() : META
}

// ── 1. findPrevValidIndex ───────────────────────────────
describe('findPrevValidIndex — 前一个有效行', () => {
  it('跳过中间无效行取最近的有效行', () => {
    // 0 空、1 prev、2 空、3 up、4 空
    const rows = [brokenRow(), prevRow(), brokenRow(), upRow(), brokenRow()]
    expect(findPrevValidIndex(rows, 3)).toBe(1)
    expect(findPrevValidIndex(rows, 2)).toBe(1) // 目标自身无效也取其前最近有效
    expect(findPrevValidIndex(rows, 4)).toBe(3)
  })

  it('i 前无有效行 → -1（含 i=0 与空数组）', () => {
    expect(findPrevValidIndex([prevRow()], 0)).toBe(-1)
    expect(findPrevValidIndex([brokenRow(), prevRow()], 1)).toBe(-1) // 0 为无效行
    expect(findPrevValidIndex([], 0)).toBe(-1)
  })
})

// ── 2. toDailyDeltaValue ────────────────────────────────
describe('toDailyDeltaValue — 单日环比增量', () => {
  it("Δ_{i,t} = c'_{i,t} − c'_{i,prev}（k 随期变化，不约掉）", () => {
    expect(toDailyDeltaValue(upRow(), 'A', prevRow())).toBeCloseTo(10.2, 9)
    expect(toDailyDeltaValue(upRow(), 'B', prevRow())).toBeCloseTo(6.8, 9)
    // 直接用 toAlignedAmountValue 差分的等价形式
    expect(toDailyDeltaValue(upRow(), 'A', prevRow())).toBeCloseTo(
      (toAlignedAmountValue(upRow(), 'A') as number) -
        (toAlignedAmountValue(prevRow(), 'A') as number),
      9
    )
  })

  it('k 变化必须参与乘法：贡献不变仅 k 变 → Δ ≠ 0', () => {
    // 若 k 被约掉，Δ 应为 0；实测 ΔA = 12、ΔB = 8
    expect(toDailyDeltaValue(kJumpRow(), 'A', prevRow())).toBeCloseTo(12, 9)
    expect(toDailyDeltaValue(kJumpRow(), 'B', prevRow())).toBeCloseTo(8, 9)
  })

  it('下行日 Δ 为负', () => {
    expect(toDailyDeltaValue(downRow(), 'A', prevRow())).toBeCloseTo(-6, 9)
    expect(toDailyDeltaValue(downRow(), 'B', prevRow())).toBeCloseTo(-4, 9)
  })

  it('任一前提缺失 → null（k null / partContribs null / 部位缺失 / 前一行不可用）', () => {
    const p = prevRow()
    expect(toDailyDeltaValue(brokenRow(), 'A', p)).toBeNull() // 当期行无效
    expect(toDailyDeltaValue(p, 'A', brokenRow())).toBeNull() // 基准行无效
    expect(toDailyDeltaValue(p, '不存在的部位', p)).toBeNull()
    expect(toDailyDeltaValue(contribsRow({ partContribs: null }), 'A', p)).toBeNull()
    expect(toDailyDeltaValue(p, 'A', contribsRow({ partContribs: { B: 20 } }))).toBeNull()
    expect(toDailyDeltaValue(contribsRow({ k: null }), 'A', p)).toBeNull()
  })
})

// ── 3. deriveDailySummary ───────────────────────────────
describe('deriveDailySummary — 最新两有效行日环比 summary', () => {
  it("ΔV / Δc'_i / pct_i 与手算一致（A=60%、B=40%）", () => {
    const summary = deriveDailySummary(upDaySeries())

    expect(summary.valid).toBe(true)
    expect(summary.prevDate).toBe('2024-01-01')
    expect(summary.curDate).toBe('2024-01-03')
    expect(summary.prevSetPrice).toBe(60)
    expect(summary.curSetPrice).toBe(77)
    expect(summary.setDelta).toBeCloseTo(17, 9)

    expect(summary.parts).toHaveLength(2)
    // 按 |delta| 降序：A(10.2) 在前
    expect(summary.parts[0].part).toBe('A')
    expect(summary.parts[0].delta).toBeCloseTo(10.2, 9)
    expect(summary.parts[0].pct).toBeCloseTo(60, 9)
    expect(summary.parts[1].part).toBe('B')
    expect(summary.parts[1].delta).toBeCloseTo(6.8, 9)
    expect(summary.parts[1].pct).toBeCloseTo(40, 9)
  })

  it('尾部/前导含无效行时仍取「最新两个有效行」做差分', () => {
    const rows = [brokenRow(), prevRow(), brokenRow(), upRow(), brokenRow()]
    const summary = deriveDailySummary(rows)
    expect(summary.valid).toBe(true)
    expect(summary.prevDate).toBe('2024-01-01')
    expect(summary.curDate).toBe('2024-01-03')
    expect(summary.setDelta).toBeCloseTo(17, 9)
  })

  it('下行日：setDelta 为负，|delta| 降序仍成立', () => {
    const summary = deriveDailySummary([prevRow(), downRow()])
    expect(summary.valid).toBe(true)
    expect(summary.setDelta).toBeCloseTo(-10, 9)
    expect(summary.parts[0].part).toBe('A')
    expect(summary.parts[0].delta).toBeCloseTo(-6, 9)
    expect(summary.parts[0].pct).toBeCloseTo(60, 9)
    expect(summary.parts[1].part).toBe('B')
    expect(summary.parts[1].delta).toBeCloseTo(-4, 9)
    expect(summary.parts[1].pct).toBeCloseTo(40, 9)
  })

  it('Δ 合计 = setDelta（堆叠归因闭合）', () => {
    const summary = deriveDailySummary(upDaySeries())
    const deltaSum = summary.parts.reduce((acc, item) => acc + item.delta, 0)
    expect(deltaSum).toBeCloseTo(summary.setDelta as number, 6)
    expect(deltaSum).toBeCloseTo(17, 6)
  })

  it('ΣΔ≈0 时 pct 标 null，但保留 delta 绝对值', () => {
    const summary = deriveDailySummary([prevRow(), zeroSumRow()])
    expect(summary.valid).toBe(true)
    expect(summary.setDelta).toBeCloseTo(0, 9)
    expect(summary.parts).toHaveLength(2)
    expect(summary.parts[0].part).toBe('A')
    expect(summary.parts[0].delta).toBeCloseTo(12, 9)
    expect(summary.parts[0].pct).toBeNull()
    expect(summary.parts[1].part).toBe('B')
    expect(summary.parts[1].delta).toBeCloseTo(-12, 9)
    expect(summary.parts[1].pct).toBeNull()
  })

  it('有效行不足两个 → valid=false', () => {
    for (const rows of [
      [],
      [brokenRow(), brokenRow()],
      [prevRow()],
      [prevRow(), brokenRow()] // 仅一个有效行，无前一行可差
    ]) {
      const summary = deriveDailySummary(rows)
      expect(summary.valid).toBe(false)
      expect(summary.prevDate).toBeNull()
      expect(summary.curDate).toBeNull()
      expect(summary.prevSetPrice).toBeNull()
      expect(summary.curSetPrice).toBeNull()
      expect(summary.setDelta).toBeNull()
      expect(summary.parts).toEqual([])
    }
  })
})

// ── 4. buildContributionChartOption — series 结构 ───────
describe('buildContributionChartOption — series 结构', () => {
  interface SeriesLike {
    name: string
    type: string
    stack?: string
    data: (number | null)[]
    lineStyle?: { color?: string }
    itemStyle?: { color?: string }
    areaStyle?: { color?: string; opacity?: number }
  }

  it('gain 模式：柱为日环比；首行无前行 → null；t1 单根柱合计 = setPrice_t1 − setPrice_t0（±0.01）', () => {
    const rows = upDaySeries()
    const option = buildContributionChartOption({
      rows,
      viewMode: 'gain',
      partsMeta: toPartsMeta()
    }) as unknown as { series: SeriesLike[] }

    expect(option.series).toHaveLength(2)
    // 第一根柱：无前一个有效行 → 各部位均为 null（不画）
    option.series.forEach((s) => {
      expect(s.data[0]).toBeNull()
    })
    // 中间空日整行断点
    option.series.forEach((s) => {
      expect(s.data[1]).toBeNull()
    })
    // 最新有效日：逐部位 = toDailyDeltaValue；单根柱 Σ = 17 = 77 − 60
    expect(option.series[0].data[2]).toBeCloseTo(
      toDailyDeltaValue(upRow(), 'A', prevRow()) as number,
      9
    )
    expect(option.series[1].data[2]).toBeCloseTo(
      toDailyDeltaValue(upRow(), 'B', prevRow()) as number,
      9
    )
    const sumT1 = option.series.reduce((acc, s) => acc + (s.data[2] as number), 0)
    const expectedSetDelta = (rows[2].setPrice as number) - (rows[0].setPrice as number)
    expect(sumT1).toBeCloseTo(expectedSetDelta, 2)
    expect(sumT1).toBeCloseTo(17, 2)
  })

  it('gain 模式：series 顺序 = 配置权重降序（输入乱序仍降序），全部 bar + 同 stack、无 areaStyle', () => {
    const option = buildContributionChartOption({
      rows: upDaySeries(),
      viewMode: 'gain',
      partsMeta: toPartsMeta(true) // 输入乱序 [B, A]
    }) as unknown as { series: SeriesLike[] }

    // 权重 60 > 40 → 即使输入 [B, A]，series 仍按权重降序 [A, B]
    expect(option.series.map((s) => s.name)).toEqual(['A', 'B'])
    option.series.forEach((s) => {
      expect(s.type).toBe('bar')
      expect(s.stack).toBe('contribution-gain')
      expect(s.areaStyle).toBeUndefined()
    })
  })

  it('gain 模式：含负值日 → 单根柱合计 = 负的 setDelta，允许向下堆', () => {
    const rows = [prevRow(), downRow()]
    const option = buildContributionChartOption({
      rows,
      viewMode: 'gain',
      partsMeta: toPartsMeta()
    }) as unknown as { series: SeriesLike[] }

    expect(option.series[0].data[1]).toBeCloseTo(-6, 9)
    expect(option.series[1].data[1]).toBeCloseTo(-4, 9)
    const sumT1 = option.series.reduce((acc, s) => acc + (s.data[1] as number), 0)
    const expectedSetDelta = (rows[1].setPrice as number) - (rows[0].setPrice as number)
    expect(sumT1).toBeCloseTo(expectedSetDelta, 2)
    expect(sumT1).toBeCloseTo(-10, 2)
  })

  it('gain 模式：配色按 CHART_COLORS 同序，Y 轴自适应允许负值且以函数形式强制含 0', () => {
    const upOnly = buildContributionChartOption({
      rows: upDaySeries(),
      viewMode: 'gain',
      partsMeta: toPartsMeta()
    }) as unknown as {
      series: SeriesLike[]
      yAxis: {
        min?: (v: { min: number; max: number }) => number
        max?: (v: { min: number; max: number }) => number
        scale?: boolean
        name?: string
      }
      xAxis: { boundaryGap?: boolean }
      legend: { data: string[] }
    }

    // 柱状用 itemStyle.color，按 CHART_COLORS 同序取色
    upOnly.series.forEach((s, i) => {
      expect(s.itemStyle?.color).toBe(CHART_COLORS[i % CHART_COLORS.length])
      expect(s.areaStyle).toBeUndefined()
    })
    // 允许负值：scale 自适应；min/max 用函数形式（由 ECharts 传入自适应区间）
    expect(typeof upOnly.yAxis.min).toBe('function')
    expect(typeof upOnly.yAxis.max).toBe('function')
    expect(upOnly.yAxis.scale).toBe(true)
    expect(upOnly.yAxis.name).toContain('日环比')
    // 柱状留柱宽：boundaryGap = true
    expect(upOnly.xAxis.boundaryGap).toBe(true)
    // legend 只列部位，不叠加件套折线
    expect(upOnly.legend.data).toEqual(['A', 'B'])
    expect(upOnly.legend.data).not.toContain(SET_PRICE_SERIES_NAME)
  })

  it('gain 模式：y 轴强制包含 0 —— 全负区间上界取 0、全正区间下界取 0、跨零原样', () => {
    const option = buildContributionChartOption({
      rows: upDaySeries(),
      viewMode: 'gain',
      partsMeta: toPartsMeta()
    }) as unknown as {
      yAxis: {
        min: (v: { min: number; max: number }) => number
        max: (v: { min: number; max: number }) => number
      }
    }
    const { min, max } = option.yAxis

    // 全负（连续下跌日）：下界原样 -5，上界被强制抬到 0（否则柱子从 0 往下画会被裁）
    expect(min({ min: -5, max: -1 })).toBe(-5)
    expect(max({ min: -5, max: -1 })).toBe(0)
    // 全正（连续上涨日）：下界被强制压到 0，上界原样 8
    expect(min({ min: 2, max: 8 })).toBe(0)
    expect(max({ min: 2, max: 8 })).toBe(8)
    // 跨零：原样不动
    expect(min({ min: -3, max: 4 })).toBe(-3)
    expect(max({ min: -3, max: 4 })).toBe(4)

    // 恒等式：任意数据区间下轴范围必含 0（bar+stack 的 0 基线恒成立）
    const ranges = [
      { min: -5, max: -1 },
      { min: 2, max: 8 },
      { min: -3, max: 4 },
      { min: 0, max: 0 }
    ]
    ranges.forEach((range) => {
      expect(min(range)).toBeLessThanOrEqual(0)
      expect(max(range)).toBeGreaterThanOrEqual(0)
    })
  })

  it('amount 模式：最后一根为件套成品价折线，前面部位 series 用 toAlignedAmountValue', () => {
    const row = prevRow()
    const option = buildContributionChartOption({
      rows: [row],
      viewMode: 'amount',
      partsMeta: toPartsMeta()
    }) as unknown as { series: SeriesLike[] }

    const names = option.series.map((s) => s.name)
    expect(names[names.length - 1]).toBe(SET_PRICE_SERIES_NAME)
    // 部位 series 在 set 折线之前，全部为金额模式堆叠
    option.series.slice(0, -1).forEach((s) => {
      expect(s.stack).toBe('contribution-amount')
      expect(s.type).toBe('line')
      expect(s.data[0]).toBeCloseTo(toAlignedAmountValue(row, s.name) as number, 9)
    })
    // set 折线不参与堆叠，值 = setPrice
    const setLine = option.series[option.series.length - 1]
    expect(setLine.stack).toBeUndefined()
    expect(setLine.data[0]).toBe(row.setPrice)
  })

  it('sortPartsByWeightDesc 稳定降序', () => {
    const sorted = sortPartsByWeightDesc(toPartsMeta(true))
    expect(sorted.map((m) => m.part)).toEqual(['A', 'B'])
  })

  it('空态：rows 为空 / gain 档有效行不足两个 → 返回空对象 {}', () => {
    expect(
      buildContributionChartOption({ rows: [], viewMode: 'gain', partsMeta: toPartsMeta() })
    ).toEqual({})
    expect(
      buildContributionChartOption({
        rows: [brokenRow()],
        viewMode: 'gain',
        partsMeta: toPartsMeta()
      })
    ).toEqual({})
    expect(
      buildContributionChartOption({
        rows: [prevRow(), brokenRow()], // 仅一个有效行
        viewMode: 'gain',
        partsMeta: toPartsMeta()
      })
    ).toEqual({})
  })
})

// ── 5. 纯派生 ───────────────────────────────────────────
describe('buildContributionChartOption — 纯函数性', () => {
  function stripFunctions<T>(value: T): unknown {
    if (typeof value === 'function') return '__function__'
    if (Array.isArray(value)) return value.map((item) => stripFunctions(item))
    if (value && typeof value === 'object') {
      const out: Record<string, unknown> = {}
      Object.keys(value as Record<string, unknown>).forEach((key) => {
        out[key] = stripFunctions((value as Record<string, unknown>)[key])
      })
      return out
    }
    return value
  }

  it('同输入两次构建结果深度相等（仅函数闭包身份不同，结构完全一致）', () => {
    const inputs = {
      rows: [prevRow(), brokenRow(), upRow()],
      viewMode: 'gain' as ContributionViewMode,
      partsMeta: toPartsMeta(true)
    }

    const a = buildContributionChartOption(inputs)
    const b = buildContributionChartOption(inputs)

    expect(a).not.toBe(b) // 每次返回新对象，非共享引用
    expect(stripFunctions(a)).toEqual(stripFunctions(b))
  })
})

// ── 6. sortTooltipSeriesForDisplay ───────────────────────
describe('sortTooltipSeriesForDisplay — tooltip 行按当日贡献值降序', () => {
  function tp(seriesName: string, value: number | null | undefined) {
    return { seriesName, value }
  }

  it('正负混合按数值降序：+3.2、+0.5、-0.7 → 该顺序（负贡献靠后）', () => {
    const sorted = sortTooltipSeriesForDisplay([
      tp('部位B', -0.7),
      tp('部位A', 3.2),
      tp('部位C', 0.5)
    ])
    expect(sorted.map((r) => [r.seriesName, r.value])).toEqual([
      ['部位A', 3.2],
      ['部位C', 0.5],
      ['部位B', -0.7]
    ])
  })

  it('全为负（整体下跌）时数值降序 = 跌幅最小者在前', () => {
    const sorted = sortTooltipSeriesForDisplay([
      tp('部位C', -2.2),
      tp('部位A', -0.3),
      tp('部位B', -5)
    ])
    expect(sorted.map((r) => r.seriesName)).toEqual(['部位A', '部位C', '部位B'])
  })

  it('件套成品价行恒排最后，不参与部位数值排序（值最大也置尾）', () => {
    const sorted = sortTooltipSeriesForDisplay([
      tp('部位B', 2.2),
      tp(SET_PRICE_SERIES_NAME, 85),
      tp('部位C', 6.6),
      tp('部位A', 10.1)
    ])
    expect(sorted.map((r) => r.seriesName)).toEqual([
      '部位A',
      '部位C',
      '部位B',
      SET_PRICE_SERIES_NAME
    ])
    expect(sorted[sorted.length - 1].value).toBe(85)
  })

  it('null / undefined / 非有限值行被剔除，不干扰排序（空输入 → 空列表）', () => {
    const sorted = sortTooltipSeriesForDisplay([
      tp('部位A', null),
      tp('部位C', Number.NaN),
      tp('部位B', 4),
      tp('部位D', undefined),
      tp('部位E', 1)
    ])
    expect(sorted.map((r) => r.seriesName)).toEqual(['部位B', '部位E'])
    expect(sortTooltipSeriesForDisplay([])).toEqual([])
    expect(sortTooltipSeriesForDisplay([tp('部位A', null)])).toEqual([])
  })

  it('formatter 接线：渲染出的 tooltip HTML 部位行按数值降序、件套成品价行末尾', () => {
    const option = buildContributionChartOption({
      rows: [prevRow()],
      viewMode: 'amount',
      partsMeta: toPartsMeta()
    }) as unknown as { tooltip: { formatter: (params: unknown) => string } }
    // 故意乱序注入：件套成品价先到（值最大 60），实际展示须 A(36) → B(24) → 件套成品价
    const html = option.tooltip.formatter([
      {
        axisValue: '2024-01-01',
        dataIndex: 0,
        marker: 'm-set',
        seriesName: SET_PRICE_SERIES_NAME,
        value: 60
      },
      { axisValue: '2024-01-01', dataIndex: 0, marker: 'm-B', seriesName: 'B', value: 24 },
      { axisValue: '2024-01-01', dataIndex: 0, marker: 'm-A', seriesName: 'A', value: 36 }
    ])
    const idxA = html.indexOf('A:')
    const idxB = html.indexOf('B:')
    const idxSet = html.indexOf(`${SET_PRICE_SERIES_NAME}:`)
    expect(idxA).toBeGreaterThan(-1)
    expect(idxB).toBeGreaterThan(-1)
    expect(idxSet).toBeGreaterThan(-1)
    expect(idxA).toBeLessThan(idxB)
    expect(idxB).toBeLessThan(idxSet)
  })
})
