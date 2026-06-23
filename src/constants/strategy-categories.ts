export interface StrategyCategoryOption {
  key: string
  label: string
  order: number
}

export const STRATEGY_CATEGORY_OPTIONS: StrategyCategoryOption[] = [
  { key: 'arbitrage', label: '套利', order: 1 },
  { key: 'breakout', label: '突破', order: 2 },
  { key: 'trend', label: '趋势', order: 3 },
  { key: 'combo', label: '组合', order: 4 },
  { key: 'indicator', label: '技术指标', order: 5 },
  { key: 'demo', label: '示例', order: 98 },
  { key: 'special', label: '特殊数据', order: 99 },
  { key: 'other', label: '其他', order: 100 }
]

const CATEGORY_KEY_MAP: Record<string, string> = {
  套利: 'arbitrage',
  突破: 'breakout',
  趋势: 'trend',
  组合: 'combo',
  技术指标: 'indicator',
  振荡: 'indicator',
  执行: 'indicator',
  示例: 'demo',
  特殊数据: 'special',
  其他: 'other',
  做市: 'other',
  模拟: 'demo',
  live: 'other',
  simulate: 'arbitrage'
}

const CATEGORY_LABEL_MAP = Object.fromEntries(
  STRATEGY_CATEGORY_OPTIONS.map((item) => [item.key, item.label])
) as Record<string, string>

export const normalizeStrategyCategoryKey = (value?: string) => {
  const normalized = (value || '').trim()
  return CATEGORY_KEY_MAP[normalized] || 'trend'
}

export const getStrategyCategoryLabel = (value?: string) => {
  const key = normalizeStrategyCategoryKey(value)
  return CATEGORY_LABEL_MAP[key] || '趋势'
}

export const getStrategyCategoryOptionsByKeys = (keys: string[]) => {
  const keySet = new Set(keys)
  return STRATEGY_CATEGORY_OPTIONS.filter((item) => keySet.has(item.key)).sort(
    (a, b) => a.order - b.order
  )
}
