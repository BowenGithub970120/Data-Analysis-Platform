/* eslint-disable no-console -- analytics dev mode uses console for debug output */
/**
 * 统一埋点 SDK
 *
 * 提供页面访问、页面离开、按钮点击、菜单点击等核心埋点事件的收集和上报。
 *
 * ## 核心功能
 *
 * - **pageView**：页面访问埋点（路由切换时自动触发）
 * - **pageLeave**：页面离开埋点（含停留时长）
 * - **buttonClick**：按钮点击埋点
 * - **menuClick**：菜单点击埋点
 *
 * ## 环境行为
 *
 * | 环境         | 行为                                  |
 * |-------------|---------------------------------------|
 * | 开发环境     | console.log 输出到控制台              |
 * | 生产环境     | navigator.sendBeacon 发送到后端 API   |
 * | 禁用 (env)  | 不执行任何操作（通过 VITE_ANALYTICS_ENABLED=false 控制） |
 *
 * ## 使用方式
 *
 * ```ts
 * // 在组件中使用
 * import { useAnalytics } from '@/utils/analytics'
 * const analytics = useAnalytics()
 * analytics.buttonClick('save', { page: 'settings' })
 *
 * // 在路由守卫中使用
 * import { analytics } from '@/utils/analytics'
 * analytics.pageView({ name: 'Dashboard', path: '/dashboard', meta: {} })
 * ```
 *
 * @module utils/analytics
 */

import { inject, provide, type InjectionKey } from 'vue'
import type { RouteLocationNormalized } from 'vue-router'
import { resolveApiUrl } from '@/utils/http/api-origin'

// ---------------------------------------------------------------------------
// 类型定义
// ---------------------------------------------------------------------------

/** 埋点事件类型 */
export type AnalyticsEventType = 'page_view' | 'page_leave' | 'button_click' | 'menu_click'

/** 页面访问事件数据 */
export interface PageViewData {
  name?: string | symbol | null
  path: string
  meta?: Record<string, unknown>
}

/** 页面离开事件数据 */
export interface PageLeaveData {
  name?: string | symbol | null
  path: string
  meta?: Record<string, unknown>
  /** 页面停留时长（毫秒） */
  duration: number
}

/** 按钮点击事件数据 */
export interface ButtonClickData {
  label: string
  context?: Record<string, unknown>
}

/** 菜单点击事件数据 */
export interface MenuClickData {
  menuName: string
  menuPath: string
  context?: Record<string, unknown>
}

/** 埋点事件载荷联合类型 */
export type AnalyticsPayload =
  | { type: 'page_view'; data: PageViewData }
  | { type: 'page_leave'; data: PageLeaveData }
  | { type: 'button_click'; data: ButtonClickData }
  | { type: 'menu_click'; data: MenuClickData }

// ---------------------------------------------------------------------------
// 环境判断
// ---------------------------------------------------------------------------

/** 埋点是否启用 */
function isAnalyticsEnabled(): boolean {
  // 环境变量显式禁用
  if (import.meta.env.VITE_ANALYTICS_ENABLED === 'false') {
    return false
  }
  // 开发环境默认不发送
  if (import.meta.env.DEV) {
    return false
  }
  return true
}

// ---------------------------------------------------------------------------
// Analytics 单例
// ---------------------------------------------------------------------------

/**
 * 统一埋点类（单例模式）
 *
 * 封装所有埋点事件的上报逻辑，根据环境自动选择输出方式。
 */
export class Analytics {
  private static instance: Analytics | null = null

  /** 后端埋点接收端点 */
  private readonly endpoint = '/api/analytics/events'

  /** 事件队列（用于批量发送，预留扩展） */
  private eventQueue: AnalyticsPayload[] = []

  /** 队列最大长度 */
  private readonly maxQueueSize = 50

  private constructor() {
    // 私有构造函数，确保单例
  }

  /**
   * 获取 Analytics 单例实例
   */
  static getInstance(): Analytics {
    if (!Analytics.instance) {
      Analytics.instance = new Analytics()
    }
    return Analytics.instance
  }

  /**
   * 页面访问埋点
   *
   * @param route - 包含路由名称、路径和元数据的对象
   */
  pageView(route: {
    name?: string | symbol | null
    path: string
    meta?: Record<string, unknown>
  }): void {
    const data: PageViewData = {
      name: route.name,
      path: route.path,
      meta: this.sanitizeMeta(route.meta)
    }
    this.send({ type: 'page_view', data })
  }

  /**
   * 页面离开埋点
   *
   * @param route - 上一个路由的信息
   * @param duration - 页面停留时长（毫秒）
   */
  pageLeave(
    route: { name?: string | symbol | null; path: string; meta?: Record<string, unknown> },
    duration: number
  ): void {
    const data: PageLeaveData = {
      name: route.name,
      path: route.path,
      meta: this.sanitizeMeta(route.meta),
      duration
    }
    this.send({ type: 'page_leave', data })
  }

  /**
   * 按钮点击埋点
   *
   * @param label - 按钮标识标签
   * @param context - 可选的上下文信息
   */
  buttonClick(label: string, context?: Record<string, unknown>): void {
    const data: ButtonClickData = { label, context }
    this.send({ type: 'button_click', data })
  }

