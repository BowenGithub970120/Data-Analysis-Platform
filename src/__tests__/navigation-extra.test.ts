/**
 * navigation-extra.test.ts
 * 覆盖 navigation/index.ts barrel 导出
 * 不与已有的 navigation-jump.test.ts、navigation-route.test.ts、worktab.test.ts、preload.test.ts 重复
 *
 * 重点测试 barrel 导出完整性 + route 模块的边界用例
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// ── mock 跳转依赖 ──────────────────────────────────────────
vi.mock('@/router', () => ({
  router: { push: vi.fn() }
}))

vi.mock('@/types/router', () => ({}))
vi.mock('@/types', () => ({}))

// mock worktab 和 preload 模块以避免深度依赖链
vi.mock('@/store/modules/worktab', () => ({
  useWorktabStore: () => ({ openTab: vi.fn(), validateWorktabs: vi.fn() })
}))
vi.mock('@/store/modules/setting', () => ({
  useSettingStore: () => ({ showWorkTab: true, isDark: false })
}))
vi.mock('@/store/modules/menu', () => ({
  useMenuStore: () => ({ setMenuList: vi.fn(), addRemoveRouteFns: vi.fn() })
}))
vi.mock('@/hooks', () => ({
  useCommon: () => ({ refresh: vi.fn(), homePath: { value: '/home' } }),
  useTheme: () => ({ switchThemeStyles: vi.fn() })
}))
vi.mock('@/router/core', () => ({
  RouteRegistry: vi.fn(),
  MenuProcessor: vi.fn(),
  IframeRouteManager: { getInstance: () => ({ findByPath: vi.fn(), save: vi.fn() }) }
}))
vi.mock('@utils/tree', () => ({
  default: vi.fn(() => ({ sortTreeByField: vi.fn() }))
}))

// mock worktab 和 preload 的实际函数
vi.mock('@/utils/navigation/worktab', () => ({
  setWorktab: vi.fn()
}))
vi.mock('@/utils/navigation/preload', () => ({
  preloadRoutes: vi.fn(),
  getRouteRegistry: vi.fn(() => null),
  resetRouteRegistry: vi.fn()
}))

// ── 导入被测模块 ────────────────────────────────────────────
import * as navIndex from '@/utils/navigation/index'
import { isIframe, getFirstMenuPath } from '@/utils/navigation/route'
import { openExternalLink, handleMenuJump } from '@/utils/navigation/jump'
import { router } from '@/router'

// ── barrel 导出完整性 ───────────────────────────────────────

describe('utils/navigation/index (barrel export)', () => {
  it('应导出 jump 模块函数', () => {
    expect(navIndex.openExternalLink).toBeDefined()
    expect(navIndex.handleMenuJump).toBeDefined()
  })

  it('应导出 route 模块函数', () => {
    expect(navIndex.isIframe).toBeDefined()
    expect(navIndex.getFirstMenuPath).toBeDefined()
  })

  it('应导出 worktab 模块函数', () => {
    expect(navIndex.setWorktab).toBeDefined()
  })

  it('应导出 preload 模块函数', () => {
    expect(navIndex.preloadRoutes).toBeDefined()
    expect(navIndex.getRouteRegistry).toBeDefined()
    expect(navIndex.resetRouteRegistry).toBeDefined()
  })
})

// ── route.ts 补充边界用例 ───────────────────────────────────

describe('utils/navigation/route - extra edge cases', () => {
  describe('isIframe - additional cases', () => {
    it('对 /outside/iframe/ 开头路径返回 true', () => {
      expect(isIframe('/outside/iframe/page1')).toBe(true)
      expect(isIframe('/outside/iframe/')).toBe(true)
      expect(isIframe('/outside/iframe')).toBe(false) // 少尾斜杠
    })

    it('对普通路径返回 false', () => {
      expect(isIframe('/dashboard')).toBe(false)
      expect(isIframe('/outside/other')).toBe(false)
      expect(isIframe('/')).toBe(false)
    })
  })

  describe('getFirstMenuPath - additional nesting', () => {
    it('多层嵌套：应找到最深层的第一个有效叶子', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const menu: any[] = [
        {
          path: '/a',
          meta: {},
          children: [
            {
              path: '/a/b',
              meta: {},
              children: [
                { path: '/a/b/c', meta: {} },
                { path: '/a/b/d', meta: {} }
              ]
            }
          ]
        }
      ]
      expect(getFirstMenuPath(menu)).toBe('/a/b/c')
    })

    it('兄弟节点中第一个隐藏、第二个有子节点：应进入第二个的子节点', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const menu: any[] = [
        { path: '/hidden', meta: { isHide: true }, children: [{ path: '/hidden/x', meta: {} }] },
        {
          path: '/visible',
          meta: {},
          children: [{ path: '/visible/y', meta: {} }]
        }
      ]
      expect(getFirstMenuPath(menu)).toBe('/visible/y')
    })

    it('所有节点都隐藏：应返回空字符串', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const menu: any[] = [
        { path: '/h1', meta: { isHide: true } },
        { path: '/h2', meta: { isHide: true } }
      ]
      expect(getFirstMenuPath(menu)).toBe('')
    })

    it('path 为空白字符串的节点应被跳过', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const menu: any[] = [
        { path: '  ', meta: {} },
        { path: '/real', meta: {} }
      ]
      expect(getFirstMenuPath(menu)).toBe('/real')
    })
  })
})

// ── jump.ts 补充边界用例 ────────────────────────────────────

describe('utils/navigation/jump - extra cases', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.spyOn(window, 'open').mockImplementation(() => null)
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('openExternalLink', () => {
    it('应调用 window.open 并传 _blank', () => {
      const spy = vi.spyOn(window, 'open')
      openExternalLink('https://example.com')
      expect(spy).toHaveBeenCalledWith('https://example.com', '_blank')
    })
  })

  describe('handleMenuJump', () => {
    it('外部链接且非 iframe 应调用 openExternalLink', () => {
      const item = {
        path: '/some',
        meta: { link: 'https://ext.com', isIframe: false }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
      const spy = vi.spyOn(window, 'open')
      handleMenuJump(item)
      expect(spy).toHaveBeenCalledWith('https://ext.com', '_blank')
    })

    it('有 link 且 isIframe=true 不应打开新窗口，应走 router.push', () => {
      const item = {
        path: '/outside/iframe/page',
        meta: { link: 'https://ext.com', isIframe: true }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
      handleMenuJump(item)
      expect(router.push).toHaveBeenCalledWith('/outside/iframe/page')
    })

    it('无 link 且 jumpToFirst=false 应直接 push path', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const item = { path: '/dashboard', meta: {} } as any
      handleMenuJump(item, false)
      expect(router.push).toHaveBeenCalledWith('/dashboard')
    })

    it('无子菜单且 jumpToFirst=true 应直接 push path', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const item = { path: '/dashboard', meta: {}, children: [] } as any
      handleMenuJump(item, true)
      expect(router.push).toHaveBeenCalledWith('/dashboard')
    })

    it('有子菜单且 jumpToFirst=true 应递归找到第一个可见叶子', () => {
      const item = {
        path: '/parent',
        meta: {},
        children: [
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          { path: '/hidden-child', meta: { isHide: true } } as any,
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          { path: '/visible-child', meta: {} } as any
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
      handleMenuJump(item, true)
      expect(router.push).toHaveBeenCalledWith('/visible-child')
    })

    it('第一个可见叶子是外部链接应打开新窗口', () => {
      const item = {
        path: '/parent',
        meta: {},
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        children: [{ path: '/child', meta: { link: 'https://child.com' } } as any]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
      const spy = vi.spyOn(window, 'open')
      handleMenuJump(item, true)
      expect(spy).toHaveBeenCalledWith('https://child.com', '_blank')
    })

    it('深层嵌套子菜单应递归找到最深叶子', () => {
      const item = {
        path: '/l1',
        meta: {},
        children: [
          {
            path: '/l2',
            meta: {},
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            children: [{ path: '/l3', meta: {} } as any]
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          } as any
        ]
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
      handleMenuJump(item, true)
      expect(router.push).toHaveBeenCalledWith('/l3')
    })
  })
})
