/**
 * useBeefSetArbitrage — 件套价值构成（DailyContributionRow）单元测试
 *
 * 验证：
 * 1. 正常日（8 部位齐全）：partContribs 齐全、k 正确、synthTotalRaw === Σ partContribs（±1e-9）
 * 2. 缺任一部位：当日 synthPrice / partContribs / k 均为 null（保留 break 语义）
 * 3. 前向填充：filledParts 正确记录，isSynthFilled 置位，合成价沿用历史价
 * 4. chartData 每行恰好 6 个字段（BeefSetArbitrageChart.vue:497-505 对 chartData 做了 deep watch）
 * 5. buildDailySeries 为纯函数：同输入两次调用结果深度相等且不修改入参
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { createApp, defineComponent } from 'vue'
import {
  buildDailySeries,
  useBeefSetArbitrage,
  DEFAULT_SET_CONFIGS,
  type BeefSetRecord,
  type BuildDailySeriesParams,
  type DailyContributionRow,
  type SetPartConfig
} from '../useBeefSetArbitrage'

// ── store mock（vi.hoisted 保证在 vi.mock 工厂求值前就绪） ───────────
interface RawRecordLike {
  data_source: string
  origin: string
  product_name: string
  factory_code: string
  price: number
  date: string
  product_category: string
  supply_type: string
}

const mocked = vi.hoisted(() => ({
  raw: [] as RawRecordLike[],
  fetchAll: vi.fn(async () => {})
}))

vi.mock('@/store/modules/market-prices/main', () => ({
  useMarketPricesStore: () => ({
    get allRecords() {
      return mocked.raw
    },
    fetchAll: mocked.fetchAll
  })
}))

vi.mock('@/store/modules/macro-analysis/main', () => ({
  useMacroAnalysisStore: () => ({
    displayDateStart: '2024-01-01',
    displayDateEnd: '2024-01-03'
  })
}))

// ── 测试数据工厂 ────────────────────────────────────────
const SET_KEYWORD = '牛前八件套'

/** 构造一条已归一化的行情记录（price 单位：元/吨，内部再 /1000 转元/公斤） */
function makeRecord(
  date: string,
  part: string,
  price: number,
  overrides: Partial<BeefSetRecord> = {}
): BeefSetRecord {
  return {
    dataSource: '牧集数据',
    origin: '巴西',
    part,
    factoryCode: 'SIF42',
    price,
    date,
    ...overrides
  }
}

/** 构造一条 store 原始记录（供 fetchAllRecords 过滤 + 归一化） */
function makeRawRecord(date: string, productName: string, price: number): RawRecordLike {
  return {
    data_source: '牧集数据',
    origin: '巴西',
    product_name: productName,
    factory_code: 'SIF42',
    price,
    date,
    product_category: '牛产品',
    supply_type: '现货'
  }
}

/** 八件套部位配置副本（权重合计 100.00） */
function eightParts(): SetPartConfig[] {
  return DEFAULT_SET_CONFIGS[0].parts.map((p: SetPartConfig) => ({ ...p }))
}

function makeParams(overrides: Partial<BuildDailySeriesParams> = {}): BuildDailySeriesParams {
  return {
    setRecords: [],
    synthRecords: [],
    matchKeywords: [SET_KEYWORD],
    parts: eightParts(),
    setFactoryCodes: [],
    setParts: [],
    ...overrides
  }
}

/** 某日全部 8 个散件均报价 */
function fullDaySynth(date: string, price = 40000): BeefSetRecord[] {
  return eightParts().map((p: SetPartConfig) => makeRecord(date, p.part, price))
}

/** 把（可能含 undefined 的）数组断言为非空首行 */
function firstRow(rows: DailyContributionRow[]): DailyContributionRow {
  expect(rows.length).toBeGreaterThan(0)
  return rows[0]
}

/** 等待所有 pending 微任务（fetchAllRecords 内部 await store.fetchAll） */
function flushPromises(): Promise<void> {
  return new Promise<void>((resolve) => {
    setTimeout(resolve, 0)
  })
}

