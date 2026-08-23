/**
 * 前端路由同步到数据库脚本
 *
 * 功能：将前端路由配置自动同步到 Supabase 数据库。
 * 使用：系统管理员通过菜单管理页面手动触发，或 CI/CD 自动化调用。
 */

import { routeModules } from '@/router/modules'
import { syncMenusFromRoutes } from '@/api/system/system-manage'
import { ElMessage } from '@/utils/element'
import { logger } from '@/utils/logger'
import type { AppRouteRecord } from '@/types/router'

/**
 * 规范化组件路径
 * 确保组件路径格式正确，避免路由无法匹配
 */
function normalizeComponentPath(component: string | (() => Promise<unknown>)): string {
  if (!component) return ''

  // 如果 component 是函数（异步组件），无法提取路径，返回空字符串
  if (typeof component !== 'string') return ''

  // 特殊处理：保留 Layout 组件路径 /index/index
  if (component === '/index/index' || component === 'Layout') {
    return '/index/index'
  }

  // 移除 /index.vue 后缀
  component = component.replace(/\/index\.vue$/, '')

  // 移除 .vue 后缀
  component = component.replace(/\.vue$/, '')

  // 移除末尾的 /index 后缀（但不是 /index/index）
  if (component !== '/index/index') {
    component = component.replace(/\/index$/, '')
  }

  // 确保以 / 开头（除了空字符串和特殊组件）
  if (component && !component.startsWith('/') && component !== 'Layout') {
    component = '/' + component
  }

  return component
}

/**
 * 将路由树转换为扁平列表（适配数据库格式）
 * 注意：与菜单管理页面的 buildMenuListFromRoutes 保持完全一致
 */
export function routesToMenuList(
  routes: AppRouteRecord[],
  parentPath: string | null = null,
  startSort = 0
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): Array<Record<string, any>> {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const list: Array<Record<string, any>> = []

  if (!Array.isArray(routes)) return list

  routes.forEach((route, index) => {
    // 构建完整路径
    const pathSegment = route.path || ''
    const fullPath = parentPath
      ? `${parentPath.replace(/\/$/, '')}/${pathSegment.replace(/^\//, '')}`.replace(/\/+/g, '/')
      : pathSegment || '/'

    // 使用路径作为 ID
    const id = fullPath || `route-${parentPath}-${index}`

    // 判断是否有子菜单
    const hasChildren = !!(route.children && route.children.length > 0)

    // 确定类型
    let type = 'menu'
    if (hasChildren) {
      type = 'folder'
    } else if (route.meta?.isAuthButton) {
      type = 'button'
    }

    // 规范化组件路径
    const normalizedComponent = normalizeComponentPath(route.component || '')

    // 构建菜单项
    const menuItem = {
      id,
      parentId: parentPath,
      path: fullPath, // 使用完整路径
      name: route.name || '',
      component: normalizedComponent,
      type,
      sort: startSort + index,
      meta: {
        title: route.meta?.title || '',
        icon: route.meta?.icon || '',
        isHide: route.meta?.isHide || route.meta?.hidden || false,
        isEnable: route.meta?.isEnable !== false,
        keepAlive: route.meta?.keepAlive || false,
        isIframe: route.meta?.isIframe || false,
        link: route.meta?.link || '',
        roles: route.meta?.roles || [],
        fixedTab: route.meta?.fixedTab || false,
        group: route.meta?.group || ''
      }
    }

    list.push(menuItem)

    // 递归处理子菜单
    if (hasChildren && route.children) {
      list.push(...routesToMenuList(route.children, fullPath, 0))
    }
  })

  return list
}

/**
 * 执行同步
 */
export async function syncFrontendRoutesToDatabase() {
  try {
    // 转换路由为菜单列表
    const menuList = routesToMenuList(routeModules)

    // 同步到数据库（replace: true 会删除数据库中多余的菜单）
    const result = await syncMenusFromRoutes(menuList, { replace: true })

    if (result.error) {
      logger.error('❌ 同步失败：', result.error)
      ElMessage.error('同步失败：' + result.error)
      return false
    }

    ElMessage.success(`同步成功！共同步 ${menuList.length} 条菜单`)

    return true
  } catch (error) {
    logger.error('❌ 同步过程出错：', error)
    ElMessage.error('同步过程出错：' + (error instanceof Error ? error.message : '未知错误'))
    return false
  }
}

/**
 * 对比前端路由和数据库菜单的差异
 */
export async function compareFrontendAndBackend() {
  try {
    const { fetchGetMenuList } = await import('@/api/system/system-manage')

    // 获取前端路由
    const frontendMenus = routesToMenuList(routeModules)

    // 获取数据库菜单
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const result = await fetchGetMenuList({} as any)
    const backendMenus = result?.data || []

    // 找出前端有但数据库没有的
    const frontendOnly = frontendMenus.filter(
      (fm) => !backendMenus.some((bm: { id: string }) => bm.id === fm.id)
    )

    // 找出数据库有但前端没有的
    const backendOnly = backendMenus.filter(
      (bm: { id: string }) => !frontendMenus.some((fm) => fm.id === bm.id)
    )

    if (frontendOnly.length > 0) {
      logger.info(
        '前端独有菜单:',
        frontendOnly.map((m) => m.id)
      )
    }

    if (backendOnly.length > 0) {
      logger.info(
        '后端独有菜单:',
        backendOnly.map((m: { id: string }) => m.id)
      )
    }

    if (frontendOnly.length === 0 && backendOnly.length === 0) {
      ElMessage.success('前后端菜单完全一致！')
    } else {
      ElMessage.warning('前后端菜单存在差异，建议执行同步')
    }

    return {
      frontendMenus,
      backendMenus,
      frontendOnly,
      backendOnly
    }
  } catch (error) {
    logger.error('❌ 对比过程出错：', error)
    return null
  }
}

// 导出给外部使用
export default {
  syncFrontendRoutesToDatabase,
  compareFrontendAndBackend,
  routesToMenuList
}
