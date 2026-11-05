/**
 * 菜单处理器
 *
 * 负责菜单数据的获取、过滤和处理
 *
 * @module router/core/MenuProcessor
 */

import type { AppRouteRecord } from '@/types/router'
import { useUserStore } from '@/store/modules/user'
import { useMenuStore } from '@/store/modules/menu'
import { useAppMode } from '@/composables'
import { fetchCurrentUserMenu } from '@/api/system/system-manage'
import { asyncRoutes } from '../routes/asyncRoutes'
import { RoutesAlias } from '../routesAlias'
import { hasViewComponent } from './component-loader'
import { formatMenuTitle } from '@/utils'

export class MenuProcessor {
  /** 菜单缓存（模块级，登录周期内复用） */
  private static cachedMenuList: AppRouteRecord[] | null = null
  private static lastFetchTime = 0
  private static CACHE_TTL = 5 * 60 * 1000 // 5 分钟

  /** 清除菜单缓存（登出时调用） */
  static clearCache(): void {
    MenuProcessor.cachedMenuList = null
    MenuProcessor.lastFetchTime = 0
  }

  /**
   * 获取菜单数据
   * 后端模式时若接口返回空或失败，自动回退到前端菜单。
   * 首次获取后缓存 5 分钟，避免每次导航都重新请求。
   */
  async getMenuList(): Promise<AppRouteRecord[]> {
    const now = Date.now()
    if (
      MenuProcessor.cachedMenuList &&
      now - MenuProcessor.lastFetchTime < MenuProcessor.CACHE_TTL
    ) {
      return MenuProcessor.cachedMenuList
    }

    const { isFrontendMode } = useAppMode()

    let menuList: AppRouteRecord[]
    if (isFrontendMode.value) {
      menuList = await this.processFrontendMenu()
    } else {
      try {
        menuList = await this.processBackendMenu()
        if (!menuList?.length) {
          console.warn(
            '[MenuProcessor] 后端菜单返回空数据，回退到前端菜单。' +
              '请检查 sys_menu 表是否已配置菜单数据。'
          )
          menuList = await this.processFrontendMenu()
          menuList = this.filterOutExceptionMenu(menuList)
        }
      } catch (err) {
        console.warn(
          '[MenuProcessor] 获取后端菜单失败，回退到前端菜单。错误信息:',
          (err as Error)?.message || err
        )
        menuList = await this.processFrontendMenu()
        menuList = this.filterOutExceptionMenu(menuList)
      }
    }

    // 注意：路径验证已禁用，因为 normalizeMenuPaths 会自动处理相对路径
    // 如果需要验证原始配置，应该在路由定义时进行静态检查
    // this.validateMenuPaths(menuList)

    // 规范化路径（将相对路径转换为完整路径）
    const result = this.normalizeMenuPaths(menuList)
    MenuProcessor.cachedMenuList = result
    MenuProcessor.lastFetchTime = Date.now()
    return result
  }

  /**
   * 按 meta.order 升序排列菜单（无 order 的排末尾）
   * 递归处理嵌套子菜单
   */
  private sortByOrder(menuList: AppRouteRecord[]): AppRouteRecord[] {
    return menuList
      .map((item) => {
        if (item.children?.length) {
          return { ...item, children: this.sortByOrder(item.children) }
        }
        return item
      })
      .sort((a, b) => {
        const orderA = a.meta?.order ?? Infinity
        const orderB = b.meta?.order ?? Infinity
        return orderA - orderB
      })
  }

  /**
   * 按 sort 字段升序排列菜单（后端模式专用，数据库 sys_menu.sort）
   * 无 sort 的排末尾；递归处理嵌套子菜单
   */
  private sortByField(menuList: AppRouteRecord[], field: string): AppRouteRecord[] {
    return menuList
      .map((item) => {
        if (item.children?.length) {
          return { ...item, children: this.sortByField(item.children, field) }
        }
        return item
      })
      .sort((a, b) => {
        const valA = (a as unknown as Record<string, unknown>)[field] as number | undefined
        const valB = (b as unknown as Record<string, unknown>)[field] as number | undefined
        return (valA ?? Infinity) - (valB ?? Infinity)
      })
  }

  /**
   * 处理前端控制模式的菜单
   */
  private async processFrontendMenu(): Promise<AppRouteRecord[]> {
    const userStore = useUserStore()
    const roles = userStore.info?.roles

    let menuList = [...asyncRoutes]

    // 根据角色过滤菜单
    if (roles && roles.length > 0) {
      menuList = this.filterMenuByRoles(menuList, roles)
    }

    // 按 meta.order 排序
    menuList = this.sortByOrder(menuList)

    return this.filterEmptyMenus(menuList)
  }

