/**
 * 路由级自动 PV 埋点守卫
 *
 * 利用 Vue Router 的 beforeEach / afterEach 钩子自动记录页面访问（PV）和页面离开事件。
 *
 * ## 主要功能
 *
 * - **beforeEach**：记录路由进入时间戳（performance.now()）
 * - **afterEach**：计算上一页停留时长 → 发送 pageLeave + pageView 事件
 * - 自动携带路由元数据：route.name、route.path、route.meta.title、route.meta.authMark
 *
 * ## 集成方式
 *
 * 作为独立模块导入，不修改现有的 beforeEach.ts / afterEach.ts：
 *
 * ```ts
 * import { setupAnalyticsGuard } from './guards/analyticsGuard'
 * setupAnalyticsGuard(router)
 * ```
 *
 * @module router/guards/analyticsGuard
 */

import type { Router, RouteLocationNormalized } from 'vue-router'
import { analytics, extractRouteInfo } from '@/utils/analytics'

/**
 * 存储每个导航的进入时间戳
 * key: 使用 Symbol 或递增 ID 标识每次导航
 * 这里使用路径作为 key（简化方案，同一路径快速切换时可能有竞态，
 * 但对于 PV 埋点场景，使用 performance.now 差值已足够准确）
 */
let entryTime = 0

/** 上一个路由的快照（用于 pageLeave 事件） */
let previousRoute: {
  name?: string | symbol | null
  path: string
  meta: Record<string, unknown>
} | null = null

/**
 * 设置路由级自动埋点守卫
 *
 * 注册 beforeEach 和 afterEach 钩子，自动采集 PV 数据。
 * 此函数不破坏现有的守卫链，作为独立模块运行。
 *
 * @param router - Vue Router 实例
 *
 * @example
 * ```ts
 * import { setupAnalyticsGuard } from './guards/analyticsGuard'
 * setupAnalyticsGuard(router)
 * ```
 */
export function setupAnalyticsGuard(router: Router): void {
  // 前置守卫：记录进入时间
  router.beforeEach((_to: RouteLocationNormalized, _from: RouteLocationNormalized) => {
    entryTime = performance.now()
  })

  // 后置守卫：发送 PV 埋点
  router.afterEach((to: RouteLocationNormalized, _from: RouteLocationNormalized) => {
    // 计算停留时长（毫秒）
    const duration = entryTime > 0 ? Math.round(performance.now() - entryTime) : 0

    // 发送上一页的离开事件
    if (previousRoute && previousRoute.path !== to.fullPath) {
      analytics.pageLeave(previousRoute, duration)
    }

    // 提取并发送当前页的 PV 事件
    const routeInfo = extractRouteInfo(to)
    analytics.pageView(routeInfo)

    // 更新上一页快照
    previousRoute = routeInfo
  })
}

/**
 * 重置埋点守卫状态
 * 用于测试环境或 HMR 热更新时清理状态
 */
export function resetAnalyticsGuardState(): void {
  entryTime = 0
  previousRoute = null
}
