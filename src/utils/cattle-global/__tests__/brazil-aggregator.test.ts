/**
 * 回归测试：巴西 Tab「巴西牛肉相关品类进出口金额」图 x 轴年份重复 Bug
 * =====================================================================
 *
 * 背景根因（brazil-aggregator.ts / aggregateBrazilData 的 Comtrade 聚合段）：
 *   修复前，把 `ctByCatYear` 转成 `ctByCategory` 时，将「出口(export)」「进口(import)」
 *   当成两条独立数据点 push 进同一品类，二者的 `date` 都是 `normDate(year)`（同年同日期）。
 *   下游 `buildStackedLineChart`（`echarts/line.ts`）用第一个 series 的 date 数组直接生成
 *   x 轴、各 series 按索引对齐，于是 x 轴显示 `2021, 2021, 2022, 2022`。
 *
 * 修复后：在每年 entry 内用 `yearSumByCat` 按品类名把 export+import 求和，每个 (年份, 品类)
 * 只 push 一条 `{ date, value: sum }`，从而每个品类系列每年仅一条记录。
 *
 * 本测试通过 stub 隔离 DB/网络依赖，直接调用 `aggregateBrazilData` 验证真实修复代码路径，
 * 并模拟下游 `buildStackedLineChart` 的 x 轴生成逻辑，断言年份标签每年仅出现一次。
 */

import { describe, it, expect, vi, beforeEach } from 'vitest'
import { aggregateBrazilData } from '../brazil-aggregator'
import { buildStackedLineChart } from '../echarts/line'

// ── 1. 隔离外部依赖（DB / 网络）──
// 巴西本国表：返回空
vi.mock('../fetcher', () => ({
  fetchCountryTables: vi.fn(),
  fetchCrossSourceData: vi.fn()
}))

// SECEX 相关网络 API：全部返回空，避免真实请求
vi.mock('@/api/market/cattle-global', () => ({
  getSecexTradeSummary: vi.fn(),
  getSecexTradeDetail: vi.fn(),
  getSecexTradeByTransport: vi.fn(),
  getSecexTradeByCustoms: vi.fn(),
  getSecexTradeFreightTrend: vi.fn()
}))

// GAP1 体积抽取：返回空结构，避免真实计算
vi.mock('../secex-volume-extractor', () => ({
  extractSecexVolumeByHs: vi.fn(() => ({ hs6: [], hs8: [] }))
}))

// 依赖注入桩引用
import { fetchCountryTables, fetchCrossSourceData } from '../fetcher'
import * as secexApi from '@/api/market/cattle-global'

// ── 2. 构造 mock Comtrade 输入 ──
// 3 个年份（2020/2021/2022）× 2 个 HS 品类，每个年份每个品类同时含 export(X) 与 import(M)
// 两条 comtrade 行（reporter_code = 76 = 巴西）。
const YEARS = [2020, 2021, 2022] as const
const CAT1 = '鲜冷牛肉(去骨)'
const CAT2 = '冻牛肉(去骨)'

