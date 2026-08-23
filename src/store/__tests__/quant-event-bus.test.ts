/**
 * quant-event-bus Store 行为测试
 *
 * 测试事件总线的注册、触发、清理以及类型定义完整性。
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'

// mitt 本身是被测对象，不需要 mock

vi.mock('@/utils/logger', () => ({
  log: vi.fn(),
  warn: vi.fn(),
  error: vi.fn()
}))
vi.mock('@/utils/element', () => ({
  ElMessage: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElNotification: { success: vi.fn(), error: vi.fn(), warning: vi.fn(), info: vi.fn() },
  ElMessageBox: { confirm: vi.fn(), alert: vi.fn() },
  ElLoading: { service: vi.fn(() => ({ close: vi.fn() })) }
}))
vi.mock('@/router', () => ({
  default: {
    push: vi.fn(),
    replace: vi.fn(),
    currentRoute: { value: { path: '/', query: {} } },
    getRoutes: vi.fn(() => []),
    hasRoute: vi.fn(() => false)
  }
}))

describe('quantEventBus', () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  let quantEventBus: any
  let disposeQuantEventBus: () => void

  beforeEach(async () => {
    const mod = await import('@/store/modules/quant-event-bus')
    quantEventBus = mod.quantEventBus
    disposeQuantEventBus = mod.disposeQuantEventBus
  })

  afterEach(() => {
    disposeQuantEventBus()
  })

  it('should be a mitt instance', () => {
    expect(quantEventBus).toBeDefined()
    expect(typeof quantEventBus.on).toBe('function')
    expect(typeof quantEventBus.off).toBe('function')
    expect(typeof quantEventBus.emit).toBe('function')
  })

  it('should register and receive events', () => {
    const handler = vi.fn()
    quantEventBus.on('evalDataRequested', handler)
    quantEventBus.emit('evalDataRequested', { backtestId: 'bt-001' })

    expect(handler).toHaveBeenCalledTimes(1)
    expect(handler).toHaveBeenCalledWith({ backtestId: 'bt-001' })
  })

  it('should unregister events with off()', () => {
    const handler = vi.fn()
    quantEventBus.on('evalDataRequested', handler)
    quantEventBus.off('evalDataRequested', handler)
    quantEventBus.emit('evalDataRequested', { backtestId: 'bt-001' })

    expect(handler).not.toHaveBeenCalled()
  })

  it('should handle wildcard events', () => {
    const handler = vi.fn()
    quantEventBus.on('*', handler)
    quantEventBus.emit('backtestRecordAdded', { strategyId: 's1' })

    expect(handler).toHaveBeenCalledTimes(1)
  })

  it('should support multiple handlers for same event', () => {
    const h1 = vi.fn()
    const h2 = vi.fn()
    quantEventBus.on('remoteStrategySelected', h1)
    quantEventBus.on('remoteStrategySelected', h2)
    quantEventBus.emit('remoteStrategySelected', 's-001')

    expect(h1).toHaveBeenCalledWith('s-001')
    expect(h2).toHaveBeenCalledWith('s-001')
  })

  it('should handle strategySentToBacktest event shape', () => {
    const handler = vi.fn()
    quantEventBus.on('strategySentToBacktest', handler)

    const payload = {
      strategyId: 'ma-crossover',
      strategyName: '双均线交叉',
      code: '000001.SZ',
      parameters: { fast: 5, slow: 20 },
      backtestParams: { startDate: '2022-01-01', initialCapital: 100000 }
    }
    quantEventBus.emit('strategySentToBacktest', payload)

    expect(handler).toHaveBeenCalledWith(payload)
  })

  it('should handle factorToStrategy event', () => {
    const handler = vi.fn()
    quantEventBus.on('factorToStrategy', handler)

    const payload = { factorName: 'RSI', factorExpression: 'RSI(close, 14)' }
    quantEventBus.emit('factorToStrategy', payload)

    expect(handler).toHaveBeenCalledWith(payload)
  })

  it('should handle workflowToExperiment event', () => {
    const handler = vi.fn()
    quantEventBus.on('workflowToExperiment', handler)

    const payload = {
      workflowId: 'wf-1',
      workflowName: 'Multi-Factor Pipeline',
      strategyId: 'ma-crossover',
      parameterSpace: {},
      nodes: [],
      edges: []
    }
    quantEventBus.emit('workflowToExperiment', payload)

    expect(handler).toHaveBeenCalledWith(payload)
  })

  it('disposeQuantEventBus should clear all handlers', () => {
    const handler = vi.fn()
    quantEventBus.on('evalDataRequested', handler)
    disposeQuantEventBus()

    // 清理后 emit 不应触发 handler
    quantEventBus.emit('evalDataRequested', { backtestId: 'bt-001' })
    // mitt all.clear 后 handlers 被清空
    expect(handler).not.toHaveBeenCalled()
  })

  it('should export disposeQuantEventBus as function', async () => {
    const mod = await import('@/store/modules/quant-event-bus')
    expect(typeof mod.disposeQuantEventBus).toBe('function')
  })
})
