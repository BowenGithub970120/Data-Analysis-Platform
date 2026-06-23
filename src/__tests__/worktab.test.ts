import { describe, it, expect, vi, beforeEach } from 'vitest'

// Mock all dependencies
const mockOpenTab = vi.fn()

vi.mock('@/store/modules/worktab', () => ({
  useWorktabStore: vi.fn(() => ({
    openTab: mockOpenTab
  }))
}))

vi.mock('@/store/modules/setting', () => ({
  useSettingStore: vi.fn(() => ({
    showWorkTab: true
  }))
}))

vi.mock('@/hooks', () => ({
  useCommon: vi.fn(() => ({
    homePath: { value: '/dashboard' }
  }))
}))

vi.mock('@/router/core', () => ({
  IframeRouteManager: {
    getInstance: vi.fn(() => ({
      findByPath: vi.fn((path: string) => {
        if (path === '/outside/iframe/tradingview') {
          return { meta: { title: 'TradingView图表' } }
        }
        if (path === '/outside/iframe/no-meta') {
          return {} // no meta
        }
        return null
      })
    }))
  }
}))

import { setWorktab } from '@/utils/navigation/worktab'
import type { RouteLocationNormalized } from 'vue-router'

// Helper to build a route-like object
function makeRoute(overrides: Partial<RouteLocationNormalized> = {}): RouteLocationNormalized {
  return {
    meta: {},
    path: '/default',
    name: 'Default',
    params: {},
    query: {},
    ...overrides
  } as unknown as RouteLocationNormalized
}

describe('setWorktab', () => {
  beforeEach(() => {
    mockOpenTab.mockClear()
  })

  it('should skip when meta.isHideTab is true', () => {
    setWorktab(makeRoute({ meta: { isHideTab: true } }))
    expect(mockOpenTab).not.toHaveBeenCalled()
  })

  it('should open tab for normal route', () => {
    setWorktab(
      makeRoute({
        path: '/dashboard',
        name: 'Dashboard',
        meta: { title: '首页', icon: 'home', keepAlive: true }
      })
    )
    expect(mockOpenTab).toHaveBeenCalledWith({
      title: '首页',
      icon: 'home',
      path: '/dashboard',
      name: 'Dashboard',
      keepAlive: true,
      params: {},
      query: {},
      fixedTab: undefined
    })
  })

  it('should include fixedTab when set in meta', () => {
    setWorktab(
      makeRoute({
        path: '/fixed-tab',
        name: 'FixedTab',
        meta: { title: '固定', icon: 'pin', keepAlive: false, fixedTab: true }
      })
    )
    expect(mockOpenTab).toHaveBeenCalledWith(
      expect.objectContaining({
        fixedTab: true
      })
    )
  })

  it('should pass params and query through', () => {
    setWorktab(
      makeRoute({
        path: '/items',
        name: 'Items',
        params: { id: '123' },
        query: { page: '1', tab: 'info' },
        meta: { title: '详情', icon: 'list', keepAlive: true }
      })
    )
    expect(mockOpenTab).toHaveBeenCalledWith(
      expect.objectContaining({
        params: { id: '123' },
        query: { page: '1', tab: 'info' }
      })
    )
  })
})
