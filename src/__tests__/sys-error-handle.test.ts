/**
 * sys/error-handle.ts 补充测试
 * 覆盖 scriptErrorHandler 的 ResizeObserver 过滤和 Event 消息类型
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// type-only import, 不影响运行时
import { scriptErrorHandler, vueErrorHandler } from '@/utils/sys/error-handle'

describe('utils/sys/error-handle — scriptErrorHandler', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.spyOn(console, 'warn').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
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

  it('should log non-ResizeObserver script errors with all params', () => {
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

  it('should handle undefined optional params', () => {
    const result = scriptErrorHandler('minimal error')
    expect(result).toBe(true)
    expect(console.error).toHaveBeenCalledWith(
      '[ScriptError]',
      expect.objectContaining({ message: 'minimal error' })
    )
  })
})

describe('utils/sys/error-handle — vueErrorHandler', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should call console.error with Vue error format', () => {
    const err = new Error('component error')
    const instance = { $options: { name: 'TestCmp' } }
    vueErrorHandler(err, instance, 'mounted hook')
    expect(console.error).toHaveBeenCalledWith('[VueError]', err, 'mounted hook', instance)
  })

  it('should handle null instance', () => {
    vueErrorHandler('string error', null, 'render')
    expect(console.error).toHaveBeenCalledWith('[VueError]', 'string error', 'render', null)
  })
})
