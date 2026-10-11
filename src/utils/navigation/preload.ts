/**
 * 路由预加载工具
 *
 * 在登录成功后预加载路由，避免首次点击菜单时的延迟和"刷新"效果
 *
 * @module utils/navigation/preload
 */

import { router } from '@/router'
import { useMenuStore } from '@/store/modules/menu'
import type { RouteRegistry } from '@/router/core'
import type { AppRouteRecord } from '@/types'
import { logger } from '@/utils/logger'

// 路由注册器实例（与 beforeEach 守卫共享）
let routeRegistry: RouteRegistry | null = null

/**
 * 预加载路由
 * 在登录成功后调用，提前注册动态路由
 */
export async function preloadRoutes(): Promise<void> {
  try {
    // 动态导入路由核心类，避免打入主 chunk
    const {
      RouteRegistry: RR,
      MenuProcessor: MP,
      IframeRouteManager
    } = await import('@/router/core')
    const { default: TreeUtils } = await import('@utils/tree')
    const { useWorktabStore } = await import('@/store/modules/worktab')

    // 1. 创建路由注册器
    if (!routeRegistry) {
      routeRegistry = new RR(router)
    }

    // 2. 检查是否已注册
    if (routeRegistry.isRegistered()) {
      return
    }

    // 3. 获取菜单数据
    const menuProcessor = new MP()
    const menuList = await menuProcessor.getMenuList()

    // 4. 验证菜单数据
    if (!menuProcessor.validateMenuList(menuList)) {
      throw new Error('获取菜单列表失败')
    }

    // 5. 注册动态路由
    routeRegistry.register(menuList)

    // 6. 装配路由到 store
    const treeUtils = new TreeUtils({
      idKey: 'id',
      parentKey: 'parentId',
      childrenKey: 'children',
      deepClone: true
    })
    const menuStore = useMenuStore()
    menuStore.setMenuList(treeUtils.sortTreeByField(menuList, 'sort') as AppRouteRecord[])
    menuStore.addRemoveRouteFns(routeRegistry.getRemoveRouteFns() || [])

    // 7. 保存 iframe 路由
    IframeRouteManager.getInstance().save()

    // 8. 验证工作标签页
    useWorktabStore().validateWorktabs(router)
  } catch (error) {
    logger.error('[PreloadRoutes] 路由预加载失败:', error)
    // 不抛出错误，让路由守卫处理
  }
}

/**
 * 获取路由注册器实例
 * 供路由守卫使用，确保使用同一个实例
 */
export function getRouteRegistry(): RouteRegistry | null {
  return routeRegistry
}

/**
 * 重置路由注册器
 * 在登出时调用
 */
export function resetRouteRegistry(): void {
  if (routeRegistry) {
    routeRegistry.unregister()
    routeRegistry = null
  }
}
