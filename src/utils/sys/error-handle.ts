/**
 * 全局错误处理模块
 *
 * 提供统一的错误捕获和处理机制
 *
 * ## 主要功能
 *
 * - Vue 运行时错误捕获（组件错误、生命周期错误等）
 * - 全局脚本错误捕获（语法错误、运行时错误等）
 * - Promise 未捕获错误处理（unhandledrejection）
 * - 静态资源加载错误监控（图片、脚本、样式等）
 * - HTTP 层统一错误拦截（P2-6：通过 auth-fetch 的 GlobalErrorHandler）
 * - 错误日志记录和上报
 * - 统一的错误处理入口
 *
 * ## 使用场景
 * - 应用启动时安装全局错误处理器
 * - 捕获和记录所有类型的错误
 * - 错误上报到监控平台
 * - 提升应用稳定性和可维护性
 * - 问题排查和调试
 *
 * ## 错误类型
 *
 * - VueError: Vue 组件相关错误
 * - ScriptError: JavaScript 脚本错误
 * - PromiseError: Promise 未捕获的 rejection
 * - ResourceError: 静态资源加载失败
 * - HttpError: HTTP 请求层错误（网络/非2xx）
 *
 * @module utils/sys/error-handle
 */
import type { App } from 'vue'
import { ElNotification } from '@/utils/element'
import { setGlobalErrorHandler } from '@/utils/http/auth-fetch'

/**
 * Vue 运行时错误处理 — 捕获后展示友好提示，避免白屏
 */
export function vueErrorHandler(err: unknown, instance: unknown, info: string) {
  console.error('[VueError]', err, info, instance)

  // 向用户展示友好提示（避免频繁弹窗：同一消息 5s 内去重）
  const _msg = err instanceof Error ? err.message : String(err)
  const dedupeKey = `__vue_err_ts__`
  const now = Date.now()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- window 自定义属性（DOM 全局增强边界）
  if (!(window as any)[dedupeKey] || now - (window as any)[dedupeKey] > 5000) {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- window 自定义属性（DOM 全局增强边界）
    ;(window as any)[dedupeKey] = now
    try {
      ElNotification({
        title: '页面异常',
        message: '页面遇到了问题，请刷新重试。如持续出现请联系管理员。',
        type: 'error',
        duration: 5000
      })
    } catch (error: unknown) {
      console.error('[error-handle->now] error:', error)
      // fallback：通知加载失败则忽略
    }
  }
}

/**
 * 全局脚本错误处理
 */
export function scriptErrorHandler(
  message: Event | string,
  source?: string,
  lineno?: number,
  colno?: number,
  error?: Error
): boolean {
  // 忽略 ResizeObserver 错误（这是一个已知的无害错误）
  if (
    typeof message === 'string' &&
    message.includes('ResizeObserver loop completed with undelivered notifications')
  ) {
    return true
  }

  // 忽略 ResizeObserver loop limit exceeded 错误
  if (typeof message === 'string' && message.includes('ResizeObserver loop limit exceeded')) {
    return true
  }

  console.error('[ScriptError]', { message, source, lineno, colno, error })
  // reportError({ type: 'script', message, source, lineno, colno, error })
  return true // 阻止默认控制台报错，可根据需求改
}

/**
 * Promise 未捕获错误处理
 */
export function registerPromiseErrorHandler() {
  window.addEventListener('unhandledrejection', (event) => {
    console.error('[PromiseError]', event.reason)
    // reportError({ type: 'promise', reason: event.reason })
  })
}

/**
 * 资源加载错误处理 (img, script, css...)
 */
export function registerResourceErrorHandler() {
  // 资源加载错误处理 (img, script, css...)
  // Monaco 已切到本地 worker 模式，若仍有历史 CDN 请求失败，不再作为全局资源错误刷屏
  window.addEventListener(
    'error',
    (event: Event) => {
      const target = event.target as HTMLElement
      if (
        target &&
        (target.tagName === 'IMG' || target.tagName === 'SCRIPT' || target.tagName === 'LINK')
      ) {
        const src =
          (target as HTMLImageElement).src ||
          (target as HTMLScriptElement).src ||
          (target as HTMLLinkElement).href

        if (src.includes('cdn.jsdelivr.net/npm/monaco-editor')) {
          console.warn('[ResourceWarn] Monaco CDN load skipped:', { tagName: target.tagName, src })
          return
        }

        console.error('[ResourceError]', {
          tagName: target.tagName,
          src
        })
        // reportError({ type: 'resource', target })
      }
    },
    true // 捕获阶段才能监听到资源错误
  )
}

/**
 * HTTP 层统一错误拦截处理器（P2-6）
 *
 * 通过 auth-fetch 的 GlobalErrorHandler 机制，
 * 对网络错误和非 2xx 响应进行统一日志记录和降级通知。
 *
 * 注意：此处理器仅做兜底日志 + 静默通知，不抛出错误，
 * 具体的错误处理仍由各 API 调用方通过 try-catch 完成。
 */
function httpErrorHandler(
  error: unknown,
  context: { url: string; method: string; status?: number }
) {
  const statusLabel = context.status ? `HTTP ${context.status}` : '网络错误'
  const urlShort = context.url.replace(/^https?:\/\/[^/]+/, '').slice(0, 80)
  console.error(`[HttpError] ${statusLabel} ${context.method} ${urlShort}`, error)

  // 非 401/403 的网络错误降级通知（避免刷屏，5s 去重）
  if (context.status !== 401 && context.status !== 403) {
    const dedupeKey = '__http_err_ts__'
    const now = Date.now()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- window 自定义属性（DOM 全局增强边界）
    if (!(window as any)[dedupeKey] || now - (window as any)[dedupeKey] > 5000) {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- window 自定义属性（DOM 全局增强边界）
      ;(window as any)[dedupeKey] = now
      try {
        ElNotification({
          title: '网络请求异常',
          message: context.status
            ? `服务器返回错误 (${context.status})，请稍后重试`
            : '网络连接失败，请检查网络后重试',
          type: 'warning',
          duration: 4000
        })
      } catch (error: unknown) {
        console.error('[error-handle->now] error:', error)
        /* ignore */
      }
    }
  }
}

/**
 * 安装统一错误处理（P2-6：增加 HTTP 层拦截）
 */
export function setupErrorHandle(app: App) {
  app.config.errorHandler = vueErrorHandler
  window.onerror = scriptErrorHandler
  registerPromiseErrorHandler()
  registerResourceErrorHandler()
  // P2-6: 注册 HTTP 层全局错误拦截
  setGlobalErrorHandler(httpErrorHandler)
}