/** 在真实组件实例中运行 composable，使 onMounted / watch 正常挂载 */
function withSetup<T>(fn: () => T): T {
  let result: T | undefined
  const Comp = defineComponent({
    setup() {
      result = fn()
      return () => null
    }
  })
  const el = document.createElement('div')
  document.body.appendChild(el)
  createApp(Comp).mount(el)
  return result as T
}

// ── 1. 正常日 ───────────────────────────────────────────
describe('buildDailySeries — 正常日（8 部位齐全）', () => {
  it('partContribs 齐全，synthTotalRaw === Σ partContribs，k 正确', () => {
    const parts = eightParts()
    const params = makeParams({
      setRecords: [makeRecord('2024-01-02', SET_KEYWORD, 45000)],
      synthRecords: fullDaySynth('2024-01-02', 40000)
    })
    const rows = buildDailySeries(params)
    const row = firstRow(rows)

    expect(rows.length).toBe(1)
    expect(row.date).toBe('2024-01-02')

    // 部位齐全
    const contribs = row.partContribs
    expect(contribs).not.toBeNull()
    expect(Object.keys(contribs as Record<string, number>).sort()).toEqual(
      parts.map((p: SetPartConfig) => p.part).sort()
    )

    // 权重合计 100%，单价 40000 元/吨 ⇒ 合成价 40 元/公斤
    const contribSum = Object.values(contribs as Record<string, number>).reduce(
      (acc: number, v: number) => acc + v,
      0
    )
    expect(row.synthTotalRaw).not.toBeNull()
    expect(row.synthTotalRaw as number).toBeCloseTo(contribSum, 9)
    expect(row.synthTotalRaw as number).toBeCloseTo(40, 9)

    // 每个部位贡献 = 均价 * 权重% / 1000
    const firstPart = parts[0]
    expect((contribs as Record<string, number>)[firstPart.part]).toBeCloseTo(
      (40000 * (firstPart.weight / 100)) / 1000,
      9
    )

    // k = setPriceRaw / synthTotalRaw = 45 / 40
    expect(row.setPriceRaw as number).toBeCloseTo(45, 9)
    expect(row.k).not.toBeNull()
    expect(row.k as number).toBeCloseTo(1.125, 9)

    // toFixed 后的展示值与原始值一致
    expect(row.setPrice).toBe(Number((row.setPriceRaw as number).toFixed(2)))
    expect(row.synthPrice).toBe(Number((row.synthTotalRaw as number).toFixed(2)))
    expect(row.spread).toBe(
      Number(((row.synthPrice as number) - (row.setPrice as number)).toFixed(2))
    )
    expect(row.spread).toBeCloseTo(-5, 9)

    expect(row.isSetFilled).toBe(false)
    expect(row.isSynthFilled).toBe(false)
    expect(row.filledParts).toEqual([])
  })

  it('同一天多条报价取均值（件套与散件均是）', () => {
    const params = makeParams({
      setRecords: [
        makeRecord('2024-01-02', SET_KEYWORD, 40000),
        makeRecord('2024-01-02', SET_KEYWORD, 50000)
      ],
      synthRecords: [
        makeRecord('2024-01-02', '脖肉', 30000),
        makeRecord('2024-01-02', '脖肉', 50000),
        ...eightParts()
          .filter((p: SetPartConfig) => p.part !== '脖肉')
          .map((p: SetPartConfig) => makeRecord('2024-01-02', p.part, 40000))
      ]
    })
    const row = firstRow(buildDailySeries(params))

    expect(row.setPriceRaw as number).toBeCloseTo(45, 9) // (40000+50000)/2/1000
    // 脖肉均价 40000，其余部位 40000 ⇒ 合成价仍为 40
    expect(row.synthTotalRaw as number).toBeCloseTo(40, 9)
  })
})

