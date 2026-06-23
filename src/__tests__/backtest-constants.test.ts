/**
 * backtest-constants.ts 测试 — 纯静态数据，0 mock 需求
 */
import { describe, it, expect } from 'vitest'
import {
  reservedParamKeys,
  intradayWindowParamKeys,
  DEFAULT_BACKTEST_PARAMS
} from '@/utils/backtest-constants'

describe('utils/backtest-constants', () => {
  describe('reservedParamKeys', () => {
    it('should contain exactly 36 entries', () => {
      expect(reservedParamKeys.size).toBe(36)
    })

    it('should contain core trading params', () => {
      expect(reservedParamKeys.has('symbol')).toBe(true)
      expect(reservedParamKeys.has('strategy')).toBe(true)
      expect(reservedParamKeys.has('start_date')).toBe(true)
      expect(reservedParamKeys.has('end_date')).toBe(true)
      expect(reservedParamKeys.has('initial_capital')).toBe(true)
    })

    it('should contain commission related params', () => {
      expect(reservedParamKeys.has('commission')).toBe(true)
      expect(reservedParamKeys.has('commission_template')).toBe(true)
      expect(reservedParamKeys.has('stamp_duty')).toBe(true)
      expect(reservedParamKeys.has('min_commission')).toBe(true)
    })

    it('should contain slippage params', () => {
      expect(reservedParamKeys.has('slippage_mode')).toBe(true)
      expect(reservedParamKeys.has('slippage_value')).toBe(true)
      expect(reservedParamKeys.has('slip_open')).toBe(true)
      expect(reservedParamKeys.has('slip_match')).toBe(true)
      expect(reservedParamKeys.has('slip_out')).toBe(true)
      expect(reservedParamKeys.has('slip_limit')).toBe(true)
    })

    it('should contain liquidity limit params', () => {
      expect(reservedParamKeys.has('liquidity_limit_mode')).toBe(true)
      expect(reservedParamKeys.has('liquidity_limit_value')).toBe(true)
      expect(reservedParamKeys.has('liquidity_minmov')).toBe(true)
    })

    it('should contain futures and options params', () => {
      expect(reservedParamKeys.has('margin_ratio')).toBe(true)
      expect(reservedParamKeys.has('contract_multiplier')).toBe(true)
      expect(reservedParamKeys.has('option_type')).toBe(true)
      expect(reservedParamKeys.has('expiry_date')).toBe(true)
      expect(reservedParamKeys.has('strike_price')).toBe(true)
      expect(reservedParamKeys.has('risk_free_rate')).toBe(true)
    })

    it('should not contain non-reserved keys', () => {
      expect(reservedParamKeys.has('random_key')).toBe(false)
      expect(reservedParamKeys.has('')).toBe(false)
    })
  })

  describe('intradayWindowParamKeys', () => {
    it('should contain exactly 20 entries', () => {
      expect(intradayWindowParamKeys.size).toBe(20)
    })

    it('should contain morning session params', () => {
      expect(intradayWindowParamKeys.has('morning_window')).toBe(true)
      expect(intradayWindowParamKeys.has('morning_observation_window')).toBe(true)
      expect(intradayWindowParamKeys.has('morning_start')).toBe(true)
      expect(intradayWindowParamKeys.has('morning_end')).toBe(true)
    })

    it('should contain afternoon session params', () => {
      expect(intradayWindowParamKeys.has('afternoon_window')).toBe(true)
      expect(intradayWindowParamKeys.has('afternoon_observation_window')).toBe(true)
      expect(intradayWindowParamKeys.has('afternoon_start')).toBe(true)
      expect(intradayWindowParamKeys.has('afternoon_end')).toBe(true)
    })

    it('should contain lunch session params', () => {
      expect(intradayWindowParamKeys.has('lunch_window')).toBe(true)
      expect(intradayWindowParamKeys.has('lunch_session_window')).toBe(true)
      expect(intradayWindowParamKeys.has('lunch_start')).toBe(true)
      expect(intradayWindowParamKeys.has('lunch_end')).toBe(true)
    })

    it('should contain early/midday session params', () => {
      expect(intradayWindowParamKeys.has('early_session_window')).toBe(true)
      expect(intradayWindowParamKeys.has('early_session_start')).toBe(true)
      expect(intradayWindowParamKeys.has('early_session_end')).toBe(true)
      expect(intradayWindowParamKeys.has('midday_session_window')).toBe(true)
      expect(intradayWindowParamKeys.has('midday_session_start')).toBe(true)
      expect(intradayWindowParamKeys.has('midday_session_end')).toBe(true)
    })
  })

  describe('DEFAULT_BACKTEST_PARAMS', () => {
    it('should have correct default symbol', () => {
      expect(DEFAULT_BACKTEST_PARAMS.symbol).toBe('000001.SZ')
    })

    it('should have correct default strategy', () => {
      expect(DEFAULT_BACKTEST_PARAMS.strategy).toBe('ma-crossover')
    })

    it('should have correct financial defaults', () => {
      expect(DEFAULT_BACKTEST_PARAMS.initial_capital).toBe(1000000)
      expect(DEFAULT_BACKTEST_PARAMS.commission).toBe(0.0003)
      expect(DEFAULT_BACKTEST_PARAMS.stamp_duty).toBe(0.001)
      expect(DEFAULT_BACKTEST_PARAMS.min_commission).toBe(5)
    })

    it('should have correct default period', () => {
      expect(DEFAULT_BACKTEST_PARAMS.period).toBe('1d')
    })

    it('should have correct data source', () => {
      expect(DEFAULT_BACKTEST_PARAMS.data_source).toBe('akshare')
    })

    it('should have multi_timeframe disabled by default', () => {
      expect(DEFAULT_BACKTEST_PARAMS.use_multi_timeframe).toBe(false)
    })

    it('should have correct futures defaults', () => {
      expect(DEFAULT_BACKTEST_PARAMS.margin_ratio).toBe(0.12)
      expect(DEFAULT_BACKTEST_PARAMS.contract_multiplier).toBe(300)
      expect(DEFAULT_BACKTEST_PARAMS.futures_fee_mode).toBe('value')
      expect(DEFAULT_BACKTEST_PARAMS.futures_fee_per_lot).toBe(10)
    })

    it('should have correct slippage defaults', () => {
      expect(DEFAULT_BACKTEST_PARAMS.slippage_mode).toBe('none')
      expect(DEFAULT_BACKTEST_PARAMS.slippage_value).toBe(0)
    })

    it('should have execution_mode default', () => {
      expect(DEFAULT_BACKTEST_PARAMS.execution_mode).toBe('default')
    })

    it('should have a valid start_date', () => {
      expect(DEFAULT_BACKTEST_PARAMS.start_date).toMatch(/^\d{4}-\d{2}-\d{2}$/)
    })

    it('should have a valid end_date (today)', () => {
      expect(DEFAULT_BACKTEST_PARAMS.end_date).toMatch(/^\d{4}-\d{2}-\d{2}$/)
      const today = new Date().toISOString().slice(0, 10)
      expect(DEFAULT_BACKTEST_PARAMS.end_date).toBe(today)
    })
  })
})
