/**
 * sys/error-handle.ts 补充测试
 * 覆盖 registerPromiseErrorHandler / registerResourceErrorHandler / setupErrorHandle
 *
 * 注意：jsdom 环境无 PromiseRejectionEvent，
 * 改用 spy on window.addEventListener 捕获 handler 后直接调用。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

import {
  registerPromiseErrorHandler,
  registerResourceErrorHandler,
  setupErrorHandle
} from '@/utils/sys/error-handle'

describe('utils/sys/error-handle — registerPromiseErrorHandler', () => {
  let capturedHandler: ((ev: any) => void) | null = null

  beforeEach(() => {
    capturedHandler = null
    vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.spyOn(window, 'addEventListener').mockImplementation((_event, handler) => {
      if (_event === 'unhandledrejection') {
        capturedHandler = handler as any
      }
    })
  })
  afterEach(() => vi.restoreAllMocks())

  it('should log unhandledrejection reason (Error)', () => {
    registerPromiseErrorHandler()
    expect(capturedHandler).toBeInstanceOf(Function)

    capturedHandler!({
      reason: new Error('async fail')
    } as any)

    expect(console.error).toHaveBeenCalledWith('[PromiseError]', expect.any(Error))
  })

  it('should log string reason', () => {
    registerPromiseErrorHandler()
    capturedHandler!({ reason: 'string reason' } as any)
    expect(console.error).toHaveBeenCalledWith('[PromiseError]', 'string reason')
  })
})

describe('utils/sys/error-handle — registerResourceErrorHandler', () => {
  let capturedHandler: ((ev: Event) => void) | null = null

  beforeEach(() => {
    capturedHandler = null
    vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.spyOn(console, 'warn').mockImplementation(() => {})
    vi.spyOn(window, 'addEventListener').mockImplementation((_event, handler) => {
      if (_event === 'error') {
        capturedHandler = handler as any
      }
    })
  })
  afterEach(() => vi.restoreAllMocks())

  function makeTarget(tagName: string, srcOrHref: string): HTMLElement {
    const el = document.createElement(tagName.toLowerCase()) as any
    if (tagName === 'IMG') el.src = srcOrHref
    if (tagName === 'SCRIPT') el.src = srcOrHref
    if (tagName === 'LINK') el.href = srcOrHref
    return el
  }

  it('should log IMG resource error', () => {
    registerResourceErrorHandler()
    const target = makeTarget('IMG', 'https://example.com/x.png')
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

describe('utils/sys/error-handle — setupErrorHandle', () => {
  it('should assign all handlers on app', () => {
    const mockApp: any = { config: { errorHandler: null } }
    const originalOnerror = window.onerror
    window.onerror = null

    setupErrorHandle(mockApp)

    expect(mockApp.config.errorHandler).toBeInstanceOf(Function)
    expect(window.onerror).toBeInstanceOf(Function)

    window.onerror = originalOnerror
  })
})
