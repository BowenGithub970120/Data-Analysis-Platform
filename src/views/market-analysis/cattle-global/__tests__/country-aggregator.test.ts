import { describe, it, expect, vi, beforeEach } from 'vitest'
import { aggregateCountryData } from '@/utils/cattle-global/country-aggregator'

// ── Mock 底层数据获取模块 ──────────────────────────────────────────────────────

vi.mock('@/utils/cattle-global/fetcher', () => ({
  fetchCountryTables: vi.fn(),
  fetchCrossSourceData: vi.fn(),
  fetchAllPages: vi.fn(),
  COUNTRY_META_MAP: {
    brazil: {
      price: { label: '价格', unit: 'R$/@' },
      slaughter: { label: '屠宰量', unit: '头' },
      inventory: { label: '存栏量', unit: '头' },
      production: { label: '产量', unit: '吨' },
      trade: { label: '贸易', unit: '吨' },
      futures: { label: '期货', unit: 'R$' }
    },
    argentina: {
      price: { label: '价格', unit: 'ARS/kg' },
      slaughter: { label: '屠宰量', unit: '头' },
      inventory: { label: '存栏量', unit: '头' },
      production: { label: '产量', unit: '吨' },
      trade: { label: '贸易', unit: '吨' },
      futures: { label: '期货', unit: 'ARS' }
    },
    usa: {
      price: { label: '价格', unit: '$/cwt' },
      slaughter: { label: '屠宰量', unit: '头' },
      inventory: { label: '存栏量', unit: '头' },
      production: { label: '产量', unit: '吨' },
      trade: { label: '贸易', unit: '吨' },
      futures: { label: '期货', unit: '$' }
    }
  }
}))

vi.mock('@/utils/cattle-global/date-filter', () => ({
  filterByDateRange: vi.fn((data, start, end, _key) => {
    // Simple mock: just return the data as-is
    return data
  })
}))

// Mock all extractors to return predictable test data
vi.mock('@/utils/cattle-global/extractors-core', () => ({
  extractKpis: vi.fn(() => [
    { label: '牛肉价格', value: 25.5, unit: 'R$/@', yoy: 0.15 },
    { label: '屠宰量', value: 250000, unit: '头', yoy: -0.03 }
  ]),
  extractPriceTrend: vi.fn(() => [
    { date: '2024-01-15', value: 250, label: 'Jan' },
    { date: '2024-02-15', value: 260, label: 'Feb' }
  ]),
  extractSlaughterProduction: vi.fn(() => [{ period: '2024-01', value: 180000, label: 'Jan' }]),
  extractInventory: vi.fn(() => [{ period: '2024-01', value: 2000000, label: 'Jan' }]),
  extractMultiLinePrices: vi.fn(() => []),
  extractOhlc: vi.fn(() => []),
  extractCalendarHeatmap: vi.fn(() => []),
  extractStackedSlaughter: vi.fn(() => []),
  extractProductionArea: vi.fn(() => []),
  extractDualLine: vi.fn(() => []),
  extractTradeFlow: vi.fn(() => []),
  extractTradePartners: vi.fn(() => []),
  extractNetTrade: vi.fn(() => []),
  extractInventoryByCategory: vi.fn(() => []),
  extractInventoryByCountry: vi.fn(() => []),
  extractAusExportByHsCode: vi.fn(() => []),
  extractUruguayWeeklyDressing: vi.fn(() => []),
  extractCountryPriceSeries: vi.fn(() => []),
  extractGradePrices: vi.fn(() => []),
  extractRegionalBreakdown: vi.fn(() => []),
  extractCategoryBreakdown: vi.fn(() => []),
  extractUKRetailPrices: vi.fn(() => []),
  extractUKDeadweightByDimension: vi.fn(() => []),
  extractUKSlaughterByDimension: vi.fn(() => []),
  extractTradeByDimension: vi.fn(() => [])
}))

