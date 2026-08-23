import { describe, it, expect, vi } from 'vitest'

// Mock API modules to avoid import chain issues
vi.mock('@/api/market/market-data', () => ({
  getProducts: vi.fn().mockResolvedValue({ data: [{ 更新时间: '2025-01-01', 价格_元_吨: 42000 }] })
}))
vi.mock('@/api/beef/beefo-data', () => ({
  getBeefoChinaProducts: vi.fn().mockResolvedValue({ data: [{ date: '2025-01-01', 价格: 38.5 }] })
}))
// 修正：适配器实际从 @/api/market/market-price 导入 getMarketPrices，
// 从 @/api/market/macro-data 导入 getMacroData（而非旧路径 @/api/other/mooket-data）
vi.mock('@/api/market/market-price', () => ({
  getMarketPrices: vi
    .fn()
    .mockResolvedValue({ data: [{ date: '2025-01-01', price: 42.3, currency_type: 'USD' }] })
}))
vi.mock('@/api/market/macro-data', () => ({
  getMacroData: vi
    .fn()
    .mockResolvedValue({ data: [{ date: '2025-01-01', metric_value: 105.2, unit: '万吨' }] })
}))
vi.mock('@/api/market/market-insight', () => ({
  getMarketInsightHistoryTable: vi.fn().mockResolvedValue({
    error: null,
    data: { rows: [{ date: '2025-01', value: 50000 }], footer_meta: { unit: '吨' } }
  })
}))

import type { DataSourceAdapter } from '@/utils/market/data-source-adapter'
import {
  generateCombinations,
  getAdapter,
  DATA_SOURCE_ADAPTERS,
  MOOKET_ADAPTERS
} from '@/utils/market/data-source-adapter'

// ─── Helpers ────────────────────────────────────────────────────────────────
const makeAdapter = (overrides: Partial<DataSourceAdapter> = {}): DataSourceAdapter => ({
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  key: 'test' as any,
  label: 'Test',
  loadData: async () => ({ data: [] }),
  getDate: () => '',
  getPrice: () => 0,
  dimensions: [],
  filterFieldKeys: [],
  ...overrides
})

const processOptions = (options: string[], _mapEmpty?: boolean): (string | null)[] => {
  return options.map((v) => (v === '__ALL__' ? null : v))
}

