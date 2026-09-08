import { describe, it, expect, vi, beforeEach } from 'vitest'
import { aggregateCountryData } from '@/utils/cattle-global/country-aggregator'

// ── Mock 底层数据获取模块 ──────────────────────────────────────────────────────

vi.mock('@/utils/cattle-global/fetcher', () => ({
  fetchCountryTables: vi.fn(),
  fetchCrossSourceData: vi.fn(),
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
    },
    canada: {
      price: { label: '价格', unit: 'CAD/头' },
      slaughter: { label: '屠宰量', unit: '头' },
      inventory: { label: '存栏量', unit: '头' },
      production: { label: '产量', unit: '吨' },
      trade: { label: '贸易', unit: '吨' },
      futures: { label: '期货', unit: 'CAD' }
    }
  }
}))

vi.mock('@/utils/cattle-global/date-filter', () => ({
  filterByDateRange: vi.fn((data, _start, _end, _key) => {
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
  extractComextFoodTrade: vi.fn(() => []),
  extractEuroBeefTrade: vi.fn(() => []),
  extractNassCattleOnFeed: vi.fn(() => []),
  extractEuroSlaughterByAge: vi.fn(() => []),
  extractEuroPriceIndex: vi.fn(() => []),
  extractEuroFatprot: vi.fn(() => []),
  extractEuroMilkPrice: vi.fn(() => []),
  extractEuroCropPrice: vi.fn(() => []),
  extractIneIpc: vi.fn(() => []),
  extractEquinosPrice: vi.fn(() => []),
  extractRheBovinos: vi.fn(() => []),
  extractRheOvinos: vi.fn(() => []),
  extractCueroPrice: vi.fn(() => []),
  extractGanadoEnPieExport: vi.fn(() => []),
  extractMinoristaPrice: vi.fn(() => []),
  extractCanSlaughterByCategory: vi.fn(() => []),
  extractCanWeeklySlaughter: vi.fn(() => []),
  extractEuroMeatBalance: vi.fn(() => ({
    has: false,
    latestYear: null,
    eu27Trend: [],
    eu27TrendTonne: [],
    topStates: []
  }))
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

import { fetchCountryTables, fetchCrossSourceData } from '@/utils/cattle-global/fetcher'
import {
  extractCanadaCropAcreage,
  extractCanadaSeedCrush
} from '@/utils/cattle-global/extractors-extended'

const mockFetchCountryTables = fetchCountryTables as ReturnType<typeof vi.fn>
const mockFetchCrossSourceData = fetchCrossSourceData as ReturnType<typeof vi.fn>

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

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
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

  // ── 修复 1 回归：Canada 上游 statcan_crop_acreage / statcan_seed_crush 数据通路 ──
  // 验证：当 fetchCountryTables('canada') 返回带 GEO:'Canada' 的这两张表样本行时，
  // 聚合结果 result.extended.canadaCropAcreage / canadaSeedCrush 能产出非空 series。
  // 用 vi.importActual 拿真实 extractor 实现替换默认 mock（默认返回 []），验证真实解析逻辑。
  it('should produce non-empty canadaCropAcreage / canadaSeedCrush from real sample rows (fix #1 data path)', async () => {
    // 用真实 extractor 替换被 mock 为 [] 的两条 Canada 上游 extractor
    const actualExt = (await vi.importActual(
      '@/utils/cattle-global/extractors-extended'
    )) as typeof import('@/utils/cattle-global/extractors-extended')
    vi.mocked(extractCanadaCropAcreage).mockImplementation(actualExt.extractCanadaCropAcreage)
    vi.mocked(extractCanadaSeedCrush).mockImplementation(actualExt.extractCanadaSeedCrush)

    // 饲料作物种植面积：Corn / Soybeans 各 6 年（GEO=Canada, Seeded area (acres)）
    const cropAcreageRows = []
    for (const crop of ['Corn', 'Soybeans']) {
      for (let y = 2017; y <= 2022; y++) {
        cropAcreageRows.push({
          GEO: 'Canada',
          Type_of_crop: crop,
          Harvest_disposition: 'Seeded area (acres)',
          REF_DATE: String(y),
          value: crop === 'Corn' ? 3500000 + (y - 2017) * 100000 : 5000000 + (y - 2017) * 100000
        })
      }
    }

    // 种子压榨量：Canola 连续 12 年（GEO=Canada, Process=Seed crushed, value≠0）
    const seedCrushRows = Array.from({ length: 12 }, (_, i) => ({
      GEO: 'Canada',
      Commodity: 'Canola',
      Process: 'Seed crushed',
      REF_DATE: String(2017 + i),
      value: 9000000 + i * 100000
    }))

    mockFetchCountryTables.mockResolvedValue({
      data: {
        statcan_crop_acreage: cropAcreageRows,
        statcan_seed_crush: seedCrushRows
      },
      warnings: []
    })
    mockFetchCrossSourceData.mockResolvedValue({ data: {}, errors: [] })

    const result = await aggregateCountryData('canada')

    // ── 图4：饲料作物种植面积 ──
    const crop = result.extended.canadaCropAcreage
    expect(Array.isArray(crop)).toBe(true)
    expect(crop.length).toBeGreaterThan(0)
    // 真实 extractor 应解析出 Corn / Soybeans 两条线，每条 6 个点
    const cropNames = crop.map((s: { name: string }) => s.name)
    expect(cropNames).toContain('Corn')
    expect(cropNames).toContain('Soybeans')
    const cornSeries = crop.find((s: { name: string }) => s.name === 'Corn')
    expect(cornSeries).toBeDefined()
    expect(cornSeries!.data.length).toBe(6)
    expect(cornSeries!.unit).toBe('英亩')

    // ── 图5：种子压榨量 ──
    const crush = result.extended.canadaSeedCrush
    expect(Array.isArray(crush)).toBe(true)
    expect(crush.length).toBeGreaterThan(0)
    expect(crush[0].name).toBe('Canola')
    expect(crush[0].data.length).toBeGreaterThanOrEqual(12)
    expect(crush[0].unit).toBe('吨')
  })
})
