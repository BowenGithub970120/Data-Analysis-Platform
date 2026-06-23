/**
 * useMarketFilters - 行情筛选项管理 composable 单元测试
 *
 * 测试策略：
 * - mock 所有 API 调用，只测 composable 的状态管理逻辑
 * - 验证缓存机制、isCacheValid 边界、clearCache 功能
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { ref } from 'vue'

// ─── 模拟所有 API 依赖 ──────────────────────────────────────────
vi.mock('@/api/market/market-data', () => ({
  getAllDistinctValues: vi.fn().mockResolvedValue({
    data: {
      factoryNumbers: ['001', '002'],
      productNames: ['品A', '品B'],
      categories: ['冷冻'],
      supplyTypes: ['供A'],
      locations: ['巴西'],
      warehouses: ['仓A']
    },
    error: null
  }),
  getProducts: vi.fn().mockResolvedValue({ data: [], error: null })
}))

vi.mock('@/api/beef/beefo-data', () => ({
  getBeefoChinaAllDistinctValues: vi.fn().mockResolvedValue({
    data: {
      factoryNumbers: ['F001'],
      supplyTypes: ['冷冻'],
      locations: ['澳大利亚'],
      parts: ['腿肉'],
      grades: ['A级'],
      feedingMethods: ['谷饲'],
      currencyTypes: ['USD']
    },
    error: null
  }),
  getBeefoChinaProducts: vi.fn().mockResolvedValue({ data: [], error: null })
}))

vi.mock('@/api/other/mooket-data', () => ({
  getMooketAllDistinctValues: vi.fn().mockResolvedValue({
    data: {
      factoryCodes: ['M001'],
      productNames: ['牛腩'],
      supplyTypes: ['鲜冷'],
      origins: ['国产'],
      priceTypes: ['含税'],
      productCategories: ['牛肉'],
      macroFactorNames: ['CPI'],
      macroCategoryPaths: ['宏观/价格'],
      macroUnits: ['%'],
      macroDates: ['2025-01']
    },
    error: null
  }),
  getMooketPrices: vi.fn().mockResolvedValue({ data: [], error: null })
}))

vi.mock('@/api/market/market-insight', () => ({
  analyzeMarketInsightExcel: vi.fn().mockResolvedValue({ data: { sheets: [] }, error: null }),
  getMarketInsightHistoryTable: vi.fn().mockResolvedValue({
    data: { filter_options: [] },
    error: null
  })
}))

vi.mock('@/utils/logger', () => ({ logger: { warn: vi.fn(), error: vi.fn(), log: vi.fn() } }))

// ─── 重置模块状态 ──────────────────────────────────────────────
// useMarketFilters 使用模块级单例，每个测试前重新导入
describe('useMarketFilters', () => {
  beforeEach(() => {
    vi.resetModules()
  })

  it('初始 loading 为 false，error 为 null', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loading, error } = useMarketFilters()
    expect(loading.value).toBe(false)
    expect(error.value).toBe(null)
  })

  it('loadRoujiaosuoOptions 成功后更新 roujiaosuoOptions', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadRoujiaosuoOptions, roujiaosuoOptions } = useMarketFilters()

    const result = await loadRoujiaosuoOptions()

    expect(result.success).toBe(true)
    expect(roujiaosuoOptions.value.factoryNumbers).toContain('001')
    expect(roujiaosuoOptions.value.productNames).toContain('品A')
  })

  it('loadBeefoOptions 成功后更新 beefoOptions', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadBeefoOptions, beefoOptions } = useMarketFilters()

    const result = await loadBeefoOptions()

    expect(result.success).toBe(true)
    expect(beefoOptions.value.locations).toContain('澳大利亚')
    expect(beefoOptions.value.parts).toContain('腿肉')
  })

  it('loadMooketOptions 成功后更新 mooketOptions', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadMooketOptions, mooketOptions } = useMarketFilters()

    const result = await loadMooketOptions()

    expect(result.success).toBe(true)
    expect(mooketOptions.value.macroFactorNames).toContain('CPI')
    expect(mooketOptions.value.productCategories).toContain('牛肉')
  })

  it('clearCache 不传参时清除全部缓存', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadRoujiaosuoOptions, loadBeefoOptions, clearCache, cacheStatus } = useMarketFilters()

    await loadRoujiaosuoOptions()
    await loadBeefoOptions()

    // 有缓存
    expect(cacheStatus.value.roujiaosuo.cached).toBe(true)
    expect(cacheStatus.value.beefo.cached).toBe(true)

    clearCache() // 不传参 → 清全部

    expect(cacheStatus.value.roujiaosuo.cached).toBe(false)
    expect(cacheStatus.value.beefo.cached).toBe(false)
  })

  it('clearCache 传参只清对应缓存', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadRoujiaosuoOptions, loadBeefoOptions, clearCache, cacheStatus } = useMarketFilters()

    await loadRoujiaosuoOptions()
    await loadBeefoOptions()

    clearCache('roujiaosuo')

    expect(cacheStatus.value.roujiaosuo.cached).toBe(false)
    expect(cacheStatus.value.beefo.cached).toBe(true)
  })

  it('loadOptions 路由到正确的 dataSource', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadOptions, roujiaosuoOptions, beefoOptions } = useMarketFilters()

    const r1 = await loadOptions('roujiaosuo')
    expect(r1.success).toBe(true)
    expect(roujiaosuoOptions.value.factoryNumbers.length).toBeGreaterThan(0)

    const r2 = await loadOptions('beefo')
    expect(r2.success).toBe(true)
    expect(beefoOptions.value.parts.length).toBeGreaterThan(0)
  })

  it('loadImportDataSheets 在 sheets 为空时返回空数组', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadImportDataSheets, importDataSheets } = useMarketFilters()

    const result = await loadImportDataSheets()

    expect(result.success).toBe(true)
    expect(importDataSheets.value).toHaveLength(0)
  })

  it('cacheStatus computed 反映正确的缓存状态', async () => {
    const { useMarketFilters } = await import('@/composables/useMarketFilters')
    const { loadMooketOptions, cacheStatus, clearCache } = useMarketFilters()

    // 初始无缓存
    clearCache('mooket')
    expect(cacheStatus.value.mooket.cached).toBe(false)

    await loadMooketOptions()
    expect(cacheStatus.value.mooket.cached).toBe(true)
    expect(cacheStatus.value.mooket.valid).toBe(true)
  })
})
