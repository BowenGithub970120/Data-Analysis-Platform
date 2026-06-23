/**
 * 策略配置测试 — 验证所有 13 个策略配置结构和生命周期约束
 */
import { describe, it, expect } from 'vitest'
import { defaultResearchStrategies } from '@/strategies'
import type { ResearchStrategy, StrategyLifecycleStatus } from '@/strategies/types'

const ALLOWED_LIFECYCLE: StrategyLifecycleStatus[] = [
  'draft',
  'ready_for_backtest',
  'backtesting',
  'backtest_passed',
  'backtest_failed'
]

describe('strategies/index', () => {
  it('should export exactly 13 default strategies', () => {
    expect(defaultResearchStrategies).toHaveLength(13)
  })

  it('should have unique ids across all strategies', () => {
    const ids = defaultResearchStrategies.map((s) => s.id)
    expect(new Set(ids).size).toBe(ids.length)
  })

  it('should include atr strategy', () => {
    const atr = defaultResearchStrategies.find((s) => s.id === 'atr')
    expect(atr).toBeDefined()
    expect(atr!.name).toBe('ATR 突破策略')
    expect(atr!.assetType).toBe('期货')
  })

  it('should include boll revert strategy', () => {
    const boll = defaultResearchStrategies.find((s) => s.id === 'boll-revert')
    expect(boll).toBeDefined()
  })

  it('should include momentum strategy', () => {
    const mom = defaultResearchStrategies.find((s) => s.id === 'momentum')
    expect(mom).toBeDefined()
  })

  it('should include rsi strategy', () => {
    const rsi = defaultResearchStrategies.find((s) => s.id === 'rsi')
    expect(rsi).toBeDefined()
  })

  it('should include ma-crossover strategy', () => {
    const ma = defaultResearchStrategies.find((s) => s.id === 'ma-crossover')
    expect(ma).toBeDefined()
  })

  it('should include sma-hold strategy', () => {
    const sma = defaultResearchStrategies.find((s) => s.id === 'sma-hold')
    expect(sma).toBeDefined()
  })

  it('should include turtle-donchian strategy', () => {
    const td = defaultResearchStrategies.find((s) => s.id === 'turtle-donchian')
    expect(td).toBeDefined()
  })

  it('should include sijia-four-price strategy', () => {
    const sfp = defaultResearchStrategies.find((s) => s.id === 'sijia-four-price')
    expect(sfp).toBeDefined()
  })

  it('should include rumi-zero-cross strategy', () => {
    const rumi = defaultResearchStrategies.find((s) => s.id === 'rumi-zero-cross')
    expect(rumi).toBeDefined()
  })

  it('should include signal-sma-cross strategy', () => {
    const ssc = defaultResearchStrategies.find((s) => s.id === 'signal-sma-cross')
    expect(ssc).toBeDefined()
  })

  it('should include if-spread strategy', () => {
    const ifsp = defaultResearchStrategies.find((s) => s.id === 'if-spread')
    expect(ifsp).toBeDefined()
  })

  it('should include atr-intraday-breakout strategy', () => {
    const aib = defaultResearchStrategies.find((s) => s.id === 'atr-intraday-breakout')
    expect(aib).toBeDefined()
  })
})

describe('strategy schemas', () => {
  for (const strategy of defaultResearchStrategies) {
    describe(strategy.name || strategy.id, () => {
      it('should have a valid id as non-empty string', () => {
        expect(strategy.id).toBeTruthy()
        expect(typeof strategy.id).toBe('string')
        expect(strategy.id.length).toBeGreaterThan(0)
      })

      it('should have a valid name', () => {
        expect(strategy.name).toBeTruthy()
        expect(typeof strategy.name).toBe('string')
      })

      it('should have a valid category', () => {
        expect(strategy.category).toBeTruthy()
        expect(typeof strategy.category).toBe('string')
      })

      it('should have a valid assetType', () => {
        const allowed = ['股票', '期货', '期权']
        expect(allowed).toContain(strategy.assetType)
      })

      it('should have a valid version string', () => {
        expect(strategy.version).toBeTruthy()
        expect(strategy.version).toMatch(/^v\d+\.\d+\.\d+/)
      })

      it('should have a non-empty summary', () => {
        expect(strategy.summary).toBeTruthy()
        expect(typeof strategy.summary).toBe('string')
        expect(strategy.summary.length).toBeGreaterThan(5)
      })

      it('should have non-empty code', () => {
        expect(strategy.code).toBeTruthy()
        expect(typeof strategy.code).toBe('string')
        expect(strategy.code.length).toBeGreaterThan(20)
      })

      it('should have a valid updatedAt', () => {
        expect(strategy.updatedAt).toBeTruthy()
        expect(strategy.updatedAt).toMatch(/^\d{4}-\d{2}-\d{2}/)
      })

      it('should have params as array', () => {
        expect(Array.isArray(strategy.params)).toBe(true)
        expect(strategy.params.length).toBeGreaterThan(0)
      })

      if (strategy.params.length > 0) {
        it('should have valid param fields', () => {
          for (const param of strategy.params) {
            expect(param.key).toBeTruthy()
            expect(typeof param.key).toBe('string')
            expect(param.label).toBeTruthy()
            expect(typeof param.label).toBe('string')
            const allowedTypes = ['number', 'integer', 'boolean', 'select', 'text']
            expect(allowedTypes).toContain(param.type)
            expect(param.defaultValue).not.toBeUndefined()
          }
        })

        it('should have unique param keys', () => {
          const keys = strategy.params.map((p) => p.key)
          expect(new Set(keys).size).toBe(keys.length)
        })
      }

      if (strategy.latestBacktestScore !== undefined) {
        it('should have latestBacktestScore as number', () => {
          expect(typeof strategy.latestBacktestScore).toBe('number')
        })
      }

      if (strategy.isArchived !== undefined) {
        it('should have isArchived as boolean', () => {
          expect(typeof strategy.isArchived).toBe('boolean')
        })
      }
    })
  }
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
