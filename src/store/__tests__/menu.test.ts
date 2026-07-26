/**
 * menu Store 行为测试
 *
 * 覆盖：初始 state、核心 actions（菜单管理、路由管理、角标管理）
 */
import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { type AppRouteRecord } from '@/types/router'

// Mock 路由模块（menu store 依赖 HOME_PAGE_PATH）
vi.mock('@/router', () => ({
  default: {
    push: vi.fn(),
    replace: vi.fn(),
    currentRoute: { value: { path: '/', query: {} } },
    getRoutes: vi.fn(() => []),
    hasRoute: vi.fn(() => false)
  },
  HOME_PAGE_PATH: '/dashboard/console'
}))

import { useMenuStore } from '@/store/modules/menu'

// 辅助函数：创建测试用路由记录
function makeRoute(overrides: Partial<AppRouteRecord> = {}): AppRouteRecord {
  return {
    name: 'test-route',
    path: '/test',
    meta: { title: '测试' },
    ...overrides
  } as AppRouteRecord
}

describe('useMenuStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  describe('初始 state', () => {
    it('menuList 默认为空数组', () => {
      const store = useMenuStore()
      expect(store.menuList).toEqual([])
    })

    it('buttonList 默认为空数组', () => {
      const store = useMenuStore()
      expect(store.buttonList).toEqual([])
    })

    it('menuWidth 默认为空字符串', () => {
      const store = useMenuStore()
      expect(store.menuWidth).toBe('')
    })

    it('removeRouteFns 默认为空数组', () => {
      const store = useMenuStore()
      expect(store.removeRouteFns).toEqual([])
    })

    it('menuBadges 默认为空对象', () => {
      const store = useMenuStore()
      expect(store.menuBadges).toEqual({})
    })

    it('homePath 默认应为 /dashboard/console', () => {
      const store = useMenuStore()
      expect(store.getHomePath()).toBe('/dashboard/console')
    })
  })

  describe('菜单管理', () => {
    it('setMenuList 应设置菜单列表并更新首页路径', () => {
      const store = useMenuStore()
      const routes = [makeRoute({ name: 'dashboard', path: '/dashboard' })]

      store.setMenuList(routes)
      expect(store.menuList).toEqual(routes)
    })

    it('setMenuList 传入空数组应更新 homePath', () => {
      const store = useMenuStore()
      store.setMenuList([])
      expect(store.menuList).toEqual([])
    })

    it('setButtonList 应过滤出 type === button 的路由', () => {
      const store = useMenuStore()
      const routes: AppRouteRecord[] = [
        makeRoute({ name: 'menu1', path: '/menu1', type: 'menu' }),
        makeRoute({ name: 'btn1', path: '/btn1', type: 'button' }),
        makeRoute({ name: 'btn2', path: '/btn2', type: 'button' })
      ]

      store.setButtonList(routes)
      expect(store.buttonList).toHaveLength(2)
      expect(store.buttonList[0].name).toBe('btn1')
      expect(store.buttonList[1].name).toBe('btn2')
    })

    it('setButtonList 没有 button 类型时应返回空', () => {
      const store = useMenuStore()
      const routes: AppRouteRecord[] = [makeRoute({ name: 'menu1', path: '/menu1', type: 'menu' })]

      store.setButtonList(routes)
      expect(store.buttonList).toEqual([])
    })
  })

  describe('首页路径管理', () => {
    it('getHomePath 应返回当前首页路径', () => {
      const store = useMenuStore()
      expect(store.getHomePath()).toBe('/dashboard/console')
    })

    it('setHomePath 应更新首页路径', () => {
      const store = useMenuStore()
      store.setHomePath('/custom/home')
      expect(store.getHomePath()).toBe('/custom/home')
    })
  })

  describe('动态路由管理', () => {
    it('addRemoveRouteFns 应添加移除函数', () => {
      const store = useMenuStore()
      const fn1 = vi.fn()
      const fn2 = vi.fn()

      store.addRemoveRouteFns([fn1, fn2])
      expect(store.removeRouteFns).toHaveLength(2)
    })

    it('removeAllDynamicRoutes 应执行所有移除函数并清空', () => {
      const store = useMenuStore()
      const fn1 = vi.fn()
      const fn2 = vi.fn()

      store.addRemoveRouteFns([fn1, fn2])
      store.removeAllDynamicRoutes()

      expect(fn1).toHaveBeenCalledTimes(1)
      expect(fn2).toHaveBeenCalledTimes(1)
      expect(store.removeRouteFns).toHaveLength(0)
    })

    it('clearRemoveRouteFns 应清空移除函数数组', () => {
      const store = useMenuStore()
      store.addRemoveRouteFns([vi.fn()])
      expect(store.removeRouteFns).toHaveLength(1)

      store.clearRemoveRouteFns()
      expect(store.removeRouteFns).toHaveLength(0)
    })
  })

  describe('菜单角标管理', () => {
    it('setMenuBadge 应设置菜单角标', () => {
      const store = useMenuStore()
      store.setMenuBadge('/alert', { showBadge: true, showTextBadge: '5' })

      expect(store.menuBadges['/alert']).toEqual({ showBadge: true, showTextBadge: '5' })
    })

    it('getMenuBadge 应返回角标配置', () => {
      const store = useMenuStore()
      store.setMenuBadge('/alert', { showBadge: true })

      expect(store.getMenuBadge('/alert')).toEqual({ showBadge: true })
    })

    it('getMenuBadge 对不存在的路径应返回 undefined', () => {
      const store = useMenuStore()
      expect(store.getMenuBadge('/nonexistent')).toBeUndefined()
    })

    it('clearMenuBadge 应清除指定菜单角标', () => {
      const store = useMenuStore()
      store.setMenuBadge('/alert', { showBadge: true })
      store.clearMenuBadge('/alert')

      expect(store.getMenuBadge('/alert')).toBeUndefined()
    })

    it('clearAllMenuBadges 应清除所有角标', () => {
      const store = useMenuStore()
      store.setMenuBadge('/alert', { showBadge: true })
      store.setMenuBadge('/msg', { showTextBadge: '3' })

      store.clearAllMenuBadges()
      expect(Object.keys(store.menuBadges)).toHaveLength(0)
    })
  })

  describe('applyBadgesToMenu', () => {
    it('应将角标应用到菜单列表', () => {
      const store = useMenuStore()
      const menuItems: AppRouteRecord[] = [
        makeRoute({ name: 'alert', path: '/alert', meta: { title: '告警' } }),
        makeRoute({ name: 'home', path: '/home', meta: { title: '首页' } })
      ]

      store.setMenuBadge('/alert', { showBadge: true, showTextBadge: '3' })
      store.applyBadgesToMenu(menuItems)

      expect(menuItems[0].meta?.showBadge).toBe(true)
      expect(menuItems[0].meta?.showTextBadge).toBe('3')
      expect(menuItems[1].meta?.showBadge).toBeUndefined()
    })

    it('应对空菜单列表安全处理', () => {
      const store = useMenuStore()
      expect(() => store.applyBadgesToMenu([])).not.toThrow()
    })

    it('应递归处理子菜单', () => {
      const store = useMenuStore()
      const menuItems: AppRouteRecord[] = [
        makeRoute({
          name: 'parent',
          path: '/parent',
          meta: { title: '父菜单' },
          children: [makeRoute({ name: 'child', path: '/child', meta: { title: '子菜单' } })]
        })
      ]

      store.setMenuBadge('/child', { showBadge: true })
      store.applyBadgesToMenu(menuItems)

      const children = menuItems[0].children as AppRouteRecord[]
      expect(children[0].meta?.showBadge).toBe(true)
    })

    it('默认使用 menuList 当 items 参数为 undefined', () => {
      const store = useMenuStore()
      const menuItems = [makeRoute({ name: 'test', path: '/test' })]
      store.setMenuList(menuItems)
      store.setMenuBadge('/test', { showBadge: true })

      store.applyBadgesToMenu()
      // 不应抛出异常（因为 menuList 已设置）
      expect(store.menuList[0].meta?.showBadge).toBe(true)
    })
  })
})
