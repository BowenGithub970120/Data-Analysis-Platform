import { describe, it, expect } from 'vitest'
import {
  formatTaskStatusLabel,
  formatStreamStepLabel,
  normalizeTaskMessage,
  normalizeTaskErrorMessage,
  toNumber,
  toRatio,
  validateStrategyCode,
  resolveStep,
  taskStatusLabelMap,
  streamStepLabelMap
} from '@/utils/backtest-formatters'
import type { StrategyParameterField } from '@/strategies'

describe('backtest-formatters', () => {
  describe('formatTaskStatusLabel', () => {
    it('should return correct label for known status', () => {
      expect(formatTaskStatusLabel('queued')).toBe('排队中')
      expect(formatTaskStatusLabel('running')).toBe('执行中')
      expect(formatTaskStatusLabel('success')).toBe('已完成')
      expect(formatTaskStatusLabel('failed')).toBe('失败')
      expect(formatTaskStatusLabel('cancelled')).toBe('已取消')
    })

    it('should return unknown status for unknown value', () => {
      expect(formatTaskStatusLabel('unknown_status')).toBe('unknown_status')
    })

    it('should handle null and undefined', () => {
      expect(formatTaskStatusLabel(null)).toBe('未知状态')
      expect(formatTaskStatusLabel(undefined)).toBe('未知状态')
    })

    it('should handle empty string', () => {
      expect(formatTaskStatusLabel('')).toBe('未知状态')
    })

    it('should trim and lowercase input', () => {
      expect(formatTaskStatusLabel('  SUCCESS  ')).toBe('已完成')
    })
  })

  describe('formatStreamStepLabel', () => {
    it('should return correct label for known steps', () => {
      expect(formatStreamStepLabel('done')).toBe('完成')
      expect(formatStreamStepLabel('running')).toBe('执行中')
      expect(formatStreamStepLabel('queued')).toBe('排队中')
      expect(formatStreamStepLabel('failed')).toBe('失败')
      expect(formatStreamStepLabel('cancelled')).toBe('已取消')
      expect(formatStreamStepLabel('fallback')).toBe('回退执行')
      expect(formatStreamStepLabel('batch-prepare')).toBe('批量准备')
      expect(formatStreamStepLabel('batch-result')).toBe('结果整理')
      expect(formatStreamStepLabel('batch-done')).toBe('批量完成')
      expect(formatStreamStepLabel('partial-failed')).toBe('部分失败')
    })

    it('should return 执行中 for unknown steps', () => {
      expect(formatStreamStepLabel('unknown_step')).toBe('unknown_step')
    })

    it('should handle null and undefined', () => {
      expect(formatStreamStepLabel(null)).toBe('执行中')
      expect(formatStreamStepLabel(undefined)).toBe('执行中')
    })
  })

  describe('normalizeTaskMessage', () => {
    it('should return result organizing message for specific inputs', () => {
      expect(normalizeTaskMessage('回测流式任务已结束')).toBe('结果整理中')
      expect(normalizeTaskMessage('回测完成')).toBe('结果整理中')
    })

    it('should return raw message for other inputs', () => {
      expect(normalizeTaskMessage('some error')).toBe('some error')
    })

    it('should handle null and undefined', () => {
      expect(normalizeTaskMessage(null)).toBe('')
      expect(normalizeTaskMessage(undefined)).toBe('')
    })

    it('should handle empty string', () => {
      expect(normalizeTaskMessage('')).toBe('')
    })
  })

  describe('normalizeTaskErrorMessage', () => {
    it('should return empty string for stream end message', () => {
      expect(normalizeTaskErrorMessage('回测流式任务已结束')).toBe('')
    })

    it('should return raw message for other inputs', () => {
      expect(normalizeTaskErrorMessage('some error')).toBe('some error')
    })

    it('should handle null and undefined', () => {
      expect(normalizeTaskErrorMessage(null)).toBe('')
      expect(normalizeTaskErrorMessage(undefined)).toBe('')
    })
  })

  describe('toNumber', () => {
    it('should return number as-is', () => {
      expect(toNumber(42)).toBe(42)
      expect(toNumber(3.14)).toBe(3.14)
      expect(toNumber(-10)).toBe(-10)
    })

    it('should parse numeric strings', () => {
      expect(toNumber('123')).toBe(123)
      expect(toNumber('3.14')).toBe(3.14)
    })

    it('should clean percentage and currency symbols', () => {
      expect(toNumber('12.5%')).toBe(12.5)
      expect(toNumber('¥100')).toBe(100)
      expect(toNumber('1,000')).toBe(1000)
    })

    it('should return 0 for invalid input', () => {
      expect(toNumber('invalid')).toBe(0)
      expect(toNumber(null)).toBe(0)
      expect(toNumber(undefined)).toBe(0)
      expect(toNumber({})).toBe(0)
    })
  })

  describe('toRatio', () => {
    it('should return number as-is', () => {
      expect(toRatio(0.5)).toBe(0.5)
    })

    it('should convert percentage string to ratio', () => {
      expect(toRatio('50%')).toBe(0.5)
      expect(toRatio('100%')).toBe(1)
    })

    it('should return 0 for invalid input', () => {
      expect(toRatio('invalid')).toBe(0)
      expect(toRatio(null)).toBe(0)
    })
  })

  describe('validateStrategyCode', () => {
    it('should return null for valid strategy code', () => {
      const validCode = `
class MyStrategy(bt.Strategy):
    def next(self):
        self.buy()
`
      expect(validateStrategyCode(validCode)).toBeNull()
    })

    it('should return null for valid strategy with Strategy base', () => {
      const validCode = `
class MyStrategy(Strategy):
    def next(self):
        self.sell()
`
      expect(validateStrategyCode(validCode)).toBeNull()
    })

    it('should return error for empty code', () => {
      expect(validateStrategyCode('')).toBe('策略代码为空，请先编写策略代码')
      expect(validateStrategyCode('   ')).toBe('策略代码为空，请先编写策略代码')
    })

    it('should return error for missing strategy class', () => {
      const code = 'def next(self): pass'
      expect(validateStrategyCode(code)).toContain('未找到策略类定义')
    })

    it('should return error for missing next method', () => {
      const code = 'class MyStrategy(bt.Strategy): pass'
      expect(validateStrategyCode(code)).toContain('未找到 next() 方法')
    })

    it('should return error for missing trade signals', () => {
      const code = `
class MyStrategy(bt.Strategy):
    def next(self):
        pass
`
      expect(validateStrategyCode(code)).toContain('未找到交易信号')
    })
  })

  describe('resolveStep', () => {
    it('should return 1 for integer type', () => {
      const field = { key: 'test', label: 'Test', type: 'integer' as const, defaultValue: 0 }
      expect(resolveStep(field)).toBe(1)
    })

    it('should return 0.1 for float type', () => {
      const field = { key: 'test', label: 'Test', type: 'number' as const, defaultValue: 0 }
      expect(resolveStep(field)).toBe(0.1)
    })
  })

  describe('exported maps', () => {
    it('should have correct task status labels', () => {
      expect(taskStatusLabelMap.queued).toBe('排队中')
      expect(taskStatusLabelMap.running).toBe('执行中')
    })

    it('should have correct stream step labels', () => {
      expect(streamStepLabelMap['done']).toBe('完成')
      expect(streamStepLabelMap['batch-done']).toBe('批量完成')
    })
  })
})
