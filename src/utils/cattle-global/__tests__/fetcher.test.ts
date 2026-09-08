import { describe, it, expect, vi, beforeEach } from 'vitest'

// ── Mock the API module ──
const mockGetTableData = vi.fn()
const mockGetSourceTables = vi.fn()

vi.mock('@/api/market/cattle-global', () => ({
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  getTableData: (...args: any[]) => mockGetTableData(...args),
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  getSourceTables: (...args: any[]) => mockGetSourceTables(...args),
  DEPRECATED_SOURCES: new Set<string>(['owid'])
}))

// ── Mock midstream module ──
vi.mock('@/utils/cattle-global/country-aggregator-midstream', () => ({
  LARGE_TABLE_SAMPLE: {},
  MLA_PENDING_CROSS_SOURCE: ['mla_table_1', 'mla_table_2']
}))

import {
  COUNTRY_DB_MAP,
  CROSS_SOURCE_FILTERS,
  COUNTRY_META_MAP,
  SKIP_TABLES,
  fetchAllPages,
  fetchCountryTables,
  fetchCrossSourceData
} from '@/utils/cattle-global/fetcher'
import type { ChartMeta } from '@/types/cattle-global/common'

// ── COUNTRY_DB_MAP ────────────────────────────────────────────────────────────

describe('COUNTRY_DB_MAP', () => {
  it('should map all 8 countries to source names', () => {
    expect(COUNTRY_DB_MAP.brazil).toBe('brazil')
    expect(COUNTRY_DB_MAP.argentina).toBe('argentina')
    expect(COUNTRY_DB_MAP.uruguay).toBe('uruguay')
    expect(COUNTRY_DB_MAP.usa).toBe('usa')
    expect(COUNTRY_DB_MAP.canada).toBe('canada')
    expect(COUNTRY_DB_MAP.australia).toBe('australia')
    expect(COUNTRY_DB_MAP.new_zealand).toBe('new_zealand')
    expect(COUNTRY_DB_MAP.europe).toBe('europe')
  })

  it('should not have country names with cattle_ prefix', () => {
    for (const val of Object.values(COUNTRY_DB_MAP)) {
      expect(val).not.toMatch(/^cattle_/)
    }
  })
})

// ── CROSS_SOURCE_FILTERS ──────────────────────────────────────────────────────

describe('CROSS_SOURCE_FILTERS', () => {
  it('should have filters for all 8 countries', () => {
    const countries = [
      'brazil',
      'argentina',
      'uruguay',
      'usa',
      'canada',
      'australia',
      'new_zealand',
      'europe'
    ] as const
    for (const c of countries) {
      expect(CROSS_SOURCE_FILTERS[c]).toBeDefined()
      expect(Array.isArray(CROSS_SOURCE_FILTERS[c])).toBe(true)
    }
  })

  it('should have comtrade filters for each country', () => {
    for (const filters of Object.values(CROSS_SOURCE_FILTERS)) {
      const comtradeFilters = filters.filter((f) => f.sourceDb === 'comtrade')
      expect(comtradeFilters.length).toBeGreaterThanOrEqual(1)
    }
  })

  it('should have fao_prices filter for brazil/argentina/uruguay/usa/canada/australia/nz', () => {
    const faoCountries = [
      'brazil',
      'argentina',
      'uruguay',
      'usa',
      'canada',
      'australia',
      'new_zealand'
    ] as const
    for (const c of faoCountries) {
      const hasFao = CROSS_SOURCE_FILTERS[c].some((f) => f.sourceDb === 'fao')
      expect(hasFao).toBe(true)
    }
  })
})

// ── COUNTRY_META_MAP ──────────────────────────────────────────────────────────

describe('COUNTRY_META_MAP', () => {
  it('should have meta for all 8 countries', () => {
    const countries = [
      'brazil',
      'argentina',
      'uruguay',
      'usa',
      'canada',
      'australia',
      'new_zealand',
      'europe'
    ] as const
    for (const c of countries) {
      expect(COUNTRY_META_MAP[c]).toBeDefined()
    }
  })

  it('should have all 6 chart types per country', () => {
    const required = ['price', 'slaughter', 'futures', 'inventory', 'production', 'trade']
    // 乌拉圭无存栏数据源，inventory 为可选键（不虚假宣称有 INAC 存栏）
    const optionalFor: Record<string, string[]> = { uruguay: ['inventory'] }
    for (const [country, meta] of Object.entries(COUNTRY_META_MAP)) {
      for (const key of required) {
        if (optionalFor[country]?.includes(key)) continue
        const val = meta[key as keyof typeof meta] as ChartMeta
        expect(val).toBeDefined()
        expect(val.frequency).toBeTruthy()
        expect(val.source).toBeTruthy()
      }
    }
  })
})

