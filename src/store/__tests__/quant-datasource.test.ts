/**
 * quant-datasource Store 行为测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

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

describe('useQuantDataSourceStore', () => {
  let store: ReturnType<
    (typeof import('@/store/modules/quant-datasource'))['useQuantDataSourceStore'] // eslint-disable-line @typescript-eslint/consistent-type-imports -- typeof import() 模块类型惯用法
  >

  beforeEach(async () => {
    setActivePinia(createPinia())
    const { useQuantDataSourceStore } = await import('@/store/modules/quant-datasource')
    store = useQuantDataSourceStore()
  })

  describe('initial state', () => {
    it('should have default activeAsset as stock', () => {
      expect(store.activeAsset).toBe('stock')
    })

    it('should have default activeDataSource as auto', () => {
      expect(store.activeDataSource).toBe('auto')
    })

    it('should have undefined csvPath', () => {
      expect(store.csvPath).toBeUndefined()
    })

    it('should have sourcesAvailability with all unchecked', () => {
      expect(store.sourcesAvailability).toEqual({
        xtquant: 'unchecked',
        akshare: 'unchecked',
        tushare: 'unchecked'
      })
    })

    it('should have xtquantStatus computed as unknown initially', () => {
      expect(store.xtquantStatus).toBe('unknown')
    })

    it('should have canUseXtquant as false initially', () => {
      expect(store.canUseXtquant).toBe(false)
    })

    it('should have isUsingXtquant as false initially', () => {
      expect(store.isUsingXtquant).toBe(false)
    })

    it('should have empty xtquantMessage', () => {
      expect(store.xtquantMessage).toBe('')
    })
  })

  describe('setActiveAsset', () => {
    it('should change active asset type', () => {
      store.setActiveAsset('futures')
      expect(store.activeAsset).toBe('futures')

      store.setActiveAsset('options')
      expect(store.activeAsset).toBe('options')
    })
  })

  describe('setActiveDataSource', () => {
    it('should set data source', () => {
      store.setActiveDataSource('akshare')
      expect(store.activeDataSource).toBe('akshare')
    })

    it('should fallback to auto when xtquant is unavailable', () => {
      store.setActiveDataSource('xtquant')
      // xtquant is unchecked, not available → should fallback
      expect(store.activeDataSource).toBe('auto')
    })

    it('should clear csvPath when source is not csv', () => {
      store.csvPath = '/some/path.csv'
      store.setActiveDataSource('akshare')
      expect(store.csvPath).toBeUndefined()
    })

    it('should keep csvPath when source is csv', () => {
      store.csvPath = '/some/path.csv'
      store.setActiveDataSource('csv')
      expect(store.csvPath).toBe('/some/path.csv')
    })
  })

  describe('setSourceAvailability', () => {
    it('should set availability for a specific source', () => {
      store.setSourceAvailability('xtquant', 'available')
      expect(store.sourcesAvailability.xtquant).toBe('available')
      expect(store.canUseXtquant).toBe(true)
      expect(store.xtquantStatus).toBe('connected')
    })

    it('should set unavailable for a source', () => {
      store.setSourceAvailability('akshare', 'unavailable')
      expect(store.sourcesAvailability.akshare).toBe('unavailable')
    })
  })

  describe('setSourcesAvailability', () => {
    it('should batch set availability', () => {
      store.setSourcesAvailability({
        xtquant: 'available',
        akshare: 'available',
        tushare: 'unavailable'
      })
      expect(store.sourcesAvailability.xtquant).toBe('available')
      expect(store.sourcesAvailability.akshare).toBe('available')
      expect(store.sourcesAvailability.tushare).toBe('unavailable')
    })
  })

  describe('setXtquantStatus (legacy)', () => {
    it('should map connected to available', () => {
      store.setXtquantStatus('connected', 'XTQuant 已连接')
      expect(store.sourcesAvailability.xtquant).toBe('available')
      expect(store.xtquantMessage).toBe('XTQuant 已连接')
      expect(store.xtquantStatus).toBe('connected')
    })

    it('should map disconnected to unavailable and fallback data source', () => {
      store.setActiveDataSource('xtquant')
      // Not available yet, so it would have fallen back to auto already
      // Let's make it available first, then disconnect
      store.setSourceAvailability('xtquant', 'available')
      store.setActiveDataSource('xtquant')
      expect(store.activeDataSource).toBe('xtquant')

      store.setXtquantStatus('disconnected', '连接断开')
      expect(store.sourcesAvailability.xtquant).toBe('unavailable')
      expect(store.activeDataSource).toBe('auto')
    })

    it('should map checking to unchecked', () => {
      store.setXtquantStatus('checking')
      expect(store.sourcesAvailability.xtquant).toBe('unchecked')
    })

    it('should map unknown to unchecked', () => {
      // First set to available, then to unknown
      store.setSourceAvailability('xtquant', 'available')
      store.setXtquantStatus('unknown')
      expect(store.sourcesAvailability.xtquant).toBe('unchecked')
    })
  })

  describe('computed properties', () => {
    it('should compute canUseXtquant correctly', () => {
      expect(store.canUseXtquant).toBe(false)
      store.setSourceAvailability('xtquant', 'available')
      expect(store.canUseXtquant).toBe(true)
    })

    it('should compute isUsingXtquant correctly', () => {
      store.setSourceAvailability('xtquant', 'available')
      store.setActiveDataSource('xtquant')
      expect(store.isUsingXtquant).toBe(true)

      store.setActiveDataSource('akshare')
      expect(store.isUsingXtquant).toBe(false)
    })
  })
})
