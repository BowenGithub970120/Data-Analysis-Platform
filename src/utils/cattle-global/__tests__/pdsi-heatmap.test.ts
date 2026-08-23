/**
 * QA 回归验证：pdsi-heatmap.ts（PDSI 热力图公共配置）
 *
 * 验证目标（对照 PRD/设计）：
 *   1. 15 州 × 24 个月模拟数据 → 返回非 null，series[0].data 长度 = 州数×12
 *   2. 矩阵均值计算：同州同月多年度取均值（给每个州每月相同值 → 均值=该值）
 *   3. 空数组 → 返回 null
 *   4. tooltip / visualMap 关键配置存在（min:-6 max:6, 9 级色阶）
 *   5. tooltip formatter 严重度分级 + 州/月名称映射正确
 */
import { describe, it, expect } from 'vitest'
import {
  buildPdsiHeatmapOption,
  PDSI_MONTH_LABELS,
  PDSI_HEATMAP_COLORS,
  type PdsiHeatmapPoint
} from '../pdsi-heatmap'

/** 15 个美国养牛州（按字母序即为 states 排序结果） */
const STATES = [
  'AR',
  'CO',
  'FL',
  'IA',
  'KS',
  'KY',
  'MO',
  'MT',
  'ND',
  'NE',
  'OK',
  'SD',
  'TN',
  'TX',
  'WY'
]

/** 构造 15 州 × 24 个月（2 年）数据；同州同月两年值相同 → 均值=该值 */
function buildMockPoints(): PdsiHeatmapPoint[] {
  const points: PdsiHeatmapPoint[] = []
  for (const state of STATES) {
    for (let year = 0; year < 2; year++) {
      for (let month = 1; month <= 12; month++) {
        // 给每个州每月一个可辨识的固定值：state 索引偏移 + 月份
        const value = STATES.indexOf(state) * 0.5 + month / 10 - 3
        points.push({ state, month, value })
      }
    }
  }
  return points
}

describe('buildPdsiHeatmapOption — 矩阵构建', () => {
  it('15 州 × 24 个月数据 → 非 null，series data 长度 = 州数×12', () => {
    const points = buildMockPoints()
    const option = buildPdsiHeatmapOption(points)
    expect(option).not.toBeNull()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const series = (option as any).series[0]
    expect(series.type).toBe('heatmap')
    expect(series.data).toHaveLength(STATES.length * 12) // 180
  })

  it('同州同月多年度数据取均值（均值=该值）', () => {
    const points = buildMockPoints()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(points) as any
    const data = option.series[0].data as number[][]

    // 对每个州×月，验证矩阵值与输入均值一致
    for (let si = 0; si < STATES.length; si++) {
      for (let mi = 0; mi < 12; mi++) {
        const cell = data.find((d) => d[0] === mi && d[1] === si)!
        const expected = STATES.indexOf(STATES[si]) * 0.5 + (mi + 1) / 10 - 3
        expect(cell[2]).toBeCloseTo(expected, 6)
      }
    }
  })

  it('缺失月份填 0（单州单月数据 → 其余 11 个月为 0）', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption([{ state: 'TX', month: 3, value: 2.5 }]) as any
    const data = option.series[0].data as number[][]
    expect(data).toHaveLength(12)
    const mar = data.find((d) => d[1] === 0 && d[0] === 2)!
    expect(mar[2]).toBe(2.5)
    const jan = data.find((d) => d[1] === 0 && d[0] === 0)!
    expect(jan[2]).toBe(0)
  })

  it('州按字母排序，y 轴数据与 states 一致', () => {
    const points = buildMockPoints()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(points) as any
    expect(option.yAxis.data).toEqual([...STATES].sort())
  })
})

describe('buildPdsiHeatmapOption — 边界', () => {
  it('空数组 → 返回 null', () => {
    expect(buildPdsiHeatmapOption([])).toBeNull()
  })

  it('null/undefined 输入 → 返回 null', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(buildPdsiHeatmapOption(null as any)).toBeNull()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(buildPdsiHeatmapOption(undefined as any)).toBeNull()
  })
})

describe('buildPdsiHeatmapOption — 关键配置', () => {
  it('tooltip 存在且 position=top', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(buildMockPoints()) as any
    expect(option.tooltip).toBeTruthy()
    expect(option.tooltip.position).toBe('top')
    expect(typeof option.tooltip.formatter).toBe('function')
  })

  it('visualMap min:-6 max:6，9 级色阶', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(buildMockPoints()) as any
    expect(option.visualMap.min).toBe(-6)
    expect(option.visualMap.max).toBe(6)
    expect(option.visualMap.inRange.color).toHaveLength(9)
    expect(option.visualMap.inRange.color).toEqual(PDSI_HEATMAP_COLORS)
  })

  it('x 轴 12 个月标签', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(buildMockPoints()) as any
    expect(option.xAxis.data).toEqual(PDSI_MONTH_LABELS)
  })
})

describe('buildPdsiHeatmapOption — tooltip formatter（设计正确性）', () => {
  /** 调用 formatter 模拟 ECharts hover 回调 */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function callFormatter(option: any, cell: number[]): string {
    return option.tooltip.formatter({ data: cell })
  }

  it('严重度分级：极端干旱(≤-4) / 极端湿润(≥+4) / 正常(0)', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(buildMockPoints()) as any
    expect(callFormatter(option, [0, 0, -5])).toContain('极端干旱')
    expect(callFormatter(option, [0, 0, 5])).toContain('极端湿润')
    expect(callFormatter(option, [0, 0, 0])).toContain('正常')
    expect(callFormatter(option, [0, 0, -2.5])).toContain('中度干旱')
    expect(callFormatter(option, [0, 0, 3.5])).toContain('严重湿润')
  })

  it('州名/月份映射正确：data=[monthIdx, stateIdx, value] → 应显示 states[stateIdx] · PDSI_MONTH_LABELS[monthIdx]', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(buildMockPoints()) as any
    // 单元格：第 3 个月（index 2）× 州 index 5 → 应显示 states[5]='KY' · '3月'
    const out = callFormatter(option, [2, 5, -1.5])
    expect(out).toContain('KY')
    expect(out).toContain('3月')
    // 单元格：第 12 个月（index 11）× 州 index 13（TX）→ 应显示 'TX' · '12月'
    const out2 = callFormatter(option, [11, 13, 1.5])
    expect(out2).toContain('TX')
    expect(out2).toContain('12月')
  })

  it('所有州 index 的月份标签均不应为 undefined（15 州场景：stateIdx 0-14）', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = buildPdsiHeatmapOption(buildMockPoints()) as any
    // 遍历所有 state index (0..14) × month index 0，检查 formatter 输出无 undefined
    for (let si = 0; si < STATES.length; si++) {
      const out = callFormatter(option, [0, si, 0])
      expect(out).not.toContain('undefined')
    }
  })
})