  /**
   * 处理后端控制模式的菜单
   * API 返回格式: { data: MenuItem[] } (扁平列表)
   * 带超时保护（10s），避免 Supabase 不可达时阻塞路由初始化
   */
  private async processBackendMenu(): Promise<AppRouteRecord[]> {
    const result = await Promise.race([
      fetchCurrentUserMenu(),
      new Promise<never>((_, reject) =>
        setTimeout(() => reject(new Error('获取后端菜单超时（10s）')), 10000)
      )
    ])
    const rawData = result?.data
    const flatList = (Array.isArray(rawData) ? rawData : []) as unknown as AppRouteRecord[]

    // 保存按钮数据到 store
    const menuStore = useMenuStore()
    menuStore.setButtonList(flatList)

    // 将扁平列表转换为树形结构
    const treeMenu = this.buildMenuTree(flatList)

    // 按 sort 字段排序（数据库 sys_menu.sort）
    const sortedTree = this.sortByField(treeMenu, 'sort')

    // 剔除指向已删除 .vue 的「幽灵菜单」：sys_menu 与前端路由表是两套独立真相源，
    // 删页面时漏改 DB 会让 ComponentLoader 渲染「组件未找到」错误页。
    return this.filterEmptyMenus(this.filterMissingViewComponents(sortedTree))
  }

  /**
   * 剔除后端菜单中 component 指向不存在 .vue 文件的记录。
   *
   * 后端菜单模式（rbac）下菜单来自 sys_menu，Q-P0（ADR-054）删 strategy-workbench /
   * strategy-template / paper-trade / live-trading 时只清了前端路由与目录，DB 记录残留，
   * 于是侧边栏仍显示这些项、点进去得到「组件未找到」。
   * 这里做装配前的最后一道防线，使数据层滞后不再转化为用户可见故障。
   */
  private filterMissingViewComponents(menuList: AppRouteRecord[]): AppRouteRecord[] {
    return menuList
      .map((item) => {
        if (item.children?.length) {
          return { ...item, children: this.filterMissingViewComponents(item.children) }
        }
        return item
      })
      .filter((item) => {
        const component = item.component
        if (!component || typeof component !== 'string') return true
        // Layout / iframe / 外链由 RouteTransformer 特殊处理，不走 ComponentLoader
        if (component === RoutesAlias.Layout || item.meta?.isIframe === true || item.meta?.link) {
          return true
        }
        if (hasViewComponent(component)) return true
        console.warn(
          `[MenuProcessor] 后端菜单 "${item.path}" 指向不存在的组件 "${component}"，已跳过。` +
            '请同步清理 sys_menu（前端页面已删除但 DB 记录残留）。'
        )
        return false
      })
  }

  /**
   * 将扁平的菜单列表转换为树形结构
   */
  private buildMenuTree(flatList: AppRouteRecord[]): AppRouteRecord[] {
    if (!flatList || flatList.length === 0) return []

    // 创建 id 到菜单项的映射
    const menuMap = new Map<string, AppRouteRecord>()
    const result: AppRouteRecord[] = []

    // 第一遍：创建所有菜单项的副本
    flatList.forEach((item) => {
      menuMap.set(item.id as string, { ...item, children: [] })
    })

    // 第二遍：建立父子关系
    flatList.forEach((item) => {
      const menuItem = menuMap.get(item.id as string)
      if (!menuItem) return

      if (item.parentId) {
        // 有父级，添加到父级的 children 中
        const parent = menuMap.get(item.parentId as string)
        if (parent) {
          if (!parent.children) {
            parent.children = []
          }
          parent.children.push(menuItem)
        } else {
          // 父级不存在，作为根节点
          result.push(menuItem)
        }
      } else {
        // 没有父级，是根节点
        result.push(menuItem)
      }
    })

    // 清理空的 children 数组
    const cleanEmptyChildren = (items: AppRouteRecord[]): AppRouteRecord[] => {
      return items.map((item) => {
        if (item.children && item.children.length === 0) {
          const { ...rest } = item
          return rest as AppRouteRecord
        }
        if (item.children && item.children.length > 0) {
          return {
            ...item,
            children: cleanEmptyChildren(item.children)
          }
        }
        return item
      })
    }

    return cleanEmptyChildren(result)
  }

  /**
   * 后端回退到前端菜单时，移除「异常页面」路由，避免用户已删除后仍显示
   */
  private filterOutExceptionMenu(menuList: AppRouteRecord[]): AppRouteRecord[] {
    return menuList
      .filter((item) => item.path !== '/exception' && item.name !== 'Exception')
      .map((item) => {
        if (!item.children?.length) return item
        return { ...item, children: this.filterOutExceptionMenu(item.children) }
      })
  }

  /**
   * 根据角色过滤菜单
   */
  private filterMenuByRoles(menu: AppRouteRecord[], roles: string[]): AppRouteRecord[] {
    return menu.reduce((acc: AppRouteRecord[], item) => {
      const itemRoles = item.meta?.roles
      const hasPermission = !itemRoles || itemRoles.some((role) => roles?.includes(role))

      if (hasPermission) {
        const filteredItem = { ...item }
        if (filteredItem.children?.length) {
          filteredItem.children = this.filterMenuByRoles(filteredItem.children, roles)
        }
        acc.push(filteredItem)
      }

      return acc
    }, [])
  }

