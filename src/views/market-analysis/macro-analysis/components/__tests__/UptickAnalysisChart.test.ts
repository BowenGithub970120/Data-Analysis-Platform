/**
 * 进口牛肉「每日涨跌统计」核心聚合单元测试
 *
 * 验证：
 * 1. aggregateDailyAverage：按 (factoryCode, date) 分组求日均价（元/公斤，不前向填充）
 * 2. computeDailyUpticks（prevAvailable）：逐厂号逐日 diff，对照日 = 上一有价日
 *    - up / down / flat 计数正确
 *    - 缺口日（当日无价）该厂号不参与；对照日缺失（厂号首日）不计入
 *    - 最大涨/跌厂号、金额、涨跌幅% 正确
 * 3. 缺口日不计入 totalCount（prevDay 下与 prevAvailable 行为对比）
 */
import { describe, it, expect } from 'vitest'
import { aggregateDailyAverage, computeDailyUpticks } from '../../composables/useUptickAnalysis'
import type { MergedRecord } from '../../composables/beef/merged-record'

// ── 测试数据工厂 ────────────────────────────────────────
function makeRecord(
  factoryCode: string,
  date: string,
  price: number,
  overrides: Partial<MergedRecord> = {}
): MergedRecord {
  return {
    dataSource: '必孚数据',
    origin: '巴西',
    supplyType: '现货',
    feedingMode: '草饲',
    part: '牛前八件套',
    factoryCode,
    price,
    date,
    ...overrides
  }
}

// 厂号 A/B/C 在 01-01~01-05（01-04 为缺口）的每日价格（原始元/吨级）
const SAMPLE: MergedRecord[] = [
  // 厂号 A
  makeRecord('A', '2024-01-01', 50000),
  makeRecord('A', '2024-01-02', 51000), // +1.00（对照 01-01）
  makeRecord('A', '2024-01-03', 50500), // -0.50（对照 01-02）
  makeRecord('A', '2024-01-05', 52000), // +1.50（对照 01-03，跨缺口）
  // 厂号 B
  makeRecord('B', '2024-01-01', 40000),
  makeRecord('B', '2024-01-02', 39000), // -1.00（对照 01-01）
  makeRecord('B', '2024-01-03', 39000), // 0.00 平（对照 01-02）
  makeRecord('B', '2024-01-05', 38000), // -1.00（对照 01-03，跨缺口）
  // 厂号 C（无 01-01，首日均价日=01-02）
  makeRecord('C', '2024-01-02', 60000),
  makeRecord('C', '2024-01-03', 61000), // +1.00（对照 01-02）
  makeRecord('C', '2024-01-05', 61000) // 0.00 平（对照 01-03，跨缺口）
]

describe('aggregateDailyAverage', () => {
  it('按 (factoryCode, date) 求日均价，元/公斤（price/1000）', () => {
    const result = aggregateDailyAverage(SAMPLE)
    // A 01-01: 50000/1000 = 50.00
    const a0101 = result.find((r) => r.factoryCode === 'A' && r.date === '2024-01-01')
    expect(a0101?.avgPrice).toBe(50.0)
    // C 01-03: 61000/1000 = 61.00
    const c0103 = result.find((r) => r.factoryCode === 'C' && r.date === '2024-01-03')
    expect(c0103?.avgPrice).toBe(61.0)
  })

  it('同一 (factoryCode, date) 多条记录求均值', () => {
    const records: MergedRecord[] = [
      makeRecord('A', '2024-02-01', 50000),
      makeRecord('A', '2024-02-01', 51000)
    ]
    const result = aggregateDailyAverage(records)
    expect(result).toHaveLength(1)
    expect(result[0].avgPrice).toBe(50.5) // (50000+51000)/2/1000
  })

  it('不做前向填充：缺口日不补值', () => {
    const result = aggregateDailyAverage(SAMPLE)
    // 不存在 01-04 的均价
    const any0104 = result.filter((r) => r.date === '2024-01-04')
    expect(any0104).toHaveLength(0)
  })
})

