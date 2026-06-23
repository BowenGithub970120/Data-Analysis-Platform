export const STRATEGY_PARAM_LABEL_KEY_MAP = {
  快线周期: 'fast_period',
  慢线周期: 'slow_period',
  止损比例: 'stop_loss',
  止盈比例: 'take_profit',
  布林周期: 'period',
  标准差倍数: 'std_dev',
  回归中轨平仓: 'exit_mid',
  RSI周期: 'rsi_period',
  'RSI 周期': 'rsi_period',
  超卖阈值: 'oversold',
  超买阈值: 'overbought',
  回看周期: 'lookback',
  候选数量: 'top_n',
  调仓周期: 'rebalance_days',
  ATR周期: 'atr_period',
  'ATR 周期': 'atr_period',
  ATR倍数: 'atr_mult',
  'ATR 倍数': 'atr_mult',
  启用移动止损: 'use_trailing',
  保证金比率: 'margin_ratio',
  合约乘数: 'contract_multiplier'
} as const

export const normalizeParamKey = (value: string) =>
  value
    .trim()
    .replace(/[^\w\s-]/g, '')
    .replace(/[\s-]+/g, '_')
    .replace(/^_+|_+$/g, '')
    .toLowerCase()

export const getMappedParamKeyByLabel = (label: string) => {
  const trimmedLabel = label.trim()
  return (
    STRATEGY_PARAM_LABEL_KEY_MAP[trimmedLabel as keyof typeof STRATEGY_PARAM_LABEL_KEY_MAP] || ''
  )
}

export const autoGenerateParamKey = (label: string, fallbackIndex?: number) => {
  const mappedKey = getMappedParamKeyByLabel(label)
  if (mappedKey) return mappedKey

  const normalized = normalizeParamKey(label)
  if (normalized) return normalized

  return fallbackIndex !== undefined ? `field_${fallbackIndex + 1}` : ''
}

export const normalizeStrategyParamField = <T extends { key: string; label: string }>(
  param: T,
  fallbackIndex?: number
): T => {
  const normalizedLabel = param.label.trim()
  const normalizedKey =
    (param.key || '').trim() || autoGenerateParamKey(normalizedLabel, fallbackIndex)

  return {
    ...param,
    label: normalizedLabel,
    key: normalizedKey
  }
}

export const normalizeStrategyParamFields = <T extends { key: string; label: string }>(
  params: T[]
) => {
  return params.map((param, index) => normalizeStrategyParamField(param, index))
}
