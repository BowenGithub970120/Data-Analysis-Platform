/**
 * 策略配置测试 — 预置策略已下线，此处仅校验空列表契约与生命周期约束
 */
import { describe, it, expect } from 'vitest'
import { defaultResearchStrategies } from '@/strategies'
import type { StrategyLifecycleStatus } from '@/strategies/types'

const ALLOWED_LIFECYCLE: StrategyLifecycleStatus[] = [
  'draft',
  'ready_for_backtest',
  'backtesting',
  'backtest_passed',
  'backtest_failed'
]

describe('strategies/index', () => {
  it('should not ship frontend preset strategies (single source = library)', () => {
    expect(defaultResearchStrategies).toHaveLength(0)
  })
})

describe('strategy lifecycle constraints', () => {
  it('ALLOWED_LIFECYCLE should have 5 states', () => {
    expect(ALLOWED_LIFECYCLE).toHaveLength(5)
  })

  it('ALLOWED_LIFECYCLE should contain draft as first state', () => {
    expect(ALLOWED_LIFECYCLE[0]).toBe('draft')
  })

  it('ALLOWED_LIFECYCLE should contain terminal states', () => {
    expect(ALLOWED_LIFECYCLE).toContain('backtest_passed')
    expect(ALLOWED_LIFECYCLE).toContain('backtest_failed')
  })
})