  /**
   * 菜单点击埋点
   *
   * @param menuName - 菜单名称
   * @param menuPath - 菜单路径
   * @param context - 可选的上下文信息
   */
  menuClick(menuName: string, menuPath: string, context?: Record<string, unknown>): void {
    const data: MenuClickData = { menuName, menuPath, context }
    this.send({ type: 'menu_click', data })
  }

  /**
   * 发送埋点事件
   *
   * 根据环境决定输出方式：
   * - 开发环境：console.log
   * - 生产环境（启用）：navigator.sendBeacon
   * - 禁用：不执行任何操作
   *
   * @param payload - 埋点事件载荷
   */
  private send(payload: AnalyticsPayload): void {
    // 埋点未启用
    if (!isAnalyticsEnabled()) {
      // 开发环境下打印到控制台，便于调试
      if (import.meta.env.DEV) {
        this.logToConsole(payload)
      }
      return
    }

    // 加入队列（如果超过最大长度，移除最早的）
    this.eventQueue.push(payload)
    if (this.eventQueue.length > this.maxQueueSize) {
      this.eventQueue.shift()
    }

    // 生产环境：使用 sendBeacon 发送
    this.sendToServer(payload)
  }

  /**
   * 开发环境控制台输出
   *
   * @param payload - 埋点事件载荷
   */
  private logToConsole(payload: AnalyticsPayload): void {
    const timestamp = new Date().toISOString()
    const prefix = `[Analytics] ${timestamp}`

    switch (payload.type) {
      case 'page_view':
        console.log(
          `${prefix} 📄 PageView:`,
          payload.data.path,
          payload.data.name ? `(${String(payload.data.name)})` : ''
        )
        break
      case 'page_leave':
        console.log(
          `${prefix} 👋 PageLeave:`,
          payload.data.path,
          `duration=${payload.data.duration}ms`
        )
        break
      case 'button_click':
        console.log(`${prefix} 🔘 ButtonClick:`, payload.data.label, payload.data.context || '')
        break
      case 'menu_click':
        console.log(`${prefix} 📁 MenuClick:`, payload.data.menuName, `→ ${payload.data.menuPath}`)
        break
    }
  }

  /**
   * 通过 sendBeacon 发送到后端
   *
   * sendBeacon 在浏览器空闲时异步发送，不阻塞页面卸载，
   * 适合埋点场景（页面离开时也能可靠发送）。
   *
   * @param payload - 埋点事件载荷
   */
  private sendToServer(payload: AnalyticsPayload): void {
    try {
      const blob = new Blob([JSON.stringify(payload)], { type: 'application/json' })
      navigator.sendBeacon(resolveApiUrl(this.endpoint), blob)
    } catch {
      // sendBeacon 失败时静默处理，不影响业务逻辑
    }
  }

  /**
   * 清理路由元数据，移除不可序列化的值
   *
   * @param meta - 路由元数据
   * @returns 清理后的元数据
   */
  private sanitizeMeta(meta?: Record<string, unknown>): Record<string, unknown> {
    if (!meta) return {}

    const sanitized: Record<string, unknown> = {}
    for (const [key, value] of Object.entries(meta)) {
      // 跳过函数和不可序列化的值
      if (typeof value === 'function') continue
      if (value === undefined) continue
      sanitized[key] = value
    }
    return sanitized
  }
}

// ---------------------------------------------------------------------------
// 导出单例
// ---------------------------------------------------------------------------

/** Analytics 单例实例，可在非 Vue 上下文（如路由守卫）中直接使用 */
export const analytics = Analytics.getInstance()

// ---------------------------------------------------------------------------
// Vue Composable
// ---------------------------------------------------------------------------

/** useAnalytics 的 provide/inject key */
const ANALYTICS_KEY: InjectionKey<Analytics> = Symbol('analytics')

/**
 * 在 Vue 组件中使用的埋点 composable
 *
 * 提供类型安全的埋点方法，可在任何 Vue 组件中调用。
 *
 * @returns Analytics 实例
 *
 * @example
 * ```vue
 * <script setup lang="ts">
 * import { useAnalytics } from '@/utils/analytics'
 *
 * const analytics = useAnalytics()
 *
 * function handleSave() {
 *   analytics.buttonClick('save', { module: 'settings' })
 * }
 * </script>
 * ```
 */
export function useAnalytics(): Analytics {
  // 优先从 provide/inject 获取（支持测试环境注入 mock）
  const injected = inject(ANALYTICS_KEY, null)
  if (injected) return injected

  return analytics
}

/**
 * 提供自定义 Analytics 实例（用于测试或特定上下文）
 *
 * @param app - Vue 应用实例或组件上下文
 * @param instance - Analytics 实例
 */
export function provideAnalytics(instance: Analytics): void {
  provide(ANALYTICS_KEY, instance)
}

// ---------------------------------------------------------------------------
// 辅助函数：从 Vue Router 路由对象提取埋点数据
// ---------------------------------------------------------------------------

/**
 * 从 Vue Router 路由对象中提取用于埋点的路由信息
 *
 * @param route - Vue Router 路由对象
 * @returns 简化的路由信息（name, path, meta 中的关键字段）
 */
export function extractRouteInfo(route: RouteLocationNormalized): {
  name?: string | symbol | null
  path: string
  meta: Record<string, unknown>
} {
  return {
    name: route.name,
    path: route.fullPath,
    meta: {
      title: route.meta.title,
      authMark: route.meta.authMark,
      isHide: route.meta.isHide,
      keepAlive: route.meta.keepAlive
    }
  }
}