vi.mock('@/utils/cattle-global/extractors-extended', () => ({
  extractSlaughterByAge: vi.fn(() => []),
  extractSlaughterByEspecie: vi.fn(() => []),
  extractPesoCategoria: vi.fn(() => []),
  extractExportByMercado: vi.fn(() => []),
  extractExportByProducto: vi.fn(() => []),
  extractExportByExporter: vi.fn(() => []),
  extractExportEvolucion: vi.fn(() => []),
  extractFarmPrices: vi.fn(() => []),
  extractCanadaCropAcreage: vi.fn(() => []),
  extractCanadaSeedCrush: vi.fn(() => []),
  extractDairyAnnual: vi.fn(() => []),
  extractDairyByState: vi.fn(() => []),
  extractDairySupply: vi.fn(() => []),
  extractWholesalePrices: vi.fn(() => []),
  extractMeatStats: vi.fn(() => []),
  extractCattleFeeding: vi.fn(() => []),
  extractHeifersHerd: vi.fn(() => []),
  extractStateMeatProd: vi.fn(() => []),
  extractAusExportPriceIdx: vi.fn(() => []),
  extractNzSlaughterByType: vi.fn(() => []),
  extractEuroMeatProd: vi.fn(() => []),
  extractEuroMilk: vi.fn(() => []),
  extractSlaughterByEstablishment: vi.fn(() => []),
  extractSlaughterByEstablecimientoMes: vi.fn(() => []),
  extractPesoEspecie: vi.fn(() => []),
  extractSlaughterSerieFaena: vi.fn(() => []),
  extractMonthlyWeightsBovinos: vi.fn(() => []),
  extractWeeklySlaughterBovinos: vi.fn(() => []),
  extractWeeklyDressingGrafico: vi.fn(() => []),
  extractAnnualSlaughterByDept: vi.fn(() => []),
  extractSlaughterByDeptPivot: vi.fn(() => []),
  extractDairyMilkProd: vi.fn(() => []),
  extractDairySituation: vi.fn(() => []),
  extractFeederSupply: vi.fn(() => []),
  extractUsaSlaughterByYear: vi.fn(() => []),
  extractAusSlaughterVsMeat: vi.fn(() => ({ slaughter: { data: [] }, production: { data: [] } })),
  extractNzSlaughterByTypeAndArea: vi.fn(() => []),
  extractForagePriceUsd: vi.fn(() => []),
  extractForagePricePpi: vi.fn(() => []),
  extractUsaPdsi: vi.fn(() => []),
  extractComextTrade: vi.fn(() => []),
  extractNassCattleOnFeed: vi.fn(),
  extractEuroSlaughterByAge: vi.fn(() => []),
  extractEuroPriceIndex: vi.fn(() => []),
  extractEuroFatprot: vi.fn(() => []),
  extractEuroMilkPrice: vi.fn(() => []),
  extractEuroCropPrice: vi.fn(() => []),
  extractCanSlaughterByCategory: vi.fn(() => [])
}))

vi.mock('@/utils/cattle-global/country-aggregator-midstream', () => ({
  extractSlaughterDetail: vi.fn(() => []),
  extractWeekly: vi.fn(() => []),
  extractCountryPrices: vi.fn(() => []),
  extractMidstreamInventory: vi.fn(() => [])
}))

// Mock Agridata EU 提取器（country-aggregator.ts 顶部导入了此模块）
vi.mock('@/views/market-analysis/cattle-global/utils/extractors-agridata', () => ({
  extractAgridataLivePricesFromTables: vi.fn(() => []),
  extractAgridataCerealsFromTables: vi.fn(() => []),
  extractAgridataDairyFromTables: vi.fn(() => []),
  extractAgridataRawMilkFromTables: vi.fn(() => [])
}))

import {
  fetchCountryTables,
  fetchCrossSourceData,
  fetchAllPages
} from '@/utils/cattle-global/fetcher'
import { extractNassCattleOnFeed } from '@/utils/cattle-global/extractors-extended'