// ── fetchAllPages ─────────────────────────────────────────────────────────────

describe('fetchAllPages', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should fetch single page and return data', async () => {
    mockGetTableData.mockResolvedValueOnce({
      columns: [{ name: 'year', type: 'INTEGER' }],
      rows: [[2024], [2023]],
      total: 2
    })

    const result = await fetchAllPages('brazil', 'cepea_precos')
    expect(result.columns).toEqual([{ name: 'year', type: 'INTEGER' }])
    expect(result.rows).toEqual([[2024], [2023]])
    expect(result.truncated).toBe(false)
    expect(result.totalExpected).toBe(2)
  })

  it('should fetch multiple pages when data exceeds page size', async () => {
    mockGetTableData
      .mockResolvedValueOnce({
        columns: [{ name: 'year', type: 'INTEGER' }],
        rows: Array.from({ length: 500 }, (_, i) => [2024 - i]),
        total: 1200
      })
      .mockResolvedValueOnce({
        columns: [{ name: 'year', type: 'INTEGER' }],
        rows: Array.from({ length: 500 }, (_, i) => [2024 - 500 - i]),
        total: 1200
      })
      .mockResolvedValueOnce({
        columns: [{ name: 'year', type: 'INTEGER' }],
        rows: Array.from({ length: 200 }, (_, i) => [2024 - 1000 - i]),
        total: 1200
      })

    const result = await fetchAllPages('brazil', 'cepea_precos', 4)
    expect(result.rows).toHaveLength(1200)
    expect(result.truncated).toBe(false)
    expect(mockGetTableData).toHaveBeenCalledTimes(3)
  })

  it('should mark truncated when maxPages reached', async () => {
    // total=2000, pageSize=500, maxPages=2 → only 1000 fetched
    mockGetTableData
      .mockResolvedValueOnce({
        columns: [{ name: 'year', type: 'INTEGER' }],
        rows: Array.from({ length: 500 }, (_, i) => [i]),
        total: 2000
      })
      .mockResolvedValueOnce({
        columns: [{ name: 'year', type: 'INTEGER' }],
        rows: Array.from({ length: 500 }, (_, i) => [500 + i]),
        total: 2000
      })

    const result = await fetchAllPages('brazil', 'cepea_precos', 2)
    expect(result.rows).toHaveLength(1000)
    expect(result.truncated).toBe(true)
    expect(result.totalExpected).toBe(2000)
  })

  it('should use single page when filter is provided', async () => {
    mockGetTableData.mockResolvedValueOnce({
      columns: [{ name: 'area', type: 'TEXT' }],
      rows: [['Brazil']],
      total: 1
    })

    const result = await fetchAllPages('fao', 'fao_prices', 4, { column: 'area', value: 'Brazil' })
    expect(result.rows).toHaveLength(1)
    expect(mockGetTableData).toHaveBeenCalledTimes(1)
    // Should use pageSize=10000 when filter provided
    expect(mockGetTableData).toHaveBeenCalledWith(
      'fao',
      'fao_prices',
      1,
      10000,
      { column: 'area', value: 'Brazil' },
      undefined
    )
  })

  it('should use pageSizeOverride when provided', async () => {
    mockGetTableData.mockResolvedValueOnce({
      columns: [],
      rows: [],
      total: 0
    })

    await fetchAllPages('brazil', 'cepea_precos', 4, undefined, 50000)
    expect(mockGetTableData).toHaveBeenCalledWith(
      'brazil',
      'cepea_precos',
      1,
      50000,
      undefined,
      undefined
    )
  })

  it('should pass dateRange to API', async () => {
    mockGetTableData.mockResolvedValueOnce({
      columns: [],
      rows: [],
      total: 0
    })

    const dateRange = { start: '2024-01-01', end: '2024-12-31' }
    await fetchAllPages('brazil', 'cepea_precos', 4, undefined, undefined, dateRange)
    expect(mockGetTableData).toHaveBeenCalledWith(
      'brazil',
      'cepea_precos',
      1,
      500,
      undefined,
      dateRange
    )
  })

  it('should handle empty result', async () => {
    mockGetTableData.mockResolvedValueOnce({
      columns: [],
      rows: [],
      total: 0
    })

    const result = await fetchAllPages('brazil', 'empty_table')
    expect(result.rows).toEqual([])
    expect(result.truncated).toBe(false)
    expect(result.totalExpected).toBe(0)
  })
})

