/**
 * useMarketFilters - 行情筛选项管理 composable 单元测试
 *
 * 测试策略：
 * - mock 所有 API 调用，只测 composable 的状态管理逻辑
 * - 验证缓存机制、isCacheValid 边界、clearCache 功能
 *
 * 修复说明：
 * - 移除 vi.resetModules()（会导致 hoisted vi.mock 工厂与模块缓存不同步）
 * - 改用静态导入 + clearCache() 重置单例缓存状态
 * - 修正 mock 目标：composable 实际依赖 @/api/market/market-price（而非 @/api/other/mooket-data）
 * - 更新 loadMooketOptions 断言：macroFactorNames 在新实现中始终为 []
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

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

// 修正：composable 实际从 @/api/market/market-price 导入 getMarketPriceDistinct
// （旧测试错误地 mock 了 @/api/other/mooket-data）
vi.mock('@/api/market/market-price', () => ({
  getMarketPriceDistinct: vi.fn().mockResolvedValue({
    factory_code: ['M001'],
    product_name: ['牛腩'],
    supply_type: ['鲜冷'],
    origin: ['国产'],
    price_type: ['含税'],
    product_category: ['牛肉'],
    data_source: ['牧集'],
    feeding_mode: ['谷饲']
  }),
  getMarketPrices: vi.fn().mockResolvedValue({ data: [], total: 0 })
}))

vi.mock('@/api/market/market-insight', () => ({
  analyzeMarketInsightExcel: vi.fn().mockResolvedValue({ data: { sheets: [] }, error: null }),
  getMarketInsightHistoryTable: vi.fn().mockResolvedValue({
    data: { filter_options: [] },
    error: null
  })
}))

vi.mock('@/utils/logger', () => ({ logger: { warn: vi.fn(), error: vi.fn(), log: vi.fn() } }))
vi.mock('@/utils/error', () => ({ getErrorMessage: vi.fn(() => '未知错误') }))

// ─── 静态导入（替代 vi.resetModules + 动态 import）──────────────
import { useMarketFilters } from '@/composables/useMarketFilters'

// ─── 单例状态重置 ──────────────────────────────────────────────
// useMarketFilters 使用模块级单例，每个测试前通过 clearCache 重置缓存
describe('useMarketFilters', () => {
  beforeEach(() => {
    const { clearCache } = useMarketFilters()
    clearCache()
  })

  it('初始 loading 为 false，error 为 null', () => {
    const { loading, error } = useMarketFilters()
    expect(loading.value).toBe(false)
    expect(error.value).toBe(null)
  })

  it('loadRoujiaosuoOptions 成功后更新 roujiaosuoOptions', async () => {
    const { loadRoujiaosuoOptions, roujiaosuoOptions } = useMarketFilters()

    const result = await loadRoujiaosuoOptions()

    expect(result.success).toBe(true)
    expect(roujiaosuoOptions.value.factoryNumbers).toContain('001')
    expect(roujiaosuoOptions.value.productNames).toContain('品A')
  })

  it('loadBeefoOptions 成功后更新 beefoOptions', async () => {
    const { loadBeefoOptions, beefoOptions } = useMarketFilters()

    const result = await loadBeefoOptions()

    expect(result.success).toBe(true)
    expect(beefoOptions.value.locations).toContain('澳大利亚')
    expect(beefoOptions.value.parts).toContain('腿肉')
  })

  it('loadMooketOptions 成功后更新 mooketOptions', async () => {
    const { loadMooketOptions, mooketOptions } = useMarketFilters()

    const result = await loadMooketOptions()

    expect(result.success).toBe(true)
    // getMarketPriceDistinct 返回 product_category，composable 映射到 productCategories
    expect(mooketOptions.value.productCategories).toContain('牛肉')
    // macroFactorNames 在 loadMooketOptions 新实现中始终为 []（宏观数据需单独接口）
    expect(mooketOptions.value.macroFactorNames).toEqual([])
  })

  it('clearCache 不传参时清除全部缓存', async () => {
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
    const { loadRoujiaosuoOptions, loadBeefoOptions, clearCache, cacheStatus } = useMarketFilters()

    await loadRoujiaosuoOptions()
    await loadBeefoOptions()

    clearCache('roujiaosuo')

    expect(cacheStatus.value.roujiaosuo.cached).toBe(false)
    expect(cacheStatus.value.beefo.cached).toBe(true)
  })

  it('loadOptions 路由到正确的 dataSource', async () => {
    const { loadOptions, roujiaosuoOptions, beefoOptions } = useMarketFilters()

    const r1 = await loadOptions('roujiaosuo')
    expect(r1.success).toBe(true)
    expect(roujiaosuoOptions.value.factoryNumbers.length).toBeGreaterThan(0)

    const r2 = await loadOptions('beefo')
    expect(r2.success).toBe(true)
    expect(beefoOptions.value.parts.length).toBeGreaterThan(0)
  })

  it('loadImportDataSheets 在 sheets 为空时返回空数组', async () => {
    const { loadImportDataSheets, importDataSheets } = useMarketFilters()

    const result = await loadImportDataSheets()

    expect(result.success).toBe(true)
    expect(importDataSheets.value).toHaveLength(0)
  })

  it('cacheStatus computed 反映正确的缓存状态', async () => {
    const { loadMooketOptions, cacheStatus, clearCache } = useMarketFilters()

    // 初始无缓存
    clearCache('mooket')
    expect(cacheStatus.value.mooket.cached).toBe(false)

    await loadMooketOptions()
    expect(cacheStatus.value.mooket.cached).toBe(true)
    expect(cacheStatus.value.mooket.valid).toBe(true)
  })
})
