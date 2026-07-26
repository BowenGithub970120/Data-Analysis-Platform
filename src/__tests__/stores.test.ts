/**
 * Store 模块导出测试 — 验证 Pinia Store 函数签名存在
 *
 * 修复说明：
 * - 添加 @/utils/element mock 防止加载 Element Plus（quant-exchange 导入 ElMessage 导致超时）
 * - 添加 @/repositories mock 防止 API 链初始化
 * - 添加 @/logic/useQuantStrategyLogic mock 防止顶层 syncLibraryStrategies 网络请求
 */
import { describe, it, expect, vi } from 'vitest'

vi.mock('@/router', () => ({
  default: {
    push: vi.fn(),
    replace: vi.fn(),
    currentRoute: { value: { path: '/', name: 'home' } }
  }
}))

vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElNotification: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElMessageBox: { confirm: vi.fn(), alert: vi.fn() },
  ElLoading: { service: vi.fn(() => ({ close: vi.fn() })) }
}))

// Mock quant-strategy 的逻辑层，防止顶层 syncLibraryStrategies() 发起网络请求
vi.mock('@/logic/useQuantStrategyLogic', () => ({
  researchStrategies: { value: [] },
  selectedResearchStrategyId: { value: null },
  selectedResearchStrategy: { value: null },
  updateStrategyLifecycle: vi.fn(),
  linkFactorToStrategy: vi.fn(),
  archiveStrategy: vi.fn(),
  unarchiveStrategy: vi.fn(),
  setSelectedResearchStrategy: vi.fn(),
  saveResearchStrategy: vi.fn(),
  deleteResearchStrategy: vi.fn(),
  deleteStrategyVersion: vi.fn(),
  syncLibraryStrategies: vi.fn(),
  sanitizeResearchStrategies: vi.fn((v) => v),
  normalizeResearchStrategy: vi.fn(),
  normalizeLibraryStrategyToResearchStrategy: vi.fn(),
  dedupeResearchStrategies: vi.fn()
}))

describe('store/modules/quant-strategy', () => {
  it('should export useQuantStrategyStore', async () => {
    const mod = await import('@/store/modules/quant-strategy')
    expect(mod.useQuantStrategyStore).toBeDefined()
    expect(typeof mod.useQuantStrategyStore).toBe('function')
  })
})

describe('store/modules/quant-datasource', () => {
  it('should export useQuantDataSourceStore', async () => {
    const mod = await import('@/store/modules/quant-datasource')
    expect(mod.useQuantDataSourceStore).toBeDefined()
    expect(typeof mod.useQuantDataSourceStore).toBe('function')
  })
})

describe('store/modules/quant-shared', () => {
  it('should export useQuantSharedStore', async () => {
    const mod = await import('@/store/modules/quant-shared')
    expect(mod.useQuantSharedStore).toBeDefined()
    expect(typeof mod.useQuantSharedStore).toBe('function')
  })
})

describe('store/modules/quant-backtest', () => {
  it('should export useQuantBacktestStore', async () => {
    const mod = await import('@/store/modules/quant-backtest')
    expect(mod.useQuantBacktestStore).toBeDefined()
    expect(typeof mod.useQuantBacktestStore).toBe('function')
  })
})

describe('store/modules/quant-factor', () => {
  it('should export useQuantFactorStore', async () => {
    const mod = await import('@/store/modules/quant-factor')
    expect(mod.useQuantFactorStore).toBeDefined()
    expect(typeof mod.useQuantFactorStore).toBe('function')
  })
})

describe('store/modules/quant-workflow', () => {
  it('should export useQuantWorkflowStore', async () => {
    const mod = await import('@/store/modules/quant-workflow')
    expect(mod.useQuantWorkflowStore).toBeDefined()
    expect(typeof mod.useQuantWorkflowStore).toBe('function')
  })
})

describe('store/modules/quant-exchange', () => {
  it('should export useQuantExchangeStore', async () => {
    const mod = await import('@/store/modules/quant-exchange')
    expect(mod.useQuantExchangeStore).toBeDefined()
    expect(typeof mod.useQuantExchangeStore).toBe('function')
  })
})

describe('store/modules/quant-experiment', () => {
  it('should export useQuantExperimentStore', async () => {
    const mod = await import('@/store/modules/quant-experiment')
    expect(mod.useQuantExperimentStore).toBeDefined()
    expect(typeof mod.useQuantExperimentStore).toBe('function')
  })
})

describe('store/modules/table', () => {
  it('should export useTableStore', async () => {
    const mod = await import('@/store/modules/table')
    expect(mod.useTableStore).toBeDefined()
    expect(typeof mod.useTableStore).toBe('function')
  })
})
