/**
 * sys/error-handle.ts 完整测试
 * 覆盖: vueErrorHandler, scriptErrorHandler, registerPromiseErrorHandler,
 *       registerResourceErrorHandler, setupErrorHandle
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

import {
  vueErrorHandler,
  scriptErrorHandler,
  registerPromiseErrorHandler,
  registerResourceErrorHandler,
  setupErrorHandle
} from '@/utils/sys/error-handle'

describe('utils/sys/error-handle', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.spyOn(console, 'warn').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  // ═══════════════════════════════════════
  // vueErrorHandler
  // ═══════════════════════════════════════
  describe('vueErrorHandler', () => {
    it('should log Vue errors to console.error', () => {
      const err = new Error('Vue test error')
      const instance = { $options: { name: 'TestCmp' } }

      vueErrorHandler(err, instance, 'mounted hook')

      expect(console.error).toHaveBeenCalledWith('[VueError]', err, 'mounted hook', instance)
    })

    it('should handle string error', () => {
      vueErrorHandler('string error', null, 'setup')

      expect(console.error).toHaveBeenCalledWith('[VueError]', 'string error', 'setup', null)
    })

    it('should handle null instance', () => {
      vueErrorHandler('string error', null, 'render')
      expect(console.error).toHaveBeenCalledWith('[VueError]', 'string error', 'render', null)
    })
  })

  // ═══════════════════════════════════════
  // scriptErrorHandler
  // ═══════════════════════════════════════
  describe('scriptErrorHandler', () => {
    it('should log script errors with all params', () => {
      const err = new Error('test script error')
      const result = scriptErrorHandler('Something broke', 'app.js', 42, 10, err)
      expect(result).toBe(true)
      expect(console.error).toHaveBeenCalledWith('[ScriptError]', {
        message: 'Something broke',
        source: 'app.js',
        lineno: 42,
        colno: 10,
        error: err
      })
    })

    it('should filter ResizeObserver "loop completed with undelivered" message', () => {
      const result = scriptErrorHandler(
        'ResizeObserver loop completed with undelivered notifications'
      )
      expect(result).toBe(true)
      expect(console.error).not.toHaveBeenCalled()
    })

    it('should filter ResizeObserver "loop limit exceeded" message', () => {
      const result = scriptErrorHandler('ResizeObserver loop limit exceeded')
      expect(result).toBe(true)
      expect(console.error).not.toHaveBeenCalled()
    })

    it('should handle Event object as message parameter', () => {
      const event = new Event('error')
      const result = scriptErrorHandler(event)
      expect(result).toBe(true)
      // Event 对象不是 string，不会被 ResizeObserver 过滤
      expect(console.error).toHaveBeenCalledWith(
        '[ScriptError]',
        expect.objectContaining({ message: event })
      )
    })

    it('should handle undefined optional params', () => {
      const result = scriptErrorHandler('minimal error')
      expect(result).toBe(true)
      expect(console.error).toHaveBeenCalledWith(
        '[ScriptError]',
        expect.objectContaining({ message: 'minimal error' })
      )
    })
  })

  // ═══════════════════════════════════════
  // registerPromiseErrorHandler
  // ═══════════════════════════════════════
  describe('registerPromiseErrorHandler', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    let capturedHandler: ((ev: any) => void) | null = null

    beforeEach(() => {
      capturedHandler = null
      vi.spyOn(window, 'addEventListener').mockImplementation((_event, handler) => {
        if (_event === 'unhandledrejection') {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          capturedHandler = handler as any
        }
      })
    })

    it('should attach unhandledrejection listener', () => {
      const addEventListenerSpy = vi.spyOn(window, 'addEventListener')

      registerPromiseErrorHandler()

      expect(addEventListenerSpy).toHaveBeenCalledWith('unhandledrejection', expect.any(Function))
      addEventListenerSpy.mockRestore()
    })

    it('should log unhandledrejection reason (Error)', () => {
      registerPromiseErrorHandler()
      expect(capturedHandler).toBeInstanceOf(Function)

      capturedHandler!({
        reason: new Error('async fail')
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any)

      expect(console.error).toHaveBeenCalledWith('[PromiseError]', expect.any(Error))
    })

    it('should log string reason', () => {
      registerPromiseErrorHandler()
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      capturedHandler!({ reason: 'string reason' } as any)
      expect(console.error).toHaveBeenCalledWith('[PromiseError]', 'string reason')
    })
  })

  // ═══════════════════════════════════════
  // registerResourceErrorHandler
  // ═══════════════════════════════════════
  describe('registerResourceErrorHandler', () => {
    let capturedHandler: ((ev: Event) => void) | null = null

    beforeEach(() => {
      capturedHandler = null
      vi.spyOn(window, 'addEventListener').mockImplementation((_event, handler) => {
        if (_event === 'error') {
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          capturedHandler = handler as any
        }
      })
    })

    function makeTarget(tagName: string, srcOrHref: string): HTMLElement {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const el = document.createElement(tagName.toLowerCase()) as any
      if (tagName === 'IMG') el.src = srcOrHref
      if (tagName === 'SCRIPT') el.src = srcOrHref
      if (tagName === 'LINK') el.href = srcOrHref
      return el
    }

    it('should attach error listener with capture=true', () => {
      const addEventListenerSpy = vi.spyOn(window, 'addEventListener')

      registerResourceErrorHandler()

      expect(addEventListenerSpy).toHaveBeenCalledWith('error', expect.any(Function), true)
      addEventListenerSpy.mockRestore()
    })

    it('should log IMG resource error', () => {
      registerResourceErrorHandler()
      const target = makeTarget('IMG', 'https://example.com/x.png')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const event = new Event('error', { cancelable: true }) as any
      Object.defineProperty(event, 'target', { value: target })
      capturedHandler!(event)
      expect(console.error).toHaveBeenCalledWith(
        '[ResourceError]',
        expect.objectContaining({ tagName: 'IMG' })
      )
    })

    it('should log SCRIPT resource error', () => {
      registerResourceErrorHandler()
      const target = makeTarget('SCRIPT', 'https://cdn.example.com/app.js')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const event = new Event('error', { cancelable: true }) as any
      Object.defineProperty(event, 'target', { value: target })
      capturedHandler!(event)
      expect(console.error).toHaveBeenCalledWith(
        '[ResourceError]',
        expect.objectContaining({ tagName: 'SCRIPT' })
      )
    })

    it('should log LINK resource error', () => {
      registerResourceErrorHandler()
      const target = makeTarget('LINK', 'https://cdn.example.com/style.css')
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const event = new Event('error', { cancelable: true }) as any
      Object.defineProperty(event, 'target', { value: target })
      capturedHandler!(event)
      expect(console.error).toHaveBeenCalledWith(
        '[ResourceError]',
        expect.objectContaining({ tagName: 'LINK' })
      )
    })

    it('should warn and skip Monaco CDN errors', () => {
      registerResourceErrorHandler()
      const target = makeTarget(
        'SCRIPT',
        'https://cdn.jsdelivr.net/npm/monaco-editor@0.45.0/min/vs/loader.js'
      )
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const event = new Event('error', { cancelable: true }) as any
      Object.defineProperty(event, 'target', { value: target })
      capturedHandler!(event)
      expect(console.warn).toHaveBeenCalledWith(
        '[ResourceWarn] Monaco CDN load skipped:',
        expect.objectContaining({ tagName: 'SCRIPT' })
      )
      expect(console.error).not.toHaveBeenCalledWith('[ResourceError]', expect.anything())
    })
  })

  // ═══════════════════════════════════════
  // setupErrorHandle
  // ═══════════════════════════════════════
  describe('setupErrorHandle', () => {
    it('should assign all handlers on app', () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const mockApp: any = { config: { errorHandler: null } }
      const originalOnerror = window.onerror
      window.onerror = null

      setupErrorHandle(mockApp)

      expect(mockApp.config.errorHandler).toBeInstanceOf(Function)
      expect(window.onerror).toBeInstanceOf(Function)

      window.onerror = originalOnerror
    })
  })
})
