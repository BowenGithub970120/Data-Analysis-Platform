/**
 * navigation/jump.ts 测试
 * mock @/router 和 window.open
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

const { mockPush } = vi.hoisted(() => ({ mockPush: vi.fn() }))

vi.mock('@/router', () => ({ router: { push: mockPush } }))

import { openExternalLink, handleMenuJump } from '@/utils/navigation/jump'

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function createMockRoute(overrides: any = {}): any {
  const overridesMeta = overrides.meta
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const result: any = { path: '/default', ...overrides }
  result.meta = { title: '', ...(overridesMeta || {}) }
  return result
}

describe('utils/navigation/jump', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.stubGlobal('open', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  describe('openExternalLink', () => {
    it('should open link in new tab', () => {
      openExternalLink('https://example.com')
      expect(window.open).toHaveBeenCalledWith('https://example.com', '_blank')
    })
  })

  describe('handleMenuJump', () => {
    it('should open external link when meta.link is set and not iframe', () => {
      const item = createMockRoute({
        path: '/ext',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        meta: { link: 'https://external.com', isIframe: false } as any
      })
      handleMenuJump(item)
      expect(window.open).toHaveBeenCalledWith('https://external.com', '_blank')
    })

    it('should NOT open external link when isIframe is true', () => {
      const item = createMockRoute({
        path: '/iframe',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        meta: { link: 'https://iframe.com', isIframe: true } as any
      })
      handleMenuJump(item)
      expect(window.open).not.toHaveBeenCalled()
      expect(mockPush).toHaveBeenCalledWith('/iframe')
    })

    it('should push current path when jumpToFirst is false', () => {
      const item = createMockRoute({ path: '/dashboard' })
      handleMenuJump(item, false)
      expect(mockPush).toHaveBeenCalledWith('/dashboard')
    })

    it('should push current path when no children', () => {
      const item = createMockRoute({ path: '/page', children: [] })
      handleMenuJump(item, true)
      expect(mockPush).toHaveBeenCalledWith('/page')
    })

    it('should find and navigate to first visible leaf child', () => {
      const item = createMockRoute({
        path: '/parent',
        children: [
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          createMockRoute({ path: '/parent/child1', meta: { isHide: false } as any }),
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          createMockRoute({ path: '/parent/child2', meta: { isHide: false } as any })
        ]
      })
      handleMenuJump(item, true)
      expect(mockPush).toHaveBeenCalledWith('/parent/child1')
    })

    it('should skip hidden children', () => {
      const item = createMockRoute({
        path: '/parent',
        children: [
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          createMockRoute({ path: '/parent/hidden', meta: { isHide: true } as any }),
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          createMockRoute({ path: '/parent/visible', meta: { isHide: false } as any })
        ]
      })
      handleMenuJump(item, true)
      expect(mockPush).toHaveBeenCalledWith('/parent/visible')
    })

    it('should recursively find leaf in nested children', () => {
      const item = createMockRoute({
        path: '/parent',
        children: [
          createMockRoute({
            path: '/parent/group',
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            meta: { isHide: false } as any,
            children: [
              // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
              createMockRoute({ path: '/parent/group/leaf', meta: { isHide: false } as any })
            ]
          })
        ]
      })
      handleMenuJump(item, true)
      expect(mockPush).toHaveBeenCalledWith('/parent/group/leaf')
    })

    it('should open external link if first leaf child has link', () => {
      const item = createMockRoute({
        path: '/parent',
        children: [
          createMockRoute({
            path: '/parent/ext',
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            meta: { isHide: false, link: 'https://leaf-external.com' } as any
          })
        ]
      })
      handleMenuJump(item, true)
      expect(window.open).toHaveBeenCalledWith('https://leaf-external.com', '_blank')
    })

    it('should fallback to first child when all hidden', () => {
      const item = createMockRoute({
        path: '/parent',
        children: [
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          createMockRoute({ path: '/parent/h1', meta: { isHide: true } as any }),
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          createMockRoute({ path: '/parent/h2', meta: { isHide: true } as any })
        ]
      })
      handleMenuJump(item, true)
      expect(mockPush).toHaveBeenCalledWith('/parent/h1')
    })
  })
})
