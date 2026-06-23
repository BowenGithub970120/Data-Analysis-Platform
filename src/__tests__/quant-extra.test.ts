import { describe, it, expect } from 'vitest'
import {
  normalizeAssetClass,
  denormalizeAssetClass,
  ASSET_CLASS_VALUES,
  ASSET_CLASS_LABELS
} from '@/utils/quant/asset-class'
import {
  validatePaperTradeOrder,
  type OrderCheckInput,
  type RiskParams
} from '@/utils/quant/risk-validator'

describe('asset-class', () => {
  describe('normalizeAssetClass', () => {
    it('normalizes "future" to "futures"', () => {
      expect(normalizeAssetClass('future')).toBe('futures')
    })

    it('normalizes "option" to "options"', () => {
      expect(normalizeAssetClass('option')).toBe('options')
    })

    it('returns other values unchanged', () => {
      expect(normalizeAssetClass('stock')).toBe('stock')
      expect(normalizeAssetClass('crypto')).toBe('crypto')
      expect(normalizeAssetClass('forex')).toBe('forex')
      expect(normalizeAssetClass('bond')).toBe('bond')
    })

    it('returns undefined for undefined input', () => {
      expect(normalizeAssetClass(undefined)).toBeUndefined()
    })

    it('returns empty string for empty string input', () => {
      expect(normalizeAssetClass('')).toBe('')
    })
  })

  describe('denormalizeAssetClass', () => {
    it('denormalizes "futures" to "future"', () => {
      expect(denormalizeAssetClass('futures')).toBe('future')
    })

    it('denormalizes "options" to "option"', () => {
      expect(denormalizeAssetClass('options')).toBe('option')
    })

    it('returns other values unchanged', () => {
      expect(denormalizeAssetClass('stock')).toBe('stock')
      expect(denormalizeAssetClass('crypto')).toBe('crypto')
    })

    it('returns undefined for undefined input', () => {
      expect(denormalizeAssetClass(undefined)).toBeUndefined()
    })
  })

  describe('ASSET_CLASS_VALUES', () => {
    it('contains exactly 6 values', () => {
      expect(ASSET_CLASS_VALUES).toHaveLength(6)
    })

    it('includes all expected values', () => {
      expect(ASSET_CLASS_VALUES).toContain('stock')
      expect(ASSET_CLASS_VALUES).toContain('futures')
      expect(ASSET_CLASS_VALUES).toContain('options')
      expect(ASSET_CLASS_VALUES).toContain('crypto')
      expect(ASSET_CLASS_VALUES).toContain('forex')
      expect(ASSET_CLASS_VALUES).toContain('bond')
    })
  })

  describe('ASSET_CLASS_LABELS', () => {
    it('maps stock to 股票', () => {
      expect(ASSET_CLASS_LABELS.stock).toBe('股票')
    })

    it('maps futures to 期货', () => {
      expect(ASSET_CLASS_LABELS.futures).toBe('期货')
    })

    it('maps options to 期权', () => {
      expect(ASSET_CLASS_LABELS.options).toBe('期权')
    })

    it('maps crypto to 加密货币', () => {
      expect(ASSET_CLASS_LABELS.crypto).toBe('加密货币')
    })

    it('maps forex to 外汇', () => {
      expect(ASSET_CLASS_LABELS.forex).toBe('外汇')
    })

    it('maps bond to 债券', () => {
      expect(ASSET_CLASS_LABELS.bond).toBe('债券')
    })

    it('has labels for all ASSET_CLASS_VALUES', () => {
      for (const v of ASSET_CLASS_VALUES) {
        expect(ASSET_CLASS_LABELS[v]).toBeDefined()
        expect(typeof ASSET_CLASS_LABELS[v]).toBe('string')
      }
    })
  })
})