const mockFetchCountryTables = fetchCountryTables as ReturnType<typeof vi.fn>
const mockFetchCrossSourceData = fetchCrossSourceData as ReturnType<typeof vi.fn>
const mockFetchAllPages = fetchAllPages as ReturnType<typeof vi.fn>
const mockExtractNassCattleOnFeed = extractNassCattleOnFeed as ReturnType<typeof vi.fn>

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('aggregateCountryData', () => {
  beforeEach(() => {
    vi.clearAllMocks()

    // Default successful mocks
    mockFetchCountryTables.mockResolvedValue({
      data: {
        cepea_precos: [{ date: '2024-01', value: 250 }]
      },
      warnings: []
    })

    mockFetchCrossSourceData.mockResolvedValue({
      data: {
        fao_prices: [{ area: 'Brazil', year: 2024, value: 300 }]
      },
      errors: []
    })

    // 默认：USA nass_cattle_on_feed 全量拉取返回年度数据（1 行 × 2 列）
    mockFetchAllPages.mockResolvedValue({
      columns: [
        { name: 'year', type: 'INTEGER' },
        { name: 'value', type: 'REAL' }
      ],
      rows: [[2024, 12000000]],
      truncated: false,
      totalExpected: 1
    })

    // 默认：extractNassCattleOnFeed 从 allTables 中读取 nass_cattle_on_feed 并映射记录
    // （模拟真实 extractor 行为，便于验证"全量覆盖"是否生效）
    mockExtractNassCattleOnFeed.mockImplementation(
      (_countryId: string, tables: Record<string, any[]>) => {
        const t = tables['nass_cattle_on_feed'] ?? []
        return t.map((r) => ({
          year: Number(r.year),
          category: String(r.category ?? r.statisticcat_desc ?? 'INVENTORY'),
          value: Number(r.value),
          state: String(r.state ?? r.state_name ?? 'US TOTAL')
        }))
      }
    )
  })

  it('should return CountryAggregatedData with correct countryId', async () => {
    const result = await aggregateCountryData('brazil')

    expect(result).toBeDefined()
    expect(result.countryId).toBe('brazil')
    expect(result.warnings).toBeDefined()
    expect(Array.isArray(result.warnings)).toBe(true)
  })

  it('should call both fetchCountryTables and fetchCrossSourceData', async () => {
    await aggregateCountryData('brazil')

    expect(fetchCountryTables).toHaveBeenCalledTimes(1)
    expect(fetchCountryTables).toHaveBeenCalledWith('brazil', undefined)
    expect(fetchCrossSourceData).toHaveBeenCalledTimes(1)
    expect(fetchCrossSourceData).toHaveBeenCalledWith('brazil')
  })

  it('should return data structure with overview, price, production, midstream, trade sections', async () => {
    const result = await aggregateCountryData('brazil')

    expect(result.overview).toBeDefined()
    expect(result.overview.kpis).toBeDefined()
    expect(result.overview.priceTrend).toBeDefined()
    expect(result.overview.slaughterProduction).toBeDefined()
    expect(result.overview.inventory).toBeDefined()

    expect(result.price).toBeDefined()
    expect(result.production).toBeDefined()
    expect(result.midstream).toBeDefined()
    expect(result.trade).toBeDefined()
  })

  it('should include extended data section', async () => {
    const result = await aggregateCountryData('brazil')

    expect(result.extended).toBeDefined()
    // All extended fields should exist (even if empty arrays)
    expect(Object.keys(result.extended).length).toBeGreaterThan(0)
  })

  it('should merge warnings from both fetchers', async () => {
    mockFetchCountryTables.mockResolvedValue({
      data: {},
      warnings: ['Table cepea_precos truncated to 5000 rows']
    })

    mockFetchCrossSourceData.mockResolvedValue({
      data: {},
      errors: ['FAO data fetch timed out']
    })

    const result = await aggregateCountryData('brazil')

    expect(result.warnings).toContain('Table cepea_precos truncated to 5000 rows')
    expect(result.warnings).toContain('FAO data fetch timed out')
    expect(result.warnings).toHaveLength(2)
  })

  it('should handle fetchCountryTables error', async () => {
    mockFetchCountryTables.mockRejectedValue(new Error('Network error'))

    await expect(aggregateCountryData('brazil')).rejects.toThrow('Network error')
  })

  it('should handle fetchCrossSourceData error gracefully (reported in errors array)', async () => {
    mockFetchCrossSourceData.mockResolvedValue({
      data: {},
      errors: ['Cross source fetch failed: timeout']
    })

    const result = await aggregateCountryData('brazil')

    expect(result.warnings).toContain('Cross source fetch failed: timeout')
    // Should still succeed with country data
    expect(result.countryId).toBe('brazil')
  })

  it('should handle empty data tables', async () => {
    mockFetchCountryTables.mockResolvedValue({
      data: {},
      warnings: []
    })

    mockFetchCrossSourceData.mockResolvedValue({
      data: {},
      errors: []
    })

    const result = await aggregateCountryData('brazil')

    expect(result.countryId).toBe('brazil')
    expect(result.warnings).toEqual([])
  })

  it('should accept dateStart and dateEnd parameters', async () => {
    await aggregateCountryData('brazil', '2024-01-01', '2024-12-31')

    expect(fetchCountryTables).toHaveBeenCalledWith('brazil', expect.anything())
    expect(fetchCrossSourceData).toHaveBeenCalledWith('brazil')
  })

  it('should accept null dateStart and dateEnd', async () => {
    await aggregateCountryData('argentina', null, null)

    expect((result: any) => result.countryId).toBeDefined()
  })

  it('should work for different country IDs', async () => {
    const brazil = await aggregateCountryData('brazil')
    expect(brazil.countryId).toBe('brazil')

    const argentina = await aggregateCountryData('argentina')
    expect(argentina.countryId).toBe('argentina')

    const usa = await aggregateCountryData('usa')
    expect(usa.countryId).toBe('usa')
  })

  it('should have null weeklyDressing for non-uruguay countries', async () => {
    const result = await aggregateCountryData('brazil')
    expect(result.weeklyDressing).toBeNull()
  })

  // ── USA nass_cattle_on_feed 全量覆盖（数据周期 → x 轴窗口机制）──

  it('usa 分支：对 nass_cattle_on_feed 额外全量拉取（不带 dateRange）', async () => {
    // 模拟 fetchCountryTables 返回被年份过滤后的少量数据
    mockFetchCountryTables.mockResolvedValue({
      data: {
        nass_cattle_on_feed: [
          { year: 2024, category: 'INVENTORY', value: 300000, state: 'US TOTAL' }
        ],
        other_table: [{ year: 2023, value: 1 }]
      },
      warnings: []
    })
    mockFetchCrossSourceData.mockResolvedValue({ data: {}, errors: [] })

    const result = await aggregateCountryData('usa', '2020-01-01', '2024-12-31')

    // fetchAllPages 只针对 usa 的 nass_cattle_on_feed，且不传 dateRange（第 6 参 undefined）
    expect(mockFetchAllPages).toHaveBeenCalledTimes(1)
    expect(mockFetchAllPages).toHaveBeenCalledWith(
      'usa',
      'nass_cattle_on_feed',
      4,
      undefined,
      50000
    )
    expect(result.countryId).toBe('usa')
  })

  it('usa 分支：全量拉取结果覆盖被过滤数据（extended.nassCattleOnFeed 使用全量）', async () => {
    mockFetchCountryTables.mockResolvedValue({
      data: {
        nass_cattle_on_feed: [
          { year: 2024, category: 'INVENTORY', value: 300000, state: 'US TOTAL' }
        ]
      },
      warnings: []
    })
    mockFetchCrossSourceData.mockResolvedValue({ data: {}, errors: [] })
    mockFetchAllPages.mockResolvedValue({
      columns: [
        { name: 'year', type: 'INTEGER' },
        { name: 'value', type: 'REAL' },
        { name: 'statisticcat_desc', type: 'TEXT' },
        { name: 'state_name', type: 'TEXT' }
      ],
      rows: [
        [2010, 10000000, 'INVENTORY', 'US TOTAL'],
        [2011, 11000000, 'INVENTORY', 'US TOTAL'],
        [2012, 12000000, 'INVENTORY', 'US TOTAL']
      ],
      truncated: false,
      totalExpected: 3
    })

    const result = await aggregateCountryData('usa')

    // 全量 3 年数据已覆盖（而非被周期过滤的 1 年数据）
    const onFeed = result.extended?.nassCattleOnFeed ?? []
    expect(onFeed.length).toBe(3)
    expect(onFeed.map((p) => p.year)).toEqual([2010, 2011, 2012])
  })

  it('非 usa 国家：不触发 nass_cattle_on_feed 额外全量拉取（其他 11 国路径零改动）', async () => {
    await aggregateCountryData('brazil')
    await aggregateCountryData('argentina')

    expect(mockFetchAllPages).not.toHaveBeenCalled()
  })

  it('usa 分支：全量拉取失败时静默保留原数据，不抛错', async () => {
    mockFetchCountryTables.mockResolvedValue({
      data: {
        nass_cattle_on_feed: [
          { year: 2024, category: 'INVENTORY', value: 300000, state: 'US TOTAL' }
        ]
      },
      warnings: []
    })
    mockFetchCrossSourceData.mockResolvedValue({ data: {}, errors: [] })
    mockFetchAllPages.mockRejectedValue(new Error('network down'))

    // 不应抛错
    const result = await aggregateCountryData('usa')

    // 原（被过滤）数据保留
    const onFeed = result.extended?.nassCattleOnFeed ?? []
    expect(onFeed.length).toBe(1)
    expect(onFeed[0].year).toBe(2024)
  })

  it('usa 分支：全量拉取返回空时保留原数据，不覆盖为空', async () => {
    mockFetchCountryTables.mockResolvedValue({
      data: {
        nass_cattle_on_feed: [
          { year: 2024, category: 'INVENTORY', value: 300000, state: 'US TOTAL' }
        ]
      },
      warnings: []
    })
    mockFetchCrossSourceData.mockResolvedValue({ data: {}, errors: [] })
    mockFetchAllPages.mockResolvedValue({
      columns: [
        { name: 'year', type: 'INTEGER' },
        { name: 'value', type: 'REAL' }
      ],
      rows: [],
      truncated: false,
      totalExpected: 0
    })

    const result = await aggregateCountryData('usa')

    const onFeed = result.extended?.nassCattleOnFeed ?? []
    expect(onFeed.length).toBe(1)
    expect(onFeed[0].year).toBe(2024)
  })
})