// ── 2. 缺任一部位 → break ───────────────────────────────
describe('buildDailySeries — 缺部位（break 语义）', () => {
  it('首个交易日缺任一部位 ⇒ synthPrice / partContribs / k 均为 null', () => {
    const params = makeParams({
      setRecords: [makeRecord('2024-01-02', SET_KEYWORD, 45000)],
      // 缺「前腱」且无历史可填充
      synthRecords: eightParts()
        .filter((p: SetPartConfig) => p.part !== '前腱')
        .map((p: SetPartConfig) => makeRecord('2024-01-02', p.part, 40000))
    })
    const row = firstRow(buildDailySeries(params))

    expect(row.synthPrice).toBeNull()
    expect(row.partContribs).toBeNull()
    expect(row.synthTotalRaw).toBeNull()
    expect(row.k).toBeNull()
    expect(row.spread).toBeNull()
    // 件套价仍可用，故该日仍进入序列
    expect(row.setPrice).toBeCloseTo(45, 9)
    expect(row.isSynthFilled).toBe(false)
  })

  it('缺失部位在历史日之后出现 ⇒ 之前的日期整体不可算', () => {
    const params = makeParams({
      setRecords: [makeRecord('2024-01-02', SET_KEYWORD, 45000)],
      synthRecords: [
        // 01-02 缺「前腱」
        ...eightParts()
          .filter((p: SetPartConfig) => p.part !== '前腱')
          .map((p: SetPartConfig) => makeRecord('2024-01-02', p.part, 40000)),
        // 01-03 齐全
        ...fullDaySynth('2024-01-03', 41000)
      ]
    })
    const rows = buildDailySeries(params)

    expect(rows.length).toBe(2)
    expect(rows[0].date).toBe('2024-01-02')
    expect(rows[0].synthPrice).toBeNull()
    expect(rows[0].partContribs).toBeNull()

    expect(rows[1].date).toBe('2024-01-03')
    expect(rows[1].synthPrice).not.toBeNull()
    expect(rows[1].partContribs).not.toBeNull()
    expect(rows[1].k as number).toBeCloseTo(45 / 41, 9) // 件套价 45 沿用前向填充
  })
})

// ── 3. 前向填充 ─────────────────────────────────────────
describe('buildDailySeries — 前向填充', () => {
  it('散件缺失 ⇒ filledParts 记录该部位，isSynthFilled 置位', () => {
    const params = makeParams({
      setRecords: [
        makeRecord('2024-01-02', SET_KEYWORD, 45000),
        makeRecord('2024-01-03', SET_KEYWORD, 46000)
      ],
      synthRecords: [
        ...fullDaySynth('2024-01-02', 40000),
        // 01-03 缺「前腱」与「板腱」⇒ 走前向填充
        ...eightParts()
          .filter((p: SetPartConfig) => !['前腱', '板腱'].includes(p.part))
          .map((p: SetPartConfig) => makeRecord('2024-01-03', p.part, 41000))
      ]
    })
    const rows = buildDailySeries(params)

    expect(rows.length).toBe(2)
    expect(rows[0].filledParts).toEqual([])
    expect(rows[0].isSynthFilled).toBe(false)

    expect(rows[1].filledParts.sort()).toEqual(['前腱', '板腱'].sort())
    expect(rows[1].isSynthFilled).toBe(true)
    // 前腱/板腱 沿用 01-02 的 40000，其余 41000
    const expected = eightParts().reduce((acc: number, p: SetPartConfig) => {
      const price = ['前腱', '板腱'].includes(p.part) ? 40000 : 41000
      return acc + (price * (p.weight / 100)) / 1000
    }, 0)
    expect(rows[1].synthTotalRaw as number).toBeCloseTo(expected, 9)
    expect(rows[1].synthPrice).toBe(Number(expected.toFixed(2)))
    expect(rows[1].k as number).toBeCloseTo(46 / expected, 9)
  })

  it('件套成品缺失 ⇒ isSetFilled 置位且沿用历史价', () => {
    const params = makeParams({
      setRecords: [makeRecord('2024-01-02', SET_KEYWORD, 45000)],
      synthRecords: [...fullDaySynth('2024-01-02', 40000), ...fullDaySynth('2024-01-03', 40000)]
    })
    const rows = buildDailySeries(params)

    expect(rows.length).toBe(2)
    expect(rows[1].isSetFilled).toBe(true)
    expect(rows[1].setPrice).toBe(45)
    expect(rows[1].setPriceRaw).toBe(45)
    expect(rows[1].spread).toBeCloseTo(-5, 9)
  })
})