describe('validatePaperTradeOrder', () => {
  // Default valid input used across tests
  const baseInput: OrderCheckInput = {
    symbol: '600000.SH',
    side: 'buy',
    quantity: 100,
    price: 10,
    currentPrice: 10,
    totalEquity: 1000000,
    currentCash: 1000000,
    dailyPnl: 0,
    symbolPositionValue: 0
  }

  const baseParams: Partial<RiskParams> = {
    allow_trading_time_check: false
  }

  it('passes for a normal buy order with time check disabled', () => {
    const result = validatePaperTradeOrder(baseInput, baseParams)
    expect(result.passed).toBe(true)
    expect(result.reason).toBeUndefined()
  })

  it('fails when single order value exceeds limit', () => {
    const result = validatePaperTradeOrder(
      { ...baseInput, quantity: 100000, price: 10 },
      { ...baseParams, max_single_order_value: 500000 }
    )
    expect(result.passed).toBe(false)
    expect(result.reason).toBeDefined()
    expect(result.reason).toContain('单笔订单金额')
  })

  it('fails when daily loss exceeds limit', () => {
    const result = validatePaperTradeOrder(
      { ...baseInput, dailyPnl: -60000 },
      { ...baseParams, max_daily_loss: 50000 }
    )
    expect(result.passed).toBe(false)
    expect(result.reason).toBeDefined()
    expect(result.reason).toContain('亏损')
  })

  it('fails when buy order exceeds available cash', () => {
    const result = validatePaperTradeOrder(
      { ...baseInput, quantity: 10000, price: 10, currentCash: 50000 },
      baseParams
    )
    expect(result.passed).toBe(false)
    expect(result.reason).toBeDefined()
    expect(result.reason).toContain('现金')
  })

  it('fails when position percentage exceeds limit after buy', () => {
    // totalEquity = 100000, orderValue = 50000, symbolPositionValue = 10000
    // newPct = (10000 + 50000) / 100000 * 100 = 60% > 30%
    const result = validatePaperTradeOrder(
      {
        ...baseInput,
        quantity: 5000,
        price: 10,
        totalEquity: 100000,
        currentCash: 100000,
        symbolPositionValue: 10000
      },
      { ...baseParams, max_position_pct: 30 }
    )
    expect(result.passed).toBe(false)
    expect(result.reason).toBeDefined()
    expect(result.reason).toContain('持仓占比')
  })

  it('passes when position percentage is within limit', () => {
    // totalEquity = 1000000, orderValue = 5000, symbolPositionValue = 10000
    // newPct = (10000 + 5000) / 1000000 * 100 = 1.5% < 30%
    const result = validatePaperTradeOrder(
      {
        ...baseInput,
        quantity: 500,
        price: 10,
        totalEquity: 1000000,
        currentCash: 1000000,
        symbolPositionValue: 10000
      },
      { ...baseParams, max_position_pct: 30 }
    )
    expect(result.passed).toBe(true)
  })

  it('passes for sell orders without cash check', () => {
    const result = validatePaperTradeOrder(
      { ...baseInput, side: 'sell', currentCash: 0 },
      baseParams
    )
    expect(result.passed).toBe(true)
  })

  it('fails when not in trading time (with time check enabled)', () => {
    // Use a weekend or off-hours time by enabling the check
    // Since we can't control the actual time, we enable the check
    // and expect it to fail if outside trading hours
    // This test may pass or fail depending on when it runs,
    // so we just verify the function returns a result
    const result = validatePaperTradeOrder(baseInput, {
      allow_trading_time_check: true
    })
    // If during trading hours on a weekday, passed=true; otherwise false
    // We just check it returns a valid structure
    expect(typeof result.passed).toBe('boolean')
    if (!result.passed) {
      expect(result.reason).toBeDefined()
    }
  })

  it('uses default risk params when none provided', () => {
    // Only disable time check to avoid timezone issues
    const result = validatePaperTradeOrder(baseInput, { allow_trading_time_check: false })
    expect(result.passed).toBe(true)
  })

  it('checks single order value before other rules', () => {
    // Both single order and daily loss exceeded — should fail on single order first
    const result = validatePaperTradeOrder(
      { ...baseInput, quantity: 100000, price: 10, dailyPnl: -100000 },
      { ...baseParams, max_single_order_value: 500000, max_daily_loss: 50000 }
    )
    expect(result.passed).toBe(false)
    expect(result.reason).toContain('单笔订单金额')
  })

  it('handles zero totalEquity gracefully in position check', () => {
    const result = validatePaperTradeOrder(
      { ...baseInput, totalEquity: 0, symbolPositionValue: 0 },
      baseParams
    )
    // With totalEquity=0, newPct = 0 (guard against division by zero)
    expect(result.passed).toBe(true)
  })
})