describe('computeDailyUpticks (prevAvailable)', () => {
  const summaries = computeDailyUpticks(aggregateDailyAverage(SAMPLE), 'prevAvailable')

  it('按日期升序产出 4 天（含缺口 01-04 不参与）', () => {
    expect(summaries.map((s) => s.date)).toEqual([
      '2024-01-01',
      '2024-01-02',
      '2024-01-03',
      '2024-01-05'
    ])
  })

  it('01-01 所有厂号均为首日，无对照日 → totalCount=0', () => {
    const s = summaries[0]
    expect(s.upCount).toBe(0)
    expect(s.downCount).toBe(0)
    expect(s.flatCount).toBe(0)
    expect(s.totalCount).toBe(0)
    expect(s.maxUpFactory).toBe('')
    expect(s.maxDownFactory).toBe('')
  })

  it('01-02：A 涨 / B 跌 / C 缺席（首日无对照），total=2', () => {
    const s = summaries[1]
    expect(s.upCount).toBe(1)
    expect(s.downCount).toBe(1)
    expect(s.flatCount).toBe(0)
    expect(s.totalCount).toBe(2)
    expect(s.upRatio).toBeCloseTo(0.5, 5)
    expect(s.maxUpFactory).toBe('A')
    expect(s.maxUpAmount).toBe(1.0)
    expect(s.maxUpPct).toBe(2.0) // 1.00 / 50.00 * 100
    expect(s.maxDownFactory).toBe('B')
    expect(s.maxDownAmount).toBe(-1.0)
    expect(s.maxDownPct).toBe(-2.5) // -1.00 / 40.00 * 100
    expect(s.avgUpAmount).toBe(1.0)
    expect(s.avgDownAmount).toBe(-1.0)
  })

  it('01-03：A 跌 / B 平 / C 涨，total=3', () => {
    const s = summaries[2]
    expect(s.upCount).toBe(1)
    expect(s.downCount).toBe(1)
    expect(s.flatCount).toBe(1)
    expect(s.totalCount).toBe(3)
    expect(s.upRatio).toBeCloseTo(1 / 3, 5)
    expect(s.maxUpFactory).toBe('C')
    expect(s.maxUpAmount).toBe(1.0)
    expect(s.maxUpPct).toBe(1.67) // 1.00 / 60.00 * 100
    expect(s.maxDownFactory).toBe('A')
    expect(s.maxDownAmount).toBe(-0.5)
    expect(s.maxDownPct).toBe(-0.98) // -0.50 / 51.00 * 100
  })

  it('01-05（跨缺口）：对照日取上一有价日 01-03，A 涨 / B 跌 / C 平，total=3', () => {
    const s = summaries[3]
    expect(s.upCount).toBe(1)
    expect(s.downCount).toBe(1)
    expect(s.flatCount).toBe(1)
    expect(s.totalCount).toBe(3)
    expect(s.maxUpFactory).toBe('A')
    expect(s.maxUpAmount).toBe(1.5) // 52.00 - 50.50
    expect(s.maxUpPct).toBe(2.97) // 1.50 / 50.50 * 100
    expect(s.maxDownFactory).toBe('B')
    expect(s.maxDownAmount).toBe(-1.0)
    expect(s.maxDownPct).toBe(-2.56) // -1.00 / 39.00 * 100
  })
})

describe('缺口日与对照逻辑', () => {
  it('缺口日（当日无价）该厂号不计入当日 totalCount', () => {
    // 01-02 时 C 尚无对照日（首日），故不参与 → total=2 而非 3
    const summaries = computeDailyUpticks(aggregateDailyAverage(SAMPLE), 'prevAvailable')
    expect(summaries[1].totalCount).toBe(2)
  })

  it('prevDay 模式下 01-05 对照日=01-04（缺口）→ 三个厂号均无对照，total=0', () => {
    const summariesPrevDay = computeDailyUpticks(aggregateDailyAverage(SAMPLE), 'prevDay')
    const prevAvailable = computeDailyUpticks(aggregateDailyAverage(SAMPLE), 'prevAvailable')
    // prevAvailable 跨缺口取到 01-03 → total=3
    expect(prevAvailable[3].totalCount).toBe(3)
    // prevDay 对照日=01-04（无价）→ total=0
    expect(summariesPrevDay[3].totalCount).toBe(0)
  })
})

describe('computeDailyUpticks 边界', () => {
  it('空输入返回空数组', () => {
    expect(computeDailyUpticks([])).toEqual([])
  })

  it('所有厂号仅一天有价 → 无对照日，全部 total=0', () => {
    const records: MergedRecord[] = [
      makeRecord('A', '2024-03-01', 50000),
      makeRecord('B', '2024-03-01', 40000)
    ]
    const summaries = computeDailyUpticks(aggregateDailyAverage(records))
    expect(summaries).toHaveLength(1)
    expect(summaries[0].totalCount).toBe(0)
  })

  it('round 后差为 0 判为平（两位小数阈值）', () => {
    // A: 50004 → 50.00; B: 50004 → 50.00。差 0 → 平
    const records: MergedRecord[] = [
      makeRecord('A', '2024-04-01', 50000),
      makeRecord('A', '2024-04-02', 50004), // 50.004 → 50.00
      makeRecord('B', '2024-04-01', 50000),
      makeRecord('B', '2024-04-02', 50004) // 50.004 → 50.00
    ]
    const summaries = computeDailyUpticks(aggregateDailyAverage(records))
    // 04-01 无对照；04-02 两厂均平
    expect(summaries[1].upCount).toBe(0)
    expect(summaries[1].downCount).toBe(0)
    expect(summaries[1].flatCount).toBe(2)
    expect(summaries[1].totalCount).toBe(2)
  })
})
