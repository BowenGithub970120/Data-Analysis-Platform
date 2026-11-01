import type { BacktestRequest } from '@/api/quant/backtrader'

// ---------- Reserved param keys (37 entries) ----------

export const reservedParamKeys = new Set([
  'symbol',
  'strategy',
  'strategy_code',
  'start_date',
  'end_date',
  'initial_capital',
  'commission',
  'commission_template',
  'stamp_duty',
  'min_commission',
  'futures_fee_mode',
  'futures_fee_per_lot',
  'period',
  'benchmark_symbol',
  'data_source',
  'data_profile',
  'required_columns',
  'csv_path',
  'use_multi_timeframe',
  'reference_period',
  'margin_ratio',
  'contract_multiplier',
  'option_type',
  'expiry_date',
  'strike_price',
  'risk_free_rate',
  'slippage_mode',
  'slippage_value',
  'slip_open',
  'slip_match',
  'slip_out',
  'slip_limit',
  'liquidity_limit_mode',
  'liquidity_limit_value',
  'liquidity_minmov',
  'execution_mode'
])

// ---------- Intraday window param keys (20 entries) ----------

export const intradayWindowParamKeys = new Set([
  'morning_observation_window',
  'afternoon_observation_window',
  'morning_start',
  'morning_end',
  'afternoon_start',
  'afternoon_end',
  'morning_window',
  'afternoon_window',
  'lunch_window',
  'lunch_start',
  'lunch_end',
  'early_session_window',
  'midday_session_window',
  'early_session_start',
  'early_session_end',
  'midday_session_start',
  'midday_session_end',
  'lunch_session_window',
  'lunch_session_start',
  'lunch_session_end'
])

// ---------- Default backtest params ----------
// These are the hardcoded fallback values used when store.sharedBacktestParams
// is not yet initialized or for resetBaseParams.

// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export const DEFAULT_BACKTEST_PARAMS: BacktestRequest & Record<string, any> = {
  symbol: '000001.SZ',
  strategy: '122_sma_hold',
  start_date: '2022-01-01',
  end_date: new Date().toISOString().slice(0, 10),
  initial_capital: 1000000,
  commission: 0.0003,
  commission_template: 'stock_a_share',
  stamp_duty: 0.001,
  min_commission: 5,
  futures_fee_mode: 'value',
  futures_fee_per_lot: 10,
  period: '1d',
  benchmark_symbol: '',
  data_source: 'akshare',
  use_multi_timeframe: false,
  reference_period: undefined,
  margin_ratio: 0.12,
  contract_multiplier: 300,
  option_type: 'call',
  expiry_date: '',
  strike_price: 3.0,
  risk_free_rate: 0.025,
  slippage_mode: 'none',
  slippage_value: 0,
  slip_open: true,
  slip_match: true,
  slip_out: false,
  slip_limit: true,
  liquidity_limit_mode: 'none',
  liquidity_limit_value: 0,
  liquidity_minmov: 0.01,
  execution_mode: 'default'
}
