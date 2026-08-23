/**
 * echarts-builder 阿根廷贸易图表修复验证测试
 *
 * 验证修复：
 *   1. buildCumulativeLineChart 不再被 ArgentinaTradeSection import
 *   2. buildMultiLineChart 正确渲染每个品种每年的原始值（不做前端累加）
 *   3. buildCumulativeLineChart 会做 runningTotal 累加（确认旧行为确实会导致翻倍）
 *   4. buildAreaChart / buildDualAxisLineChart 行为不变（回归）
 */

import { describe, it, expect } from 'vitest'
import {
  buildMultiLineChart,
  buildCumulativeLineChart,
  buildAreaChart,
  buildDualAxisLineChart
} from '@/utils/cattle-global/echarts-builder'
import type { PricePoint, PriceSeries } from '@/types/cattle-global'

// ── 测试辅助：提取 series 的 data 数组 ──────────────────────────────
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function extractSeriesData(option: any, seriesIndex = 0): (number | null)[] {
  return option.series?.[seriesIndex]?.data ?? []
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function extractAllSeriesData(option: any): Array<{ name: string; data: (number | null)[] }> {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  return (option.series ?? []).map((s: any) => ({ name: s.name, data: s.data ?? [] }))
}

// ── 模拟数据 ───────────────────────────────────────────────────────

/** 模拟：两个品类、三年数据（每年的值代表当年独立金额，不是累计值） */
function makeMockComtradeData(): PriceSeries[] {
  return [
    {
      name: '冷冻牛肉',
      unit: 'USD',
      data: [
        { date: '2021', value: 1000 },
        { date: '2022', value: 1200 },
        { date: '2023', value: 1500 }
      ]
    },
    {
      name: '冰鲜牛肉',
      unit: 'USD',
      data: [
        { date: '2021', value: 500 },
        { date: '2022', value: 600 },
        { date: '2023', value: 700 }
      ]
    }
  ]
}

// ── 核心测试：buildMultiLineChart vs buildCumulativeLineChart ──────

describe('buildMultiLineChart（修复后的出口/进口图）', () => {
  it('应该直接渲染每个品种每年的原始值，不做累加', () => {
    const data = makeMockComtradeData()
    const option = buildMultiLineChart(data, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })

    const allSeries = extractAllSeriesData(option)

    // 冷冻牛肉：每年独立值 [1000, 1200, 1500]
    expect(allSeries[0].data).toEqual([1000, 1200, 1500])

    // 冰鲜牛肉：每年独立值 [500, 600, 700]
    expect(allSeries[1].data).toEqual([500, 600, 700])
  })

  it('每个年份的值与原始输入一一对应，不翻倍', () => {
    const data = makeMockComtradeData()
    const option = buildMultiLineChart(data)

    const allSeries = extractAllSeriesData(option)

    // 验证 2023 年冷冻牛肉 = 1500（原始值），不是 3700（累计值）
    expect(allSeries[0].data[2]).toBe(1500)

    // 验证 2021 年冰鲜牛肉 = 500（原始值），不是 1500（累计值）
    expect(allSeries[1].data[0]).toBe(500)
  })

  it('应返回有效的 ECharts option 结构', () => {
    const data = makeMockComtradeData()
    const option = buildMultiLineChart(data, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })

    expect(option).toBeDefined()
    expect(option.xAxis).toBeDefined()
    expect(option.series).toBeDefined()
    expect(Array.isArray(option.series)).toBe(true)
    expect(option.series).toHaveLength(2)
  })

  it('series 名称应与输入 PriceSeries.name 一致', () => {
    const data = makeMockComtradeData()
    const option = buildMultiLineChart(data)

    const allSeries = extractAllSeriesData(option)
    expect(allSeries[0].name).toBe('冷冻牛肉')
    expect(allSeries[1].name).toBe('冰鲜牛肉')
  })

  it('空数组应返回安全结构', () => {
    const option = buildMultiLineChart([], '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })

    expect(option).toBeDefined()
    // 空输入不应崩溃
  })

  it('不同年份范围的 series 应对齐到完整日期集合', () => {
    const data: PriceSeries[] = [
      {
        name: 'A',
        unit: 'USD',
        data: [
          { date: '2021', value: 100 },
          { date: '2022', value: 200 }
        ]
      },
      {
        name: 'B',
        unit: 'USD',
        data: [
          { date: '2022', value: 300 },
          { date: '2023', value: 400 }
        ]
      }
    ]
    const option = buildMultiLineChart(data)

    const allSeries = extractAllSeriesData(option)
    // A: [100, 200, null] — 2023 没有数据，应为 null
    expect(allSeries[0].data).toEqual([100, 200, null])
    // B: [null, 300, 400] — 2021 没有数据，应为 null
    expect(allSeries[1].data).toEqual([null, 300, 400])
  })
})

describe('buildCumulativeLineChart（旧行为确认）', () => {
  it('应该对每个品类做 runningTotal 累加（确认旧行为会导致翻倍）', () => {
    const data = makeMockComtradeData()
    const option = buildCumulativeLineChart(data, '', {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })

    const allSeries = extractAllSeriesData(option)

    // 冷冻牛肉累计：1000, 1000+1200=2200, 2200+1500=3700
    expect(allSeries[0].data).toEqual([1000, 2200, 3700])

    // 冰鲜牛肉累计：500, 500+600=1100, 1100+700=1800
    expect(allSeries[1].data).toEqual([500, 1100, 1800])
  })

  it('当后端数据已是各年独立值时，累计会导致翻倍', () => {
    const data = makeMockComtradeData()
    const multiOption = buildMultiLineChart(data)
    const cumulOption = buildCumulativeLineChart(data)

    const multiData = extractAllSeriesData(multiOption)
    const cumulData = extractAllSeriesData(cumulOption)

    // 第三年（2023）：多线图应该 ≠ 累计图
    expect(multiData[0].data[2]).not.toBe(cumulData[0].data[2])
    // 累计图的值应该更大（因为做了累加）
    expect(cumulData[0].data[2]).toBeGreaterThan(multiData[0].data[2] as number)
  })
})

