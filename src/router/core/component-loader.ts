/**
 * 组件加载器
 *
 * 负责动态加载 Vue 组件
 *
 * @module router/core/ComponentLoader
 */

import { h } from 'vue'

/**
 * views 下所有 .vue 的静态映射（模块级单例）。
 * ComponentLoader 与「后端菜单组件存在性校验」共用同一份映射与同一套路径规则，
 * 避免两套独立真相源各自漂移。
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
const VIEW_MODULES: Record<string, () => Promise<any>> = import.meta.glob('../../views/**/*.vue')

/**
 * 组件路径规范化 + 安全校验。
 * 注意：以 / 开头的路径（如 /index/index, /dashboard/console）是合法的业务路径，
 * 统一在此处理，不做拦截。
 */
function normalizeComponentPath(path: string): string {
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
 * 判断一个 component 字符串是否指向真实存在的 .vue 文件。
 *
 * 后端菜单模式（VITE_ACCESS_MODE=rbac）下，菜单来自 sys_menu 表，与前端路由表是
 * 两套独立真相源。删除前端页面时若漏改 DB，残留菜单项会被注册成路由并渲染
 * 「组件未找到」错误页（ADR-054 删 strategy-workbench 壳时即发生）。
 * MenuProcessor 用本函数在装配前剔除这类幽灵菜单。
 */
export function hasViewComponent(componentPath: string): boolean {
  if (!componentPath) return false
  try {
    const normalized = normalizeComponentPath(componentPath)
    return Boolean(
      VIEW_MODULES[`../../views${normalized}.vue`] ||
      VIEW_MODULES[`../../views${normalized}/index.vue`]
    )
  } catch {
    // 路径校验失败一律视为「组件不存在」，交由上层过滤
    return false
  }
}

export class ComponentLoader {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 泛型 any（动态响应/引用，运行时结构未知）
  private modules: Record<string, () => Promise<any>> = VIEW_MODULES

  private normalizePath(path: string): string {
    return normalizeComponentPath(path)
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
