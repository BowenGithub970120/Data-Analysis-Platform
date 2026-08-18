/**
 * QA 独立复核：prevAvailable 对照（决策 1/2）的针对性反例验证
 *
 * 反例设计（team-lead 给定）：某厂号 01-01 有价、01-02 缺、01-03 有价
 *  → 01-03 的 diff 应比 01-01（不是日历 01-02，因为 01-02 缺）
 *  → 01-01（首日均价）无对照 → 不计入 totalCount
 *
 * 与工程师自带测试数据解耦，独立证明算法行为。
 */
import { describe, it, expect } from 'vitest'
import { aggregateDailyAverage, computeDailyUpticks } from '../../composables/useUptickAnalysis'
import type { MergedRecord } from '../../composables/beef/merged-record'

function rec(factoryCode: string, date: string, price: number): MergedRecord {
  return {
    dataSource: '必孚数据',
    origin: '巴西',
    supplyType: '现货',
    feedingMode: '草饲',
    part: '牛前八件套',
    factoryCode,
    price,
    date
  }
}

// 厂号 A：刻意制造缺口 01-02；厂号 B：连续三天，用于核对 totalCount 计数
const DATA: MergedRecord[] = [
  rec('A', '2024-01-01', 50000), // 50.00
  rec('A', '2024-01-03', 52000), // 52.00（跨缺口对照 01-01）
  rec('B', '2024-01-01', 40000), // 40.00
  rec('B', '2024-01-02', 41000), // 41.00
  rec('B', '2024-01-03', 39000) // 39.00
]

describe('QA 独立复核：prevAvailable 跨缺口对照', () => {
  const s = computeDailyUpticks(aggregateDailyAverage(DATA), 'prevAvailable')

  it('仅产出有价日（无 01-02，因 A/B 在 01-02 都不全有价 → 01-02 仍由 B 产生）', () => {
    // B 在 01-02 有价，所以 01-02 仍是一个聚合日；日期应为 01-01/01-02/01-03
    expect(s.map((x) => x.date)).toEqual(['2024-01-01', '2024-01-02', '2024-01-03'])
  })

  it('01-01：A、B 均为首日无对照 → totalCount=0', () => {
    expect(s[0].totalCount).toBe(0)
    expect(s[0].maxUpFactory).toBe('')
    expect(s[0].maxDownFactory).toBe('')
  })

  it('01-03：A 跨缺口对照 01-01（50→52=+2.00），B 对照 01-02（41→39=-2.00）', () => {
    const d = s[2]
    expect(d.upCount).toBe(1)
    expect(d.downCount).toBe(1)
    expect(d.flatCount).toBe(0)
    expect(d.totalCount).toBe(2)
    // 关键：A 的最大涨额必须是 2.00（相对 01-01），而非相对不存在的 01-02
    expect(d.maxUpFactory).toBe('A')
    expect(d.maxUpAmount).toBe(2.0)
    expect(d.maxUpPct).toBeCloseTo((2.0 / 50.0) * 100, 2) // 4.00%
    expect(d.maxDownFactory).toBe('B')
    expect(d.maxDownAmount).toBe(-2.0)
    expect(d.maxDownPct).toBeCloseTo((-2.0 / 41.0) * 100, 2) // ≈ -4.88%
  })

  it('若错误使用 prevDay（日历前一天）：01-03 的 A 会因 01-02 缺价而无对照 → 反证当前为 prevAvailable', () => {
    const prevDay = computeDailyUpticks(aggregateDailyAverage(DATA), 'prevDay')
    // prevDay 下 01-03 的 A 对照 01-02（缺）→ 不计入；B 对照 01-02（有）→ 计入
    expect(prevDay[2].totalCount).toBe(1)
    expect(prevDay[2].upCount).toBe(0)
    expect(prevDay[2].downCount).toBe(1)
    // 而 prevAvailable 下 01-03 totalCount=2，证明算法走的是「上一有价日」
    expect(prevDay[2].totalCount).not.toBe(s[2].totalCount)
  })
})