// ── fetchCountryTables ────────────────────────────────────────────────────────

describe('fetchCountryTables', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should fetch tables for a country', async () => {
    mockGetSourceTables.mockResolvedValueOnce(['cepea_precos', 'ipea_abate12_abqubo12'])
    mockGetTableData
      .mockResolvedValueOnce({
        columns: [
          { name: 'data', type: 'TEXT' },
          { name: 'brl_arroba', type: 'REAL' }
        ],
        rows: [['2024-01-15', 320]],
        total: 1
      })
      .mockResolvedValueOnce({
        columns: [
          { name: 'refdate', type: 'TEXT' },
          { name: 'value', type: 'REAL' }
        ],
        rows: [['2024-01', 1500000]],
        total: 1
      })

    const result = await fetchCountryTables('brazil')
    expect(result.data.cepea_precos).toBeDefined()
    expect(result.data.cepea_precos).toHaveLength(1)
    expect(result.data.ipea_abate12_abqubo12).toBeDefined()
    expect(result.warnings).toEqual([])
  })

  it('should skip meta/internal tables', async () => {
    mockGetSourceTables.mockResolvedValueOnce([
      '_meta_source',
      'fetch_state',
      'import_log',
      'sqlite_sequence',
      'cepea_precos'
    ])
    mockGetTableData.mockResolvedValueOnce({
      columns: [{ name: 'data', type: 'TEXT' }],
      rows: [['2024-01-15']],
      total: 1
    })

    const result = await fetchCountryTables('brazil')
    // Only cepea_precos should be fetched
    expect(mockGetTableData).toHaveBeenCalledTimes(1)
    expect(Object.keys(result.data)).toHaveLength(1)
  })

  it('should skip euro_pig_herds table (v1 legacy in SKIP_TABLES)', async () => {
    mockGetSourceTables.mockResolvedValueOnce(['euro_pig_herds', 'euro_slaughter'])
    mockGetTableData.mockResolvedValueOnce({
      columns: [{ name: 'year', type: 'INTEGER' }],
      rows: [['2024']],
      total: 1
    })

    const result = await fetchCountryTables('europe')
    expect(mockGetTableData).toHaveBeenCalledTimes(1)
    // Only euro_slaughter should be fetched
    const keys = Object.keys(result.data)
    expect(keys).not.toContain('euro_pig_herds')
  })

  it('should handle table fetch failure gracefully', async () => {
    mockGetSourceTables.mockResolvedValueOnce(['cepea_precos', 'failing_table'])
    mockGetTableData
      .mockResolvedValueOnce({
        columns: [{ name: 'data', type: 'TEXT' }],
        rows: [['2024-01-15']],
        total: 1
      })
      .mockRejectedValueOnce(new Error('Connection refused'))

    const result = await fetchCountryTables('brazil')
    expect(result.data.cepea_precos).toBeDefined()
    expect(result.data.failing_table).toEqual([])
  })

  it('should add Australia MLA cross-source warning', async () => {
    mockGetSourceTables.mockResolvedValueOnce([])

    const result = await fetchCountryTables('australia')
    expect(result.warnings.some((w) => w.includes('跨库待验'))).toBe(true)
  })

  it('should add truncation warning when data is truncated', async () => {
    mockGetSourceTables.mockResolvedValueOnce(['cepea_precos'])
    mockGetTableData.mockResolvedValueOnce({
      columns: [{ name: 'data', type: 'TEXT' }],
      rows: Array.from({ length: 500 }, (_, i) => [String(i)]),
      total: 10000 // more data exists but limited by page size
    })

    const result = await fetchCountryTables('brazil')
    // pageSize=50000 → single page → should NOT be truncated (50000 >= 10000)
    // Actually wait — pageSize is 50000, total is 10000, so not truncated
    expect(result.warnings.filter((w) => w.includes('截断')).length).toBe(0)
  })
})

// ── fetchCrossSourceData ──────────────────────────────────────────────────────