// 期望的「当年 export + import」合计
const EXPECTED_SUM: Record<string, Record<number, number>> = {
  [CAT1]: { 2020: 100 + 40, 2021: 110 + 45, 2022: 120 + 50 },
  [CAT2]: { 2020: 200 + 60, 2021: 220 + 70, 2022: 240 + 80 }
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function makeComtradeRows(): any[] {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const rows: any[] = []
  // 每个 (year, cat) 设定 export / import 金额
  const plan: Array<{ year: number; cat: string; exp: number; imp: number }> = [
    { year: 2020, cat: CAT1, exp: 100, imp: 40 },
    { year: 2020, cat: CAT2, exp: 200, imp: 60 },
    { year: 2021, cat: CAT1, exp: 110, imp: 45 },
    { year: 2021, cat: CAT2, exp: 220, imp: 70 },
    { year: 2022, cat: CAT1, exp: 120, imp: 50 },
    { year: 2022, cat: CAT2, exp: 240, imp: 80 }
  ]
  for (const p of plan) {
    rows.push({
      reporter_code: 76,
      year: p.year,
      hs_name: p.cat,
      flow: 'X',
      value_usd: p.exp
    })
    rows.push({
      reporter_code: 76,
      year: p.year,
      hs_name: p.cat,
      flow: 'M',
      value_usd: p.imp
    })
  }
  return rows
}

describe('aggregateBrazilData — comtradeBeefCategory x 轴年份去重回归', () => {
  beforeEach(() => {
    vi.mocked(fetchCountryTables).mockResolvedValue({ data: {}, warnings: [] })
    vi.mocked(fetchCrossSourceData).mockResolvedValue({
      data: { cattle_comtrade__comtrade_trade: makeComtradeRows() },
      errors: []
    })
    vi.mocked(secexApi.getSecexTradeSummary).mockResolvedValue([])
    vi.mocked(secexApi.getSecexTradeDetail).mockResolvedValue({ data: [], total: 0 })
    vi.mocked(secexApi.getSecexTradeByTransport).mockResolvedValue([])
    vi.mocked(secexApi.getSecexTradeByCustoms).mockResolvedValue([])
    vi.mocked(secexApi.getSecexTradeFreightTrend).mockResolvedValue([])
  })

  it('a. 每个品类系列的 data 每年仅一条记录（date 不重复，去重后长度 == 年份数）', async () => {
    const result = await aggregateBrazilData()
    const series = result.comtradeBeefCategory
    expect(series.length).toBe(2) // 两个品类均 ≥2 年，应出现

    const byName = Object.fromEntries(series.map((s) => [s.name, s]))
    for (const cat of [CAT1, CAT2]) {
      const s = byName[cat]
      expect(s, `品类 ${cat} 应存在`).toBeDefined()
      // 每个年份仅一条记录
      expect(s.data, `品类 ${cat} 每年应仅一条记录`).toHaveLength(YEARS.length)
      // 年份数 == 去重后的 date 数（无重复日期）
      const dates = s.data.map((d) => d.date)
      const uniqueDates = new Set(dates)
      expect(uniqueDates.size, `品类 ${cat} 不应有重复 date`).toBe(dates.length)
      expect(uniqueDates.size).toBe(YEARS.length)
      // 日期升序且为 normDate(year) 形态
      expect(dates).toEqual(['2020-01-01', '2021-01-01', '2022-01-01'])
    }
  })

  it('b. 每条记录的 value 等于当年该品类 export 金额 + import 金额之和', async () => {
    const result = await aggregateBrazilData()
    const byName = Object.fromEntries(result.comtradeBeefCategory.map((s) => [s.name, s]))

    for (const cat of [CAT1, CAT2]) {
      const s = byName[cat]
      expect(s, `品类 ${cat} 应存在`).toBeDefined()
      for (const year of YEARS) {
        const point = s.data.find((d) => d.date === `${year}-01-01`)
        expect(point, `品类 ${cat} 应有 ${year} 数据点`).toBeDefined()
        expect(point!.value, `品类 ${cat} ${year} value 应为 export+import 之和`).toBeCloseTo(
          EXPECTED_SUM[cat][year],
          6
        )
      }
    }
  })

  it('c. 下游 buildStackedLineChart 的 x 轴年份标签每年仅出现一次（无 2021,2021 重复）', async () => {
    const result = await aggregateBrazilData()
    const series = result.comtradeBeefCategory
    expect(series.length).toBeGreaterThan(0)

    // ── 模拟下游 x 轴生成逻辑（与 buildStackedLineChart 一致：取第一个 series 的 date 数组）──
    const firstSeriesDates = series[0].data.map((d) => d.date)
    // buildStackedLineChart 直接用 firstData.map(d => d.date) 作为 xAxis.data（不去重）
    const xAxisData = firstSeriesDates
    // 取年份标签去重后作为显示用 xAxis.data（与测试中“去重后作为 xAxis.data”口径一致）
    const xAxisDataDeduped = [...new Set(xAxisData)]

    expect(xAxisDataDeduped.length, 'x 轴去重后年份数应 == 年份数').toBe(YEARS.length)
    // 关键回归点：原始 xAxis 数据不得包含重复年份标签（修复前为 2021,2021,2022,2022）
    expect(xAxisData.length, 'x 轴原始数据不得有重复年份（修复前会重复）').toBe(
      xAxisDataDeduped.length
    )
    const yearLabels = xAxisData.map((d) => d.slice(0, 4))
    expect(new Set(yearLabels).size, '年份标签集合应无重复').toBe(yearLabels.length)

    // ── 同时通过真实下游构造函数 buildStackedLineChart 端到端验证 ──
    const option = buildStackedLineChart(series)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const realXAxisLabels = (option.xAxis as any).data as string[]
    expect(realXAxisLabels.length, 'buildStackedLineChart xAxis.data 长度应 == 年份数').toBe(
      YEARS.length
    )
    expect(
      new Set(realXAxisLabels).size,
      'buildStackedLineChart xAxis.data 不应有重复年份标签'
    ).toBe(realXAxisLabels.length)
    // 期望标签为纯年份 2020/2021/2022（formatXAxisLabels 对年度数据截断为 YYYY）
    expect(realXAxisLabels).toEqual(['2020', '2021', '2022'])
  })

  it('d. 仅含单一流向（只有 export、无 import）的品类也每年仅一条记录，且 value == export', async () => {
    // 额外验证：一个品类只有出口、没有进口，仍应每年一条、value 等于 export
    const singleFlowRows = [
      { reporter_code: 76, year: 2020, hs_name: '活牛(种用)', flow: 'X', value_usd: 11 },
      { reporter_code: 76, year: 2021, hs_name: '活牛(种用)', flow: 'X', value_usd: 22 },
      { reporter_code: 76, year: 2022, hs_name: '活牛(种用)', flow: 'X', value_usd: 33 }
    ]
    vi.mocked(fetchCrossSourceData).mockResolvedValue({
      data: { cattle_comtrade__comtrade_trade: singleFlowRows },
      errors: []
    })

    const result = await aggregateBrazilData()
    const byName = Object.fromEntries(result.comtradeBeefCategory.map((s) => [s.name, s]))
    const s = byName['活牛(种用)']
    expect(s, '单一流向品类应存在').toBeDefined()
    expect(s.data).toHaveLength(YEARS.length)
    expect(new Set(s.data.map((d) => d.date)).size).toBe(s.data.length)
    expect(s.data.find((d) => d.date === '2020-01-01')!.value).toBeCloseTo(11, 6)
    expect(s.data.find((d) => d.date === '2021-01-01')!.value).toBeCloseTo(22, 6)
    expect(s.data.find((d) => d.date === '2022-01-01')!.value).toBeCloseTo(33, 6)
  })
})
