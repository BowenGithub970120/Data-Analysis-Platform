/**
 * 策略生命周期状态机测试
 *
 * 2026-11-02 重写：原先此处断言的是前端自造的 5 态词汇
 * （draft / ready_for_backtest / backtesting / backtest_passed / backtest_failed）。
 * 那套词汇与后端状态机（9 态）对不上，导致 promote 链路全断 —— 详见
 * `src/strategies/lifecycle.ts` 顶部注释。
 *
 * 现在锁定的是**后端 9 态**与**别名归一**行为。
 */
import { describe, it, expect } from 'vitest'
import { defaultResearchStrategies } from '@/strategies'
import {
  STRATEGY_STATUSES,
  STRATEGY_STATUS_TRANSITIONS,
  normalizeStrategyStatus,
  canPromoteFrom,
  promoteTargetsOf,
  PROMOTE_ACTION_LABEL,
  STRATEGY_STATUS_META,
  checkStrategyContent,
  isStrategyContentReady
} from '@/strategies/lifecycle'

describe('strategies/index', () => {
  it('should not ship frontend preset strategies (single source = library)', () => {
    expect(defaultResearchStrategies).toHaveLength(0)
  })
})

describe('strategy lifecycle states', () => {
  it('should expose exactly the 9 backend states', () => {
    expect(STRATEGY_STATUSES).toHaveLength(9)
    expect([...STRATEGY_STATUSES]).toEqual([
      'draft',
      'backtesting',
      'pass',
      'fail',
      'paper',
      'live_ready',
      'active',
      'paused',
      'archived'
    ])
  })

  it('should have display metadata for every state', () => {
    for (const status of STRATEGY_STATUSES) {
      const meta = STRATEGY_STATUS_META[status]
      expect(meta, `缺少 ${status} 的展示元数据`).toBeTruthy()
      expect(meta.label).toBeTruthy()
      expect(PROMOTE_ACTION_LABEL[status], `缺少 ${status} 的推进文案`).toBeTruthy()
    }
  })
})

describe('normalizeStrategyStatus', () => {
  it('should keep canonical backend states untouched', () => {
    for (const status of STRATEGY_STATUSES) {
      expect(normalizeStrategyStatus(status)).toBe(status)
    }
  })

  it('should map legacy frontend aliases to backend vocabulary', () => {
    // 2026-11-02：DB 里有 121 条 status='ready_for_backtest' 的存量数据
    expect(normalizeStrategyStatus('ready_for_backtest')).toBe('draft')
    expect(normalizeStrategyStatus('backtest_passed')).toBe('pass')
    expect(normalizeStrategyStatus('backtest_failed')).toBe('fail')
    expect(normalizeStrategyStatus('testing')).toBe('backtesting')
    expect(normalizeStrategyStatus('ready')).toBe('draft')
  })

  it('should fall back to draft for unknown / empty values', () => {
    expect(normalizeStrategyStatus(undefined)).toBe('draft')
    expect(normalizeStrategyStatus(null)).toBe('draft')
    expect(normalizeStrategyStatus('')).toBe('draft')
    expect(normalizeStrategyStatus('garbage')).toBe('draft')
  })
})

describe('promote transitions', () => {
  it('should allow a new strategy (draft) to start a backtest', () => {
    // 回归锁定：修复前 targetMap 缺 draft 键，draft 状态点推进静默无反应
    expect(promoteTargetsOf('draft')).toEqual(['backtesting'])
    expect(canPromoteFrom('draft')).toBe(true)
  })

  it('should mirror the backend _PROMOTE_TRANSITIONS table', () => {
    expect(STRATEGY_STATUS_TRANSITIONS.draft).toEqual(['backtesting'])
    expect(STRATEGY_STATUS_TRANSITIONS.backtesting).toEqual(['draft', 'pass', 'fail'])
    expect(STRATEGY_STATUS_TRANSITIONS.fail).toEqual(['backtesting'])
    expect(STRATEGY_STATUS_TRANSITIONS.pass).toEqual(['paper'])
    expect(STRATEGY_STATUS_TRANSITIONS.paper).toEqual(['live_ready'])
    expect(STRATEGY_STATUS_TRANSITIONS.live_ready).toEqual(['active'])
    expect(STRATEGY_STATUS_TRANSITIONS.active).toEqual(['paused', 'archived'])
    expect(STRATEGY_STATUS_TRANSITIONS.paused).toEqual(['active', 'draft', 'archived'])
    expect(STRATEGY_STATUS_TRANSITIONS.archived).toEqual([])
  })

  it('should treat archived as terminal', () => {
    expect(canPromoteFrom('archived')).toBe(false)
    expect(promoteTargetsOf('archived')).toEqual([])
  })

  it('should resolve targets through legacy aliases too', () => {
    expect(promoteTargetsOf('ready_for_backtest')).toEqual(['backtesting'])
    expect(promoteTargetsOf('backtest_passed')).toEqual(['paper'])
    expect(promoteTargetsOf('backtest_failed')).toEqual(['backtesting'])
  })

  it('should keep every transition target a canonical state', () => {
    for (const targets of Object.values(STRATEGY_STATUS_TRANSITIONS)) {
      for (const target of targets) {
        expect(STRATEGY_STATUSES).toContain(target)
      }
    }
  })
})

describe('strategy content completeness (orthogonal to lifecycle)', () => {
  it('should report each missing dimension', () => {
    const c = checkStrategyContent({ name: 'A', summary: '', code: '', params: [] })
    expect(c.hasName).toBe(true)
    expect(c.hasSummary).toBe(false)
    expect(c.hasCode).toBe(false)
    expect(c.hasParams).toBe(false)
    expect(isStrategyContentReady({ name: 'A', summary: '', code: '', params: [] })).toBe(false)
  })

  it('should require params with both key and label', () => {
    const ready = isStrategyContentReady({
      name: 'A',
      summary: 'S',
      code: 'class X(bt.Strategy): pass',
      params: [{ key: 'fast', label: '快线' }]
    })
    expect(ready).toBe(true)

    const missingLabel = isStrategyContentReady({
      name: 'A',
      summary: 'S',
      code: 'class X(bt.Strategy): pass',
      params: [{ key: 'fast', label: '  ' }]
    })
    expect(missingLabel).toBe(false)
  })

  it('should treat empty params array as incomplete', () => {
    expect(
      isStrategyContentReady({
        name: 'A',
        summary: 'S',
        code: 'class X(bt.Strategy): pass',
        params: []
      })
    ).toBe(false)
  })
})