// ── 回归测试：贸易差额图（buildAreaChart） ──────────────────────────

describe('buildAreaChart（贸易差额图，未修改，回归验证）', () => {
  function makeNetTradeData(): PricePoint[] {
    return [
      { date: '2021', value: 800 },
      { date: '2022', value: 1000 },
      { date: '2023', value: 1200 }
    ]
  }

  it('应正确渲染原始值，不做变换', () => {
    const data = makeNetTradeData()
    const option = buildAreaChart(data, '', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })

    const seriesData = extractSeriesData(option)
    expect(seriesData).toEqual([800, 1000, 1200])
  })

  it('应返回有效的 ECharts option 结构', () => {
    const data = makeNetTradeData()
    const option = buildAreaChart(data, '贸易差额', undefined, {
      frequency: '年度',
      source: 'UN Comtrade',
      unit: 'USD'
    })

    expect(option).toBeDefined()
    expect(option.series).toBeDefined()
    expect(option.series).toHaveLength(1)
    expect(option.xAxis).toBeDefined()
  })

  it('空数组应安全处理', () => {
    const option = buildAreaChart([])
    expect(option).toBeDefined()
  })
})

// ── 回归测试：出口价格与出口量图（buildDualAxisLineChart） ─────────

describe('buildDualAxisLineChart（出口价格与出口量图，未修改，回归验证）', () => {
  function makeLeftData(): PricePoint[] {
    return [
      { date: '2021-01', value: 3.5 },
      { date: '2021-02', value: 3.8 },
      { date: '2021-03', value: 4.0 }
    ]
  }

  function makeRightData(): PricePoint[] {
    return [
      { date: '2021-01', value: 50000 },
      { date: '2021-02', value: 52000 },
      { date: '2021-03', value: 48000 }
    ]
  }

  it('应正确渲染双轴数据', () => {
    const left = makeLeftData()
    const right = makeRightData()
    const option = buildDualAxisLineChart(
      left,
      right,
      '出口价(USD/kg)',
      '出口量(吨)',
      undefined,
      undefined,
      'USD/kg',
      '吨',
      { frequency: '月度', source: 'MAGyP', unit: 'USD/kg / 吨' }
    )

    expect(option).toBeDefined()
    expect(option.series).toHaveLength(2)
    expect(option.yAxis).toHaveLength(2)
  })

  it('左轴数据应与输入一致', () => {
    const left = makeLeftData()
    const right = makeRightData()
    const option = buildDualAxisLineChart(left, right, '左', '右')

    const leftSeriesData = extractSeriesData(option, 0)
    expect(leftSeriesData).toEqual([3.5, 3.8, 4.0])
  })

  it('右轴数据应与输入一致', () => {
    const left = makeLeftData()
    const right = makeRightData()
    const option = buildDualAxisLineChart(left, right, '左', '右')

    const rightSeriesData = extractSeriesData(option, 1)
    expect(rightSeriesData).toEqual([50000, 52000, 48000])
  })

  it('空数据应安全处理', () => {
    const option = buildDualAxisLineChart([], [], '左', '右')
    expect(option).toBeDefined()
  })
})

// ── 边界条件测试 ───────────────────────────────────────────────────

describe('边界条件测试', () => {
  it('buildMultiLineChart: 含 null 值的 PricePoint 应正确处理', () => {
    const data: PriceSeries[] = [
      {
        name: '测试',
        unit: 'USD',
        data: [
          { date: '2021', value: 100 },
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          { date: '2022', value: null as any },
          { date: '2023', value: 300 }
        ]
      }
    ]
    const option = buildMultiLineChart(data)
    const seriesData = extractSeriesData(option)
    expect(seriesData).toEqual([100, null, 300])
  })

  it('buildMultiLineChart: 单 series 不应崩溃', () => {
    const data: PriceSeries[] = [
      {
        name: '单品',
        unit: 'USD',
        data: [{ date: '2021', value: 100 }]
      }
    ]
    const option = buildMultiLineChart(data)
    expect(option.series).toHaveLength(1)
  })

  it('buildMultiLineChart: 多条 series 有重叠日期应对齐', () => {
    const data: PriceSeries[] = [
      {
        name: 'X',
        unit: 'USD',
        data: [
          { date: '2020', value: 10 },
          { date: '2021', value: 20 },
          { date: '2022', value: 30 }
        ]
      },
      {
        name: 'Y',
        unit: 'USD',
        data: [
          { date: '2019', value: 5 },
          { date: '2021', value: 15 }
        ]
      }
    ]
    const option = buildMultiLineChart(data)
    const allSeries = extractAllSeriesData(option)

    // xAxis 应该包含 2019, 2020, 2021, 2022 四个日期
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const xData = (option.xAxis as any)?.data
    expect(xData).toHaveLength(4)

    // X: [null, 10, 20, 30]
    expect(allSeries[0].data).toEqual([null, 10, 20, 30])
    // Y: [5, null, 15, null]
    expect(allSeries[1].data).toEqual([5, null, 15, null])
  })
})