// ─── generateCombinations ───────────────────────────────────────────────────
describe('generateCombinations', () => {
  it('should return empty array when no dimensions have selections', () => {
    const adapter = makeAdapter({
      dimensions: [{ fieldKey: 'cat', labelName: '分类' }]
    })
    // selectedValues has no entry for 'cat'
    const result = generateCombinations(adapter, {}, processOptions)
    expect(result).toEqual([])
  })

  it('should return empty array when all selections are empty arrays', () => {
    const adapter = makeAdapter({
      dimensions: [{ fieldKey: 'cat', labelName: '分类' }]
    })
    const result = generateCombinations(adapter, { cat: [] }, processOptions)
    expect(result).toEqual([])
  })

  it('should generate one combination for single dimension, single value', () => {
    const adapter = makeAdapter({
      dimensions: [{ fieldKey: 'cat', labelName: '分类' }],
      filterFieldKeys: ['cat']
    })
    const result = generateCombinations(adapter, { cat: ['A'] }, processOptions)
    expect(result).toHaveLength(1)
    expect(result[0].filters).toEqual({ cat: 'A' })
    expect(result[0].label).toBe('分类:A')
  })

  it('should treat __ALL__ as null (no filter)', () => {
    const adapter = makeAdapter({
      dimensions: [{ fieldKey: 'cat', labelName: '分类' }]
    })
    const result = generateCombinations(adapter, { cat: ['__ALL__'] }, processOptions)
    expect(result[0].filters).toEqual({ cat: null })
    expect(result[0].label).toBe('全部数据')
  })

  it('should generate cartesian product for two dimensions', () => {
    const adapter = makeAdapter({
      dimensions: [
        { fieldKey: 'cat', labelName: '分类' },
        { fieldKey: 'type', labelName: '类型' }
      ]
    })
    const result = generateCombinations(adapter, { cat: ['A', 'B'], type: ['X'] }, processOptions)
    expect(result).toHaveLength(2)
    expect(result[0].filters).toEqual({ cat: 'A', type: 'X' })
    expect(result[1].filters).toEqual({ cat: 'B', type: 'X' })
  })

  it('should generate labels with pipe separator for multi-dimension', () => {
    const adapter = makeAdapter({
      dimensions: [
        { fieldKey: 'cat', labelName: '分类' },
        { fieldKey: 'type', labelName: '类型' }
      ]
    })
    const result = generateCombinations(adapter, { cat: ['A'], type: ['B'] }, processOptions)
    expect(result[0].label).toBe('分类:A | 类型:B')
  })

  it('should not include null values in label', () => {
    const adapter = makeAdapter({
      dimensions: [
        { fieldKey: 'cat', labelName: '分类' },
        { fieldKey: 'type', labelName: '类型' }
      ]
    })
    const result = generateCombinations(adapter, { cat: ['__ALL__'], type: ['B'] }, processOptions)
    expect(result[0].label).toBe('类型:B')
  })

  it('should use "(空白)" in label for empty/null values', () => {
    // __EMPTY__ becomes '' (empty string) so `value || '(空白)'` produces the label
    const processWithMapEmpty = (options: string[], _mapEmpty?: boolean): (string | null)[] => {
      return options.map((v) => {
        if (v === '__ALL__') return null
        if (v === '__EMPTY__') return ''
        return v
      })
    }
    const adapter = makeAdapter({
      dimensions: [{ fieldKey: 'origin', labelName: '产地', mapEmpty: true }]
    })
    const result = generateCombinations(adapter, { origin: ['__EMPTY__'] }, processWithMapEmpty)
    expect(result[0].label).toBe('产地:(空白)')
  })

  it('should handle no matching selections gracefully', () => {
    const adapter = makeAdapter({
      dimensions: [{ fieldKey: 'cat', labelName: '分类' }]
    })
    // selectedValues has 'other' which is not a dimension → hasAnySelection is false
    const result = generateCombinations(adapter, { other: ['A'] }, processOptions)
    expect(result).toEqual([])
  })
})

// ─── getAdapter ────────────────────────────────────────────────────────────
describe('getAdapter', () => {
  it('should return mooket macro adapter for mooket + isMacroMode', () => {
    const adapter = getAdapter({ dataSource: 'mooket', mooket: { isMacroMode: true } })
    expect(adapter).toBeDefined()
    expect(adapter.key).toBe('mooket')
    expect(adapter.label).toBe('牧集-宏观')
  })

  it('should return mooket price adapter for mooket without macro mode', () => {
    const adapter = getAdapter({ dataSource: 'mooket' })
    expect(adapter).toBeDefined()
    expect(adapter.key).toBe('mooket')
    expect(adapter.label).toBe('牧集-价格')
  })

  it('should return mooket price adapter when isMacroMode is false', () => {
    const adapter = getAdapter({ dataSource: 'mooket', mooket: { isMacroMode: false } })
    expect(adapter.label).toBe('牧集-价格')
  })

  it('should return roujiaosuo adapter', () => {
    const adapter = getAdapter({ dataSource: 'roujiaosuo' })
    expect(adapter.key).toBe('roujiaosuo')
    expect(adapter.label).toBe('肉交所')
  })

  it('should return beefo adapter', () => {
    const adapter = getAdapter({ dataSource: 'beefo' })
    expect(adapter.key).toBe('beefo')
    expect(adapter.label).toBe('必孚')
  })

  it('should return import-data adapter', () => {
    const adapter = getAdapter({ dataSource: 'import-data' })
    expect(adapter.key).toBe('import-data')
    expect(adapter.label).toBe('牛肉进口')
  })
})

