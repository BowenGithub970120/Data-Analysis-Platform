import { describe, it, expect, vi, beforeEach, afterEach, type Mock } from 'vitest'
import { logger } from '@/utils/logger'

describe('utils/logger', () => {
  let mockConsoleLog: Mock
  let mockConsoleInfo: Mock
  let mockConsoleWarn: Mock
  let mockConsoleError: Mock
  let mockConsoleDebug: Mock
  let mockConsoleGroup: Mock
  let mockConsoleGroupEnd: Mock

  beforeEach(() => {
    mockConsoleLog = vi.fn()
    mockConsoleInfo = vi.fn()
    mockConsoleWarn = vi.fn()
    mockConsoleError = vi.fn()
    mockConsoleDebug = vi.fn()
    mockConsoleGroup = vi.fn()
    mockConsoleGroupEnd = vi.fn()

    vi.stubGlobal('console', {
      log: mockConsoleLog,
      info: mockConsoleInfo,
      warn: mockConsoleWarn,
      error: mockConsoleError,
      debug: mockConsoleDebug,
      group: mockConsoleGroup,
      groupEnd: mockConsoleGroupEnd
    })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('should be a Logger instance', () => {
    expect(logger).toBeDefined()
    expect(logger).toBeInstanceOf(Object)
  })

  describe('log', () => {
    it('should call console.log with formatted message', () => {
      logger.log('test message')
      expect(mockConsoleLog).toHaveBeenCalledTimes(1)
      const args = mockConsoleLog.mock.calls[0]
      expect(args[0]).toContain('[App]')
      expect(args[0]).toContain('[LOG]')
      expect(args[1]).toBe('test message')
    })
  })

  describe('info', () => {
    it('should call console.info with formatted message', () => {
      logger.info('info message')
      expect(mockConsoleInfo).toHaveBeenCalledTimes(1)
      const args = mockConsoleInfo.mock.calls[0]
      expect(args[0]).toContain('[App]')
      expect(args[0]).toContain('[INFO]')
    })
  })

  describe('warn', () => {
    it('should call console.warn with formatted message', () => {
      logger.warn('warning message')
      expect(mockConsoleWarn).toHaveBeenCalledTimes(1)
      const args = mockConsoleWarn.mock.calls[0]
      expect(args[0]).toContain('[App]')
      expect(args[0]).toContain('[WARN]')
    })
  })

  describe('error', () => {
    it('should call console.error with formatted message', () => {
      logger.error('error message')
      expect(mockConsoleError).toHaveBeenCalledTimes(1)
      const args = mockConsoleError.mock.calls[0]
      expect(args[0]).toContain('[App]')
      expect(args[0]).toContain('[ERROR]')
    })

    it('should always log errors in production', () => {
      logger.error('critical error')
      // Error logs are always shown regardless of environment
      expect(mockConsoleError).toHaveBeenCalled()
    })
  })

  describe('debug', () => {
    it('should call console.debug with formatted message', () => {
      logger.debug('debug message')
      expect(mockConsoleDebug).toHaveBeenCalledTimes(1)
      const args = mockConsoleDebug.mock.calls[0]
      expect(args[0]).toContain('[App]')
      expect(args[0]).toContain('[DEBUG]')
    })
  })

  describe('group', () => {
    it('should call console.group with label', () => {
      logger.group('test group')
      expect(mockConsoleGroup).toHaveBeenCalledWith('test group')
    })
  })

  describe('groupEnd', () => {
    it('should call console.groupEnd', () => {
      logger.groupEnd()
      expect(mockConsoleGroupEnd).toHaveBeenCalledTimes(1)
    })
  })

  describe('message formatting', () => {
    it('should include timestamp in formatted message', () => {
      logger.log('with timestamp')
      const args = mockConsoleLog.mock.calls[0]
      // Timestamp should be a time string (HH:MM:SS format)
      expect(args[0]).toMatch(/\[\d{2}:\d{2}:\d{2}\]/)
    })

    it('should handle multiple arguments', () => {
      logger.log('msg1', 'msg2', 123)
      expect(mockConsoleLog).toHaveBeenCalledTimes(1)
      const args = mockConsoleLog.mock.calls[0]
      expect(args[0]).toContain('[App]')
      expect(args).toContain('msg1')
      expect(args).toContain(123)
    })
  })
})
