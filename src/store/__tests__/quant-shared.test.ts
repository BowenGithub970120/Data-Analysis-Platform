/**
 * quant-shared Store 行为测试
 *
 * 注意：quant-shared 使用 BroadcastChannel，happy-dom 不支持，
 * 需要通过 mock 来避免抛错。同时 shared store 依赖 quantEventBus。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

// Mock BroadcastChannel before any imports
const mockPostMessage = vi.fn()
const mockClose = vi.fn()
const _broadcastMessageHandler: ((event: MessageEvent) => void) | null = null

class MockBroadcastChannel {
  name: string
  onmessage: ((event: MessageEvent) => void) | null = null
  constructor(name: string) {
    this.name = name
  }
  postMessage(data: unknown) {
    mockPostMessage(data)
  }
  close() {
    mockClose()
  }
}

// @ts-expect-error - overriding global for test
globalThis.BroadcastChannel = MockBroadcastChannel

vi.mock('@/utils/logger', () => ({
  log: vi.fn(),
  warn: vi.fn(),
  error: vi.fn()
}))
vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElNotification: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElMessageBox: { confirm: vi.fn(), alert: vi.fn() },
  ElLoading: { service: vi.fn(() => ({ close: vi.fn() })) }
}))
vi.mock('@/router', () => ({
  default: {
    push: vi.fn(),
    replace: vi.fn(),
    currentRoute: { value: { path: '/', query: {} } },
    getRoutes: vi.fn(() => []),
    hasRoute: vi.fn(() => false)
  }
}))

describe('useQuantSharedStore', () => {
  let store: ReturnType<(typeof import('@/store/modules/quant-shared'))['useQuantSharedStore']> // eslint-disable-line @typescript-eslint/consistent-type-imports -- typeof import() 模块类型惯用法

  beforeEach(async () => {
    setActivePinia(createPinia())
    vi.clearAllMocks()

    const { useQuantSharedStore } = await import('@/store/modules/quant-shared')
    store = useQuantSharedStore()
  })

  afterEach(() => {
    // Cleanup BroadcastChannel listener to avoid leaking across tests
    store._cleanup()
  })

  describe('initial state', () => {
    it('should have null evalData', () => {
      expect(store.evalData).toBeNull()
    })

    it('should have null lastBacktestResult', () => {
      expect(store.lastBacktestResult).toBeNull()
    })

    it('should have empty portfolioPositions', () => {
      expect(store.portfolioPositions).toEqual([])
    })

    it('should have null currentRegime', () => {
      expect(store.currentRegime).toBeNull()
    })

    it('should have sharedBacktestParams with defaults', () => {
      expect(store.sharedBacktestParams).toBeDefined()
      expect(store.sharedBacktestParams.initialCapital).toBe(1000000)
      expect(store.sharedBacktestParams.commission).toBe(0.0003)
      // endDate should be today
      expect(store.sharedBacktestParams.endDate).toBe(new Date().toISOString().slice(0, 10))
    })
  })

  describe('setEvalData', () => {
    it('should set eval data', () => {
      const data = {
        source: 'backtest' as const,
        backtestId: 'bt-001',
        returns: [0.01, -0.02, 0.03],
        timestamps: ['2024-01-01', '2024-01-02', '2024-01-03']
      }
      store.setEvalData(data)
      expect(store.evalData).toEqual(data)
    })
  })

  describe('clearEvalData', () => {
    it('should clear eval data', () => {
      store.setEvalData({
        source: 'backtest' as const,
        backtestId: 'bt-001',
        returns: [],
        timestamps: []
      })
      store.clearEvalData()
      expect(store.evalData).toBeNull()
    })
  })

  describe('updateSharedBacktestParams', () => {
    it('should update and broadcast', () => {
      store.updateSharedBacktestParams({ initialCapital: 500000 })

      expect(store.sharedBacktestParams.initialCapital).toBe(500000)
      expect(mockPostMessage).toHaveBeenCalledWith({
        type: 'sharedBacktestParams',
        payload: { initialCapital: 500000 }
      })
    })

    it('should merge params with existing', () => {
      const originalEndDate = store.sharedBacktestParams.endDate
      store.updateSharedBacktestParams({ startDate: '2023-01-01' })

      expect(store.sharedBacktestParams.startDate).toBe('2023-01-01')
      expect(store.sharedBacktestParams.endDate).toBe(originalEndDate)
      expect(store.sharedBacktestParams.initialCapital).toBe(1000000)
    })
  })

  describe('setLastBacktestResult', () => {
    it('should set last backtest result', () => {
      const result: Record<string, unknown> = {
        id: 'bt-001',
        strategyId: 's-1',
        strategyName: 'MA Crossover',
        strategyType: '趋势跟踪',
        assetType: 'stock',
        stockCode: '000001.SZ',
        stockName: '平安银行',
        startDate: '2022-01-01',
        endDate: '2023-01-01',
        totalReturn: 0.15,
        annualReturn: 0.12,
        maxDrawdown: 0.08,
        sharpeRatio: 1.5,
        winRate: 0.55,
        profitLossRatio: 2.0,
        calmarRatio: 1.5,
        returns: [],
        equityCurve: [],
        timestamps: [],
        createdAt: '2023-01-02T00:00:00Z'
      }

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.setLastBacktestResult(result as any)
      expect(store.lastBacktestResult).toEqual(result)
    })
  })

  describe('setPortfolioPositions', () => {
    it('should set portfolio positions', () => {
      const positions = [
        { symbol: '000001.SZ', weight: 0.3 },
        { symbol: '600519.SH', weight: 0.5 }
      ]
      store.setPortfolioPositions(positions)
      expect(store.portfolioPositions).toEqual(positions)
    })
  })

  describe('broadcast', () => {
    it('should call postMessage on channel', () => {
      store.broadcast('customEvent', { key: 'value' })

      expect(mockPostMessage).toHaveBeenCalledWith({
        type: 'customEvent',
        payload: { key: 'value' }
      })
    })
  })

  describe('event bus integration', () => {
    it('should respond to evalDataSettled from backtest', async () => {
      // Simulate what backtest store does when it responds to evalDataRequested
      const { quantEventBus } = await import('@/store/modules/quant-event-bus')

      const evalPayload = {
        source: 'backtest' as const,
        backtestId: 'bt-001',
        returns: [0.01, 0.02],
        timestamps: ['2024-01-01', '2024-01-02']
      }
      quantEventBus.emit('evalDataSettled', evalPayload)

      expect(store.evalData).toEqual(evalPayload)
    })
  })
})