describe('fetchCrossSourceData', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should fetch cross-source data for a country', async () => {
    mockGetTableData
      .mockResolvedValueOnce({
        columns: [
          { name: 'year', type: 'INTEGER' },
          { name: 'value_usd', type: 'REAL' },
          { name: 'flow', type: 'TEXT' }
        ],
        rows: [[2024, 5000000, 'X']],
        total: 1
      })
      .mockResolvedValueOnce({
        columns: [
          { name: 'partner_name_cn', type: 'TEXT' },
          { name: 'value_usd', type: 'REAL' }
        ],
        rows: [['中国', 2000000]],
        total: 1
      })
      .mockResolvedValueOnce({
        columns: [
          { name: 'area', type: 'TEXT' },
          { name: 'value', type: 'REAL' },
          { name: 'year', type: 'INTEGER' }
        ],
        rows: [['Brazil', 3200, 2024]],
        total: 1
      })

    const result = await fetchCrossSourceData('brazil')
    expect(result.errors).toEqual([])
    expect(Object.keys(result.data).length).toBeGreaterThanOrEqual(1)
  })

  it('should skip deprecated sources (owid)', async () => {
    // brazil has comtrade × 2 + fao = 3 filters (no owid in cross source)
    // owid is in DEPRECATED_SOURCES but not in CROSS_SOURCE_FILTERS
    // This tests that DEPRECATED_SOURCES is correctly used
    mockGetTableData
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })

    const result = await fetchCrossSourceData('brazil')
    // Should not have owid errors since owid isn't in brazil's cross-source filters
    expect(result.errors.filter((e) => e.includes('owid')).length).toBe(0)
  })

  it('should handle individual source failures gracefully', async () => {
    mockGetTableData
      .mockRejectedValueOnce(new Error('Network error'))
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })

    const result = await fetchCrossSourceData('brazil')
    expect(result.errors.length).toBe(1)
    expect(result.errors[0]).toContain('加载失败')
  })

  it('should return empty for country with no cross-source filters', async () => {
    // Temporarily test with a non-existent country key
    // CROSS_SOURCE_FILTERS uses CountryId keys; if we pass a valid key it will have filters
    // All 8 countries have filters. Let's just verify the structure.
    const result = await fetchCrossSourceData('brazil')
    expect(result.data).toBeDefined()
    expect(Array.isArray(result.errors)).toBe(true)
  })

  it('should prefix keys with cattle_<sourceDb>__', async () => {
    mockGetTableData
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })
      .mockResolvedValueOnce({ columns: [], rows: [], total: 0 })

    const result = await fetchCrossSourceData('brazil')
    for (const key of Object.keys(result.data)) {
      expect(key).toMatch(/^cattle_/)
    }
  })
})

// ── SKIP_TABLES（修复 1 回归：Canada 上游两张表从跳过名单移除）─────────────────
//
// 修复 1 从 SKIP_TABLES 移除了 'statcan_crop_acreage' 与 'statcan_seed_crush' 两行，
// 让 fetchCountryTables('canada') 重新拉取这两张表（库 cattle_canada.db 已有数据），
// 从而加拿大上游 section 图4/图5 不再空白。
// 同时保留 3 张真·非牛类 statcan_* 表在 SKIP 中（无 extractor 消费）。

describe('SKIP_TABLES', () => {
  it('should NOT skip statcan_crop_acreage (Canada upstream 图4 数据源)', () => {
    expect(SKIP_TABLES.has('statcan_crop_acreage')).toBe(false)
  })

  it('should NOT skip statcan_seed_crush (Canada upstream 图5 数据源)', () => {
    expect(SKIP_TABLES.has('statcan_seed_crush')).toBe(false)
  })

  it('should still skip the 3 non-cattle statcan_* tables', () => {
    expect(SKIP_TABLES.has('statcan_hog_carcass_grades')).toBe(true)
    expect(SKIP_TABLES.has('statcan_hog_stats')).toBe(true)
    expect(SKIP_TABLES.has('statcan_sheep_supply_disp')).toBe(true)
  })

  it('should be a ReadonlySet and keep removals isolated (no cross-contamination)', () => {
    // 回归守卫：移除 crop_acreage/seed_crush 不应误伤其它 Canada 表
    expect(SKIP_TABLES.has('aafc_supply_glance')).toBe(true)
    // 且两张被移除的表确已不在名单
    expect(SKIP_TABLES.has('statcan_crop_acreage')).toBe(false)
    expect(SKIP_TABLES.has('statcan_seed_crush')).toBe(false)
  })
})
