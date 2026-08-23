import { describe, it, expect, vi } from 'vitest'

const { mockRouter, mockRouteRegistryInstance, MockMenuProcessor, MockIframeRouteManager } =
  vi.hoisted(() => {
    const inst = {
      isRegistered: vi.fn(() => false),
      register: vi.fn(),
      unregister: vi.fn(),
      getRemoveRouteFns: vi.fn(() => [])
    }

    function _RouteRegistryCtor() {
      return inst
    }

    return {
      mockRouter: { push: vi.fn() },
      mockRouteRegistryInstance: inst,
      MockMenuProcessor: vi.fn().mockImplementation(() => ({
        getMenuList: vi.fn(),
        validateMenuList: vi.fn()
      })),
      MockIframeRouteManager: {
        getInstance: vi.fn(() => ({
          save: vi.fn()
        }))
      }
    }
  })

vi.mock('@/router', () => ({ router: mockRouter }))

vi.mock('@/store/modules/menu', () => ({
  useMenuStore: vi.fn(() => ({
    setMenuList: vi.fn(),
    addRemoveRouteFns: vi.fn()
  }))
}))

vi.mock('@/store/modules/worktab', () => ({
  useWorktabStore: vi.fn(() => ({
    validateWorktabs: vi.fn()
  }))
}))

vi.mock('@/router/core', () => ({
  RouteRegistry: vi.fn().mockImplementation(() => mockRouteRegistryInstance),
  MenuProcessor: MockMenuProcessor,
  IframeRouteManager: MockIframeRouteManager
}))

vi.mock('@utils/tree', () => ({
  default: vi.fn().mockImplementation(() => ({
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    sortTreeByField: vi.fn((list: any[]) => list)
  }))
}))

import { getRouteRegistry, resetRouteRegistry } from '@/utils/navigation/preload'

describe('preload — getRouteRegistry', () => {
  it('should return null initially (no routeRegistyr created)', () => {
    expect(getRouteRegistry()).toBeNull()
  })
})

describe('preload — resetRouteRegistry', () => {
  it('should be a no-op when routeRegistry is null', () => {
    expect(() => resetRouteRegistry()).not.toThrow()
  })

  it('should remain null after reset when already null', () => {
    resetRouteRegistry()
    expect(getRouteRegistry()).toBeNull()
  })
})
