/**
 * useFactorFormatters — 纯函数行为测试（Q-P1.2 关键 composable 行为覆盖）
 *
 * 这些函数都是「无状态、无 API 依赖」的纯转换/计算层（模块顶部注释声明），
 * 此前零行为测试。本文件锁死其契约，防止后续重构回归：
 *   - computeFactorQualityScore：因子质量评分公式（0-100）+ 边界；
 *   - getGradeFromScore / getGradeColorClass：评分→评级→颜色；
 *   - mergeSymbolOptions：去重 / 去空白 / 大写 / 过滤空串；
 *   - formatNum：非数字 → '--'，数字 → toLocaleString；
 *   - updateFactorStats / buildABTable / buildMultiFactorICRows：结构化统计 → 表格行。
 */
import { describe, it, expect } from 'vitest'
import {
  computeFactorQualityScore,
  getGradeFromScore,
  getGradeColorClass,
  mergeSymbolOptions,
  formatNum,
  updateFactorStats,
  buildABTable,
  buildMultiFactorICRows
} from '../useFactorFormatters'

describe('computeFactorQualityScore（因子质量评分 0-100）', () => {
  it('全零输入 → 仅换手项给满 10 分', () => {
    expect(computeFactorQualityScore({ icMean: 0, icir: 0, icWinRate: 0, turnover: 0 })).toBe(10)
  })

  it('最强因子 → 100', () => {
    const score = computeFactorQualityScore({
      icMean: 0.1,
      icir: 2,
      icWinRate: 1,
      turnover: 0
    })
    expect(score).toBe(100)
  })

  it('中等因子 → 分段累加（20+15+10+5=50）', () => {
    const score = computeFactorQualityScore({
      icMean: 0.05,
      icir: 1,
      icWinRate: 0.75,
      turnover: 0.5
    })
    expect(score).toBe(50)
  })

  it('负 IC / ICIR 取绝对值后同样计分', () => {
    // |icir|=1 → 20，|icMean|=0.05 → 15，胜率 0 → 0，turnover 0 → 10 = 45
    const score = computeFactorQualityScore({
      icMean: -0.05,
      icir: -1,
      icWinRate: 0,
      turnover: 0
    })
    expect(score).toBe(45)
  })

  it('换手率拉满 → 换手项为 0', () => {
    const score = computeFactorQualityScore({
      icMean: 0.1,
      icir: 2,
      icWinRate: 1,
      turnover: 1
    })
    expect(score).toBe(90)
  })
})

describe('getGradeFromScore（评分→评级）', () => {
  it('边界：75=A, 55=B, 35=C, 34=D', () => {
    expect(getGradeFromScore(75)).toBe('A')
    expect(getGradeFromScore(74)).toBe('B')
    expect(getGradeFromScore(55)).toBe('B')
    expect(getGradeFromScore(54)).toBe('C')
    expect(getGradeFromScore(35)).toBe('C')
    expect(getGradeFromScore(34)).toBe('D')
    expect(getGradeFromScore(0)).toBe('D')
  })
})

describe('getGradeColorClass（评级→颜色类）', () => {
  it('A/B/C/默认 各映射正确', () => {
    expect(getGradeColorClass('A')).toBe('text-green-500')
    expect(getGradeColorClass('B')).toBe('text-blue-500')
    expect(getGradeColorClass('C')).toBe('text-yellow-500')
    expect(getGradeColorClass('D')).toBe('text-red-500')
    expect(getGradeColorClass('X')).toBe('text-red-500')
  })
})

describe('mergeSymbolOptions（标的去重/规范化）', () => {
  it('去空白 / 大写 / 去重 / 过滤空串', () => {
    const result = mergeSymbolOptions([' aa', 'AA', 'bb', '', 'BB'])
    expect(result).toEqual([
      { label: 'AA', value: 'AA' },
      { label: 'BB', value: 'BB' }
    ])
  })

  it('空数组 → 空数组', () => {
    expect(mergeSymbolOptions([])).toEqual([])
  })
})

describe('formatNum（数字格式化）', () => {
  it('非数字 → "--"', () => {
    expect(formatNum(undefined)).toBe('--')
    expect(formatNum('not-a-number')).toBe('--')
    expect(formatNum(null)).toBe('--')
  })

  it('数字 → toLocaleString', () => {
    expect(formatNum(1234)).toBe('1,234')
    expect(formatNum(0)).toBe('0')
  })
})

describe('updateFactorStats（结构化统计→表格行）', () => {
  it('undefined → 空数组', () => {
    expect(updateFactorStats(undefined)).toEqual([])
  })

  it('完整统计 → 8 行，缺失字段用 "--"', () => {
    const rows = updateFactorStats({
      count: 100,
      mean: 0.0123,
      std: 0.05,
      min: -0.2,
      q25: -0.05,
      q50: 0.01,
      q75: 0.07,
      max: 0.3
    })
    expect(rows).toHaveLength(8)
    expect(rows[0]).toEqual({ name: '计数', value: '100' })
    expect(rows[1]).toEqual({ name: '均值', value: '0.0123' })
    expect(rows[7]).toEqual({ name: '最大值', value: '0.3000' })
  })
})

describe('buildABTable（Alpha/Beta 表）', () => {
  it('undefined → 空数组', () => {
    expect(buildABTable(undefined)).toEqual([])
  })

  it('每个 period 生成一行，缺失项用 0 兜底', () => {
    const rows = buildABTable({
      '1D': { alpha: 0.5, beta: 1.2, alpha_t_stat: 2.1, r_squared: 0.85 },
      '5D': {}
    })
    expect(rows).toHaveLength(2)
    expect(rows[0]).toEqual({
      period: '1D',
      alpha: '0.50',
      beta: '1.200',
      tstat: '2.10',
      r2: '0.850'
    })
    // 缺失项兜底为 0
    expect(rows[1].alpha).toBe('0.00')
    expect(rows[1].beta).toBe('0.000')
  })
})

describe('buildMultiFactorICRows（多因子 IC 行）', () => {
  it('嵌套结构展平为行', () => {
    const rows = buildMultiFactorICRows({
      MOM: { '1D': { mean: 0.02, ir: 0.6, positive_rate: 0.7, n_obs: 120 } }
    })
    expect(rows).toHaveLength(1)
    expect(rows[0]).toEqual({
      factor: 'MOM',
      period: '1D',
      mean: 0.02,
      ir: 0.6,
      positive_rate: 0.7,
      n_obs: 120
    })
  })

  it('空结构 → 空数组', () => {
    expect(buildMultiFactorICRows({})).toEqual([])
  })
})
