import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import {
  vueErrorHandler,
  scriptErrorHandler,
  registerPromiseErrorHandler,
  registerResourceErrorHandler
} from '@/utils/sys/error-handle'

describe('utils/sys/error-handle', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.spyOn(console, 'warn').mockImplementation(() => {})
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  describe('vueErrorHandler', () => {
    it('should log Vue errors to console.error', () => {
      const err = new Error('Vue test error')
      const instance = { $el: document.createElement('div') }

      vueErrorHandler(err, instance, 'render function')

      expect(console.error).toHaveBeenCalledWith('[VueError]', err, 'render function', instance)
    })

    it('should handle string error', () => {
      vueErrorHandler('string error', null, 'setup')

      expect(console.error).toHaveBeenCalledWith('[VueError]', 'string error', 'setup', null)
    })
  })

  describe('scriptErrorHandler', () => {
    it('should log script errors', () => {
      scriptErrorHandler('Script error', 'app.js', 10, 5, new Error('test'))

      expect(console.error).toHaveBeenCalledWith('[ScriptError]', {
        message: 'Script error',
        source: 'app.js',
        lineno: 10,
        colno: 5,
        error: expect.any(Error)
      })
    })

    it('should ignore ResizeObserver loop completed errors', () => {
      const result = scriptErrorHandler(
        'ResizeObserver loop completed with undelivered notifications',
        '',
        0,
        0,
        undefined
      )
      expect(result).toBe(true)
      expect(console.error).not.toHaveBeenCalled()
    })

    it('should ignore ResizeObserver loop limit exceeded errors', () => {
      const result = scriptErrorHandler('ResizeObserver loop limit exceeded', '', 0, 0, undefined)
      expect(result).toBe(true)
      expect(console.error).not.toHaveBeenCalled()
    })

    it('should handle Event object as message', () => {
      const event = new Event('error')

      const result = scriptErrorHandler(event)

      expect(result).toBe(true)
    })
  })

  describe('registerPromiseErrorHandler', () => {
    it('should attach unhandledrejection listener', () => {
      const addEventListenerSpy = vi.spyOn(window, 'addEventListener')

      registerPromiseErrorHandler()

      expect(addEventListenerSpy).toHaveBeenCalledWith('unhandledrejection', expect.any(Function))

      addEventListenerSpy.mockRestore()
    })
  })

  describe('registerResourceErrorHandler', () => {
    it('should attach error listener', () => {
      const addEventListenerSpy = vi.spyOn(window, 'addEventListener')

      registerResourceErrorHandler()

      expect(addEventListenerSpy).toHaveBeenCalledWith('error', expect.any(Function), true)

      addEventListenerSpy.mockRestore()
    })
  })
})