// ── 5. 纯函数 ───────────────────────────────────────────
describe('buildDailySeries — 纯函数性', () => {
  it('同输入两次调用结果深度相等，且不修改入参', () => {
    const params = makeParams({
      setRecords: [makeRecord('2024-01-02', SET_KEYWORD, 45000)],
      synthRecords: fullDaySynth('2024-01-02', 40000)
    })
    const snapshot = JSON.parse(JSON.stringify(params)) as BuildDailySeriesParams

    const a = buildDailySeries(params)
    const b = buildDailySeries(params)

    expect(a).toEqual(b)
    expect(a).not.toBe(b) // 返回新数组，非共享引用
    expect(JSON.parse(JSON.stringify(params))).toEqual(snapshot)
  })
})

// ── 4. chartData 字段契约 + composable 返回值 ────────────
describe('useBeefSetArbitrage — chartData / contributionData', () => {
  beforeEach(() => {
    localStorage.clear()
    mocked.raw = []
    mocked.fetchAll.mockClear()
  })

  it('chartData 每行恰好 6 个字段；contributionData 携带构成明细', async () => {
    const parts = eightParts()
    mocked.raw = [
      makeRawRecord('2024-01-02', SET_KEYWORD, 45000),
      ...parts.map((p: SetPartConfig) => makeRawRecord('2024-01-02', p.part, 40000)),
      // 01-03 缺「前腱」⇒ 触发前向填充
      ...parts
        .filter((p: SetPartConfig) => p.part !== '前腱')
        .map((p: SetPartConfig) => makeRawRecord('2024-01-03', p.part, 41000))
    ]

    const api = withSetup(() => useBeefSetArbitrage())
    await flushPromises()

    expect(api.error.value).toBeNull()
    expect(api.chartData.value.length).toBe(2)

    // 契约：chartData 每行只能是这 6 个字段（BeefSetArbitrageChart.vue deep watch）
    const expectedKeys = [
      'date',
      'isSetFilled',
      'isSynthFilled',
      'setPrice',
      'spread',
      'synthPrice'
    ]
    for (const row of api.chartData.value) {
      expect(Object.keys(row).sort()).toEqual(expectedKeys)
    }

    // contributionData 与 chartData 同长度，且是「超集」
    expect(api.contributionData.value.length).toBe(api.chartData.value.length)
    expect(Object.keys(api.contributionData.value[0]).sort()).toEqual(
      [...expectedKeys, 'filledParts', 'k', 'partContribs', 'setPriceRaw', 'synthTotalRaw'].sort()
    )

    // chartData 与 contributionData 的公共字段逐行一致
    api.chartData.value.forEach((row, i: number) => {
      const full = api.contributionData.value[i]
      expect(row.date).toBe(full.date)
      expect(row.setPrice).toBe(full.setPrice)
      expect(row.synthPrice).toBe(full.synthPrice)
      expect(row.spread).toBe(full.spread)
      expect(row.isSetFilled).toBe(full.isSetFilled)
      expect(row.isSynthFilled).toBe(full.isSynthFilled)
    })

    // 业务断言：首日正常、次日走填充
    const day1 = api.contributionData.value[0]
    expect(day1.partContribs).not.toBeNull()
    expect(day1.k as number).toBeCloseTo(45 / 40, 9)
    expect(api.contributionData.value[1].filledParts).toEqual(['前腱'])

    // dailySeries 与 contributionData 指向同一份结果
    expect(api.dailySeries.value).toBe(api.contributionData.value)
  })

  it('返回对象字段只增不减', async () => {
    mocked.raw = [makeRawRecord('2024-01-02', SET_KEYWORD, 45000)]
    const api = withSetup(() => useBeefSetArbitrage())
    await flushPromises()

    const expectedKeys = [
      'loading',
      'error',
      'allDataSources',
      'availableOrigins',
      'allFactoryCodes',
      'allParts',
      'dataSources',
      'origins',
      'setFactoryCodes',
      'setParts',
      'availableSetFactoryCodes',
      'availableSetParts',
      'recordsByDataSourceAndOrigin',
      'sharedFilteredRecords',
      'setConfigs',
      'activeSetId',
      'chartData',
      'dailySeries',
      'contributionData',
      'latestSpread',
      'avgSpread',
      'avgSpreadRate',
      'spreadQuantile',
      'fetchAllRecords'
    ]
    expect(Object.keys(api).sort()).toEqual(expectedKeys.sort())
  })
})
