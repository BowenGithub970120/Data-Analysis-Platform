/**
 * 组件加载器
 *
 * 负责动态加载 Vue 组件
 *
 * @module router/core/ComponentLoader
 */

import { h } from 'vue'

export class ComponentLoader {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  private modules: Record<string, () => Promise<any>>

  constructor() {
    // 动态导入 views 目录下所有 .vue 组件
    this.modules = import.meta.glob('../../views/**/*.vue')
  }

  /**
   * 路径安全校验 — 禁止路径遍历、禁止空路径
   * 注意：以 / 开头的路径（如 /index/index, /dashboard/console）是合法的业务路径，
   * normalizePath 会统一处理规范化，此处不做拦截。
   */
  private validatePath(path: string): void {
    if (!path || !path.trim()) {
      throw new Error('[ComponentLoader] 组件路径为空')
    }
    // 禁止路径遍历 (../ 或 ..\\)
    if (/\.\./.test(path)) {
      throw new Error(`[ComponentLoader] 禁止路径遍历: ${path}`)
    }
    // 禁止 Windows 绝对路径 (C:\..., D:\...)
    if (/^[a-zA-Z]:[/\\]/.test(path)) {
      throw new Error(`[ComponentLoader] 禁止 Windows 绝对路径: ${path}`)
    }
  }

  private normalizePath(path: string): string {
    this.validatePath(path)

    let normalized = path.trim().replace(/\\/g, '/').replace(/\/+/g, '/')

    normalized = normalized.replace(/^\/src\/views/, '')
    normalized = normalized.replace(/^src\/views/, '')
    normalized = normalized.replace(/^\.\.\/\.\.\/views/, '')
    normalized = normalized.replace(/^\/views/, '')
    normalized = normalized.replace(/^views/, '')

    if (!normalized.startsWith('/')) {
      normalized = `/${normalized}`
    }

    return normalized.replace(/\/index$/, '')
  }

  /**
   * 加载组件
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  load(componentPath: string): () => Promise<any> {
    if (!componentPath) {
      return this.createEmptyComponent()
    }

    const normalizedPath = this.normalizePath(componentPath)

    // 构建可能的路径
    const fullPath = `../../views${normalizedPath}.vue`
    const fullPathWithIndex = `../../views${normalizedPath}/index.vue`

    // 先尝试直接路径，再尝试添加/index的路径
    const module = this.modules[fullPath] || this.modules[fullPathWithIndex]

    if (!module) {
      if (import.meta.env.DEV) {
        console.error(
          `[ComponentLoader] 未找到组件: ${componentPath}，尝试过的路径: ${fullPath} 和 ${fullPathWithIndex}`
        )
        console.error('[ComponentLoader] 可用的模块路径:', Object.keys(this.modules))
      } else {
        console.warn(`[ComponentLoader] 组件未找到: ${componentPath}`)
      }
      return this.createErrorComponent(componentPath)
    }

    return module
  }

  /**
   * 加载布局组件
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  loadLayout(): () => Promise<any> {
    return () => import('@/views/index/index.vue')
  }

  /**
   * 加载 iframe 组件
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  loadIframe(): () => Promise<any> {
    return () => import('@/views/outside/Iframe.vue')
  }

  /**
   * 创建空组件
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  private createEmptyComponent(): () => Promise<any> {
    return () =>
      Promise.resolve({
        render() {
          return h('div', {})
        }
      })
  }

  /**
   * 创建错误提示组件
   */
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  private createErrorComponent(componentPath: string): () => Promise<any> {
    return () =>
      Promise.resolve({
        render() {
          return h('div', { class: 'route-error' }, `组件未找到: ${componentPath}`)
        }
      })
  }
}
