/**
 * 菜单状态管理模块
 *
 * 提供菜单数据和动态路由的状态管理
 *
 * ## 主要功能
 *
 * - 菜单列表存储和管理（运行时缓存，不持久化）
 * - 首页路径配置
 * - 动态路由注册和移除
 * - 路由移除函数管理
 * - 菜单宽度配置
 * - 菜单角标管理
 *
 * ## 使用场景
 *
 * - 动态菜单加载和渲染
 * - 路由权限控制
 * - 首页路径动态设置
 * - 登出时清理动态路由
 * - 菜单角标显示（如未读通知数）
 *
 * ## 工作流程
 *
 * 1. 每次登录从后端获取最新菜单数据
 * 2. 设置菜单列表和首页路径
 * 3. 注册动态路由并保存移除函数
 * 4. 登出时调用移除函数清理路由
 * 5. 动态更新菜单角标（如告警数量）
 *
 * ## 优化说明
 *
 * - 不再持久化菜单数据，避免权限变更后菜单不同步
 * - 每次登录都从后端获取最新菜单，确保数据一致性
 *
 * @module store/modules/menu
 */
import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import { type AppRouteRecord } from '@/types/router'
import { getFirstMenuPath } from '@/utils'
import { HOME_PAGE_PATH } from '@/router'
/**
 * 菜单角标数据类型
 */
export interface MenuBadge {
  /** 是否显示圆点角标 */
  showBadge?: boolean
  /** 文字角标（如未读数量） */
  showTextBadge?: string
}

/**
 * 菜单状态管理
 * 管理应用的菜单列表、首页路径、菜单宽度和动态路由移除函数
 * 注意：不再持久化，每次登录从后端获取
 */
export const useMenuStore = defineStore('menuStore', () => {
  /** 首页路径 */
  const homePath = ref(HOME_PAGE_PATH)
  /** 菜单列表 */
  const menuList = ref<AppRouteRecord[]>([])
  /*按钮列表*/
  const buttonList = ref<AppRouteRecord[]>([])
  /** 菜单宽度 */
  const menuWidth = ref('')
  /** 存储路由移除函数的数组 */
  const removeRouteFns = ref<(() => void)[]>([])
  /** 菜单角标映射（菜单路径 -> 角标配置） */
  const menuBadges = reactive<Record<string, MenuBadge>>({})

  /**
   * 设置菜单列表
   * @param list 菜单路由记录数组
   */
  const setMenuList = (list: AppRouteRecord[]) => {
    menuList.value = list
    setHomePath(HOME_PAGE_PATH || getFirstMenuPath(list))
  }

  /**
   * 设置菜单列表
   * @param list 菜单路由记录数组
   */
  const setButtonList = (list: AppRouteRecord[]) => {
    buttonList.value = list.filter((item) => item.type === 'button')
  }

  /**
   * 获取首页路径
   * @returns 首页路径字符串
   */
  const getHomePath = () => homePath.value

  /**
   * 设置主页路径
   * @param path 主页路径
   */
  const setHomePath = (path: string) => {
    homePath.value = path
  }

  /**
   * 添加路由移除函数
   * @param fns 要添加的路由移除函数数组
   */
  const addRemoveRouteFns = (fns: (() => void)[]) => {
    removeRouteFns.value.push(...fns)
  }

  /**
   * 移除所有动态路由
   * 执行所有存储的路由移除函数并清空数组
   */
  const removeAllDynamicRoutes = () => {
    removeRouteFns.value.forEach((fn) => fn())
    removeRouteFns.value = []
  }

  /**
   * 清空路由移除函数数组
   */
  const clearRemoveRouteFns = () => {
    removeRouteFns.value = []
  }

  /**
   * 设置菜单角标
   * @param menuPath 菜单路径或名称
   * @param badge 角标配置
   */
  const setMenuBadge = (menuPath: string, badge: MenuBadge) => {
    menuBadges[menuPath] = badge
  }

  /**
   * 清除菜单角标
   * @param menuPath 菜单路径或名称
   */
  const clearMenuBadge = (menuPath: string) => {
    delete menuBadges[menuPath]
  }

  /**
   * 清除所有菜单角标
   */
  const clearAllMenuBadges = () => {
    Object.keys(menuBadges).forEach((key) => {
      delete menuBadges[key]
    })
  }

  /**
   * 获取菜单角标
   * @param menuPath 菜单路径或名称
   * @returns 角标配置或 undefined
   */
  const getMenuBadge = (menuPath: string): MenuBadge | undefined => {
    return menuBadges[menuPath]
  }

  /**
   * 应用角标到菜单列表
   * 递归遍历菜单列表，根据 menuBadges 设置 meta 中的角标属性
   * @param items 菜单列表（可选，默认使用 menuList）
   */
  const applyBadgesToMenu = (items?: AppRouteRecord[]) => {
    const list = items || menuList.value
    if (!list || list.length === 0) return

    for (const item of list) {
      // 检查当前菜单项是否有角标配置
      const badge = menuBadges[item.path || '']
      if (badge) {
        if (!item.meta) item.meta = { title: '' }
        item.meta.showBadge = badge.showBadge
        item.meta.showTextBadge = badge.showTextBadge
      }

      // 递归处理子菜单
      if (item.children && item.children.length > 0) {
        applyBadgesToMenu((item.children ?? []) as AppRouteRecord[])
      }
    }
  }

  return {
    menuList,
    buttonList,
    menuWidth,
    removeRouteFns,
    menuBadges,
    setMenuList,
    setButtonList,
    getHomePath,
    setHomePath,
    addRemoveRouteFns,
    removeAllDynamicRoutes,
    clearRemoveRouteFns,
    setMenuBadge,
    clearMenuBadge,
    clearAllMenuBadges,
    getMenuBadge,
    applyBadgesToMenu
  }
})