  /**
   * 递归过滤空菜单项
   */
  private filterEmptyMenus(menuList: AppRouteRecord[]): AppRouteRecord[] {
    return menuList
      .map((item) => {
        // 如果有子菜单，先递归过滤子菜单
        if (item.children && item.children.length > 0) {
          const filteredChildren = this.filterEmptyMenus(item.children)
          return {
            ...item,
            children: filteredChildren
          }
        }
        return item
      })
      .filter((item) => {
        // 目录类型菜单（含无子项的空目录）始终保留
        if (item.type === 'folder') {
          return true
        }

        // 如果定义了 children 属性（即使是空数组），说明这是一个目录菜单，应该保留
        if ('children' in item && item.type !== 'button') {
          return true
        }

        // 如果有外链或 iframe，保留
        if (item.meta?.isIframe === true || item.meta?.link) {
          return true
        }

        // 如果有有效的 component，保留
        if (item.component && item.component !== '' && item.component !== RoutesAlias.Layout) {
          return true
        }

        // 其他情况过滤掉
        return false
      })
  }

  /**
   * 验证菜单列表是否有效
   */
  validateMenuList(menuList: AppRouteRecord[]): boolean {
    return Array.isArray(menuList) && menuList.length > 0
  }

  /**
   * 规范化菜单路径
   * 将相对路径转换为完整路径，确保菜单跳转正确
   */
  private normalizeMenuPaths(menuList: AppRouteRecord[], parentPath = ''): AppRouteRecord[] {
    return menuList.map((item) => {
      // 构建完整路径
      const fullPath = this.buildFullPath(item.path || '', parentPath)

      // 递归处理子菜单
      const children = item.children?.length
        ? this.normalizeMenuPaths(item.children, fullPath)
        : item.children

      return {
        ...item,
        path: fullPath,
        children
      }
    })
  }

  /**
   * 验证菜单路径配置
   * 检测非一级菜单是否错误使用了 / 开头的路径
   */
  private validateMenuPaths(menuList: AppRouteRecord[], level = 1, parentPath = ''): void {
    menuList.forEach((route) => {
      const currentPath = route.path || ''

      // 先递归检查子路由（在处理当前路由之前）
      if (route.children?.length) {
        const parentName = String(route.name || route.path || '未知路由')

        route.children.forEach((child) => {
          const childPath = child.path || ''

          // 跳过合法的绝对路径：外部链接和 iframe 路由
          if (this.isValidAbsolutePath(childPath)) return

          // 检测非法的绝对路径：只有在不是从父路径继承的情况下才报错
          // 如果子路径以父路径开头，说明已经被规范化了，跳过验证
          if (childPath.startsWith('/') && !childPath.startsWith(currentPath + '/')) {
            this.logPathError(child, childPath, parentName, level)
          }
        })

        // 递归检查更深层级的子路由，传递当前完整路径
        const fullPath = parentPath ? `${parentPath}/${currentPath}` : currentPath
        this.validateMenuPaths(route.children, level + 1, fullPath)
      }
    })
  }

  /**
   * 判断是否为合法的绝对路径
   */
  private isValidAbsolutePath(path: string): boolean {
    return (
      path.startsWith('http://') ||
      path.startsWith('https://') ||
      path.startsWith('/outside/iframe/')
    )
  }

  /**
   * 输出路径配置错误日志
   */
  private logPathError(
    route: AppRouteRecord,
    path: string,
    parentName: string,
    level: number
  ): void {
    const routeName = String(route.name || path || '未知路由')
    const menuTitle = route.meta?.title || routeName
    const suggestedPath = path.split('/').pop() || path.slice(1)

    console.error(
      `[路由配置错误] 菜单 "${formatMenuTitle(menuTitle)}" (name: ${routeName}, path: ${path}) 配置错误\n` +
        `  位置: ${parentName} > ${routeName}\n` +
        `  问题: ${level + 1}级菜单的 path 不能以 / 开头\n` +
        `  当前配置: path: '${path}'\n` +
        `  应该改为: path: '${suggestedPath}'`
    )
  }

  /**
   * 构建完整路径
   */
  private buildFullPath(path: string, parentPath: string): string {
    if (!path) return ''

    // 外部链接直接返回
    if (path.startsWith('http://') || path.startsWith('https://')) {
      return path
    }

    // 如果已经是绝对路径，直接返回
    if (path.startsWith('/')) {
      return path
    }

    // 拼接父路径和当前路径
    if (parentPath) {
      // 移除父路径末尾的斜杠，移除子路径开头的斜杠，然后拼接
      const cleanParent = parentPath.replace(/\/$/, '')
      const cleanChild = path.replace(/^\//, '')
      return `${cleanParent}/${cleanChild}`
    }

    // 没有父路径，添加前导斜杠
    return `/${path}`
  }
}