// ─── Adapter Accessor Functions ───────────────────────────────────────────────
describe('adapter accessor functions', () => {
  describe('roujiaosuo adapter', () => {
    const adapter = DATA_SOURCE_ADAPTERS.roujiaosuo

    it('should get date from 更新时间', () => {
      expect(adapter.getDate({ 更新时间: '2025-01-01', date: '2025-02-02' })).toBe('2025-01-01')
      expect(adapter.getDate({ date: '2025-02-02' })).toBe('2025-02-02')
      expect(adapter.getDate({})).toBe('')
    })

    it('should get price from 价格_元_吨', () => {
      expect(adapter.getPrice({ 价格_元_吨: 42000 })).toBe(42000)
      expect(adapter.getPrice({ 价格_元_吨: null })).toBe(null)
    })

    it('should return unit 元/千克', () => {
      expect(adapter.getUnit!([{ 更新时间: 'x' }])).toBe('元/千克')
    })

    it('should load data via API', async () => {
      const result = await adapter.loadData({})
      expect(result.data).toHaveLength(1)
      expect(result.data[0].更新时间).toBe('2025-01-01')
    })
  })

  describe('beefo adapter', () => {
    const adapter = DATA_SOURCE_ADAPTERS.beefo

    it('should get date from date field', () => {
      expect(adapter.getDate({ date: '2025-01-01', 更新时间: '2025-02' })).toBe('2025-01-01')
      expect(adapter.getDate({ 更新时间: '2025-02' })).toBe('2025-02')
      expect(adapter.getDate({})).toBe('')
    })

    it('should get price from 价格 or spot_price', () => {
      expect(adapter.getPrice({ 价格: 38.5 })).toBe(38.5)
      expect(adapter.getPrice({ spot_price: 42.0 })).toBe(42.0)
      expect(adapter.getPrice({ 价格: 38.5, spot_price: 42.0 })).toBe(38.5) // 价格 first
      expect(adapter.getPrice({})).toBe(undefined)
    })

    it('should get unit from currency_type/价格单位/price_unit', () => {
      expect(adapter.getUnit!([{ currency_type: '美元/千克' }])).toBe('美元/千克')
      expect(adapter.getUnit!([{ 价格单位: '元/吨' }])).toBe('元/吨')
      expect(adapter.getUnit!([{ price_unit: 'USD/kg' }])).toBe('USD/kg')
      expect(adapter.getUnit!([{ x: 1 }])).toBe('元/千克') // default fallback
      expect(adapter.getUnit!([])).toBe('元/千克') // empty array fallback
    })

    it('should load data via API', async () => {
      const result = await adapter.loadData({})
      expect(result.data).toHaveLength(1)
      expect(result.data[0].date).toBe('2025-01-01')
    })
  })

  describe('mooket price adapter', () => {
    const adapter = MOOKET_ADAPTERS.price

    it('should get date from date or 更新时间', () => {
      expect(adapter.getDate({ date: '2025-01-01' })).toBe('2025-01-01')
      expect(adapter.getDate({ 更新时间: '2025-02' })).toBe('2025-02')
      expect(adapter.getDate({})).toBe('')
    })

    it('should get price from price or 价格', () => {
      expect(adapter.getPrice({ price: 42.3 })).toBe(42.3)
      expect(adapter.getPrice({ 价格: 38.0 })).toBe(38.0)
      expect(adapter.getPrice({ price: 42.3, 价格: 38.0 })).toBe(42.3) // price first
      expect(adapter.getPrice({})).toBe(0)
    })

    it('should get unit mapped from currency_type ISO code', () => {
      expect(adapter.getUnit!([{ currency_type: 'USD' }])).toBe('美元/千克')
      expect(adapter.getUnit!([{ currency_type: 'CNY' }])).toBe('元/千克')
      expect(adapter.getUnit!([{ currency_type: 'BRL' }])).toBe('雷亚尔/千克')
      expect(adapter.getUnit!([{ currency_type: 'AUD' }])).toBe('澳元/千克')
      expect(adapter.getUnit!([{ currency_type: 'ARS' }])).toBe('阿根廷比索/千克')
      expect(adapter.getUnit!([{ currency_type: 'EUR' }])).toBe('欧元/千克')
      expect(adapter.getUnit!([{ currency_type: 'XXX' }])).toBe('XXX/千克') // fallback to raw/千克
      expect(adapter.getUnit!([{}])).toBe('/千克') // empty currency_type → raw=''
      expect(adapter.getUnit!([])).toBe('元/千克') // empty array
    })

    it('should load data via API', async () => {
      const result = await adapter.loadData({})
      expect(result.data).toHaveLength(1)
      expect(result.data[0].price).toBe(42.3)
    })
  })

  describe('mooket macro adapter', () => {
    const adapter = MOOKET_ADAPTERS.macro

    it('should get date from date or 更新时间', () => {
      expect(adapter.getDate({ date: '2025-01-01' })).toBe('2025-01-01')
      expect(adapter.getDate({ 更新时间: '2025-02' })).toBe('2025-02')
      expect(adapter.getDate({})).toBe('')
    })

    it('should get price (metric_value) from metric_value or 数值', () => {
      expect(adapter.getPrice({ metric_value: 105.2 })).toBe(105.2)
      expect(adapter.getPrice({ 数值: 200 })).toBe(200)
      expect(adapter.getPrice({ metric_value: 105.2, 数值: 200 })).toBe(105.2)
      expect(adapter.getPrice({})).toBe(0)
    })

    it('should get unit from unit field', () => {
      expect(adapter.getUnit!([{ unit: '万吨' }])).toBe('万吨')
      expect(adapter.getUnit!([{}])).toBe('指标单位') // empty unit
      expect(adapter.getUnit!([])).toBe('指标单位') // empty array
    })

    it('should load data via API', async () => {
      const result = await adapter.loadData({})
      expect(result.data).toHaveLength(1)
      expect(result.data[0].metric_value).toBe(105.2)
    })
  })

  describe('import-data adapter', () => {
    const adapter = DATA_SOURCE_ADAPTERS['import-data']

    it('should get date from date/更新时间/month', () => {
      expect(adapter.getDate({ date: '2025-01-01' })).toBe('2025-01-01')
      expect(adapter.getDate({ 更新时间: '2025-02' })).toBe('2025-02')
      expect(adapter.getDate({ month: '2025-03' })).toBe('2025-03')
      expect(adapter.getDate({})).toBe('')
    })

    it('should get price from multiple fields', () => {
      expect(adapter.getPrice({ 价格: 100 })).toBe(100)
      expect(adapter.getPrice({ 价格_元_吨: 200 })).toBe(200)
      expect(adapter.getPrice({ metric_value: 300 })).toBe(300)
      expect(adapter.getPrice({ value: 400 })).toBe(400)
      expect(adapter.getPrice({ 价格: 100, value: 400 })).toBe(100) // 价格 first
      expect(adapter.getPrice({})).toBe(0)
    })

    it('should get unit from _unit field', () => {
      expect(adapter.getUnit!([{ _unit: '吨' }])).toBe('吨')
      expect(adapter.getUnit!([{}])).toBe('吨') // default fallback
      expect(adapter.getUnit!([])).toBe('吨')
    })

    it('should load data from rows branch', async () => {
      const result = await adapter.loadData({ sheetName: '商务部' })
      expect(result.data).toBeDefined()
      expect(result.data.length).toBeGreaterThanOrEqual(0)
    })

    it('should load data with pivot_rows branch', async () => {
      // Mock returns rows branch by default; override for pivot_rows
      const { getMarketInsightHistoryTable } = await import('@/api/market/market-insight')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(getMarketInsightHistoryTable as any).mockResolvedValueOnce({
        error: null,
        data: {
          pivot_rows: [{ month: '2025-01', 巴西: 50000, 阿根廷: 30000 }],
          footer_meta: { unit: '吨' }
        }
      })
      const result = await adapter.loadData({})
      expect(result.data).toHaveLength(2) // 巴西 + 阿根廷
      expect(result.data[0].region_scope).toBe('巴西')
      expect(result.data[1].region_scope).toBe('阿根廷')
    })

    it('should return empty data when API returns error', async () => {
      const { getMarketInsightHistoryTable } = await import('@/api/market/market-insight')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(getMarketInsightHistoryTable as any).mockResolvedValueOnce({
        error: 'API error',
        data: null
      })
      const result = await adapter.loadData({})
      expect(result.data).toEqual([])
    })

    it('should return empty data when no rows nor pivot_rows', async () => {
      const { getMarketInsightHistoryTable } = await import('@/api/market/market-insight')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(getMarketInsightHistoryTable as any).mockResolvedValueOnce({ error: null, data: {} })
      const result = await adapter.loadData({})
      expect(result.data).toEqual([])
    })

    it('should handle filters param correctly', async () => {
      const { getMarketInsightHistoryTable } = await import('@/api/market/market-insight')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(getMarketInsightHistoryTable as any).mockResolvedValueOnce({
        error: null,
        data: { rows: [] }
      })
      await adapter.loadData({ productCategory: ['牛肉'], factorName: '进口量' })
      expect(getMarketInsightHistoryTable).toHaveBeenCalledWith(
        expect.objectContaining({ filters: expect.anything() })
      )
    })

    it('should handle product_categories and factor_names string params', async () => {
      const { getMarketInsightHistoryTable } = await import('@/api/market/market-insight')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(getMarketInsightHistoryTable as any).mockResolvedValueOnce({
        error: null,
        data: { rows: [] }
      })

      await adapter.loadData({
        product_categories: '牛肉,鸡肉',
        factor_names: '进口量,出口量'
      })
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const callArg = (getMarketInsightHistoryTable as any).mock.lastCall[0]
      expect(callArg.filters.product_category).toEqual(['牛肉', '鸡肉'])
      expect(callArg.filters.metric_name).toEqual(['进口量', '出口量'])
    })

    it('should handle caliber and regionScope string params', async () => {
      const { getMarketInsightHistoryTable } = await import('@/api/market/market-insight')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(getMarketInsightHistoryTable as any).mockResolvedValueOnce({
        error: null,
        data: { rows: [{ date: '2025-01', value: 100 }] }
      })

      // caliber + dataSources (non-array branch tests data_calibers / dataSources comma splitting)
      await adapter.loadData({
        data_calibers: '按金额,按数量',
        dataSources: '巴西,阿根廷'
      })
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const callArg = (getMarketInsightHistoryTable as any).mock.lastCall[0]
      expect(callArg.filters.caliber).toEqual(['按金额', '按数量'])
      expect(callArg.filters.region_scope).toEqual(['巴西', '阿根廷'])
    })

    it('should handle caliber and regionScope array params', async () => {
      const { getMarketInsightHistoryTable } = await import('@/api/market/market-insight')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      ;(getMarketInsightHistoryTable as any).mockResolvedValueOnce({
        error: null,
        data: { rows: [] }
      })

      await adapter.loadData({
        caliber: ['按金额', '按数量'],
        regionScope: ['CN', 'US']
      })
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const callArg = (getMarketInsightHistoryTable as any).mock.lastCall[0]
      expect(callArg.filters.caliber).toEqual(['按金额', '按数量'])
      expect(callArg.filters.region_scope).toEqual(['CN', 'US'])
    })
  })
})
