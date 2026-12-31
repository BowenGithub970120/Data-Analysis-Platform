/**
 * tearsheet-metrics — Tear Sheet 的 Tab / KPI / 指标定义与格式化
 *
 * 从 QuantTearSheetPanel 抽出：纯常量 + 纯函数，不含响应式状态，便于单测与复用。
 */

export interface TearSheetTab {
  key: string
  label: string
  icon: string
}

/** Tab 导航定义（顺序即展示顺序） */
export const TEAR_SHEET_TABS: TearSheetTab[] = [
  { key: 'returns', label: '收益概览', icon: 'ri-line-chart-line' },
  { key: 'drawdown', label: '回撤分析', icon: 'ri-arrow-down-line' },
  { key: 'rolling', label: '滚动指标', icon: 'ri-loop-left-line' },
  { key: 'risk', label: '风险分析', icon: 'ri-shield-line' },
  { key: 'ability', label: '能力归因', icon: 'ri-bar-chart-grouped-line' },
  { key: 'transactions', label: '交易分析', icon: 'ri-exchange-line' },
  { key: 'metrics', label: '全量指标', icon: 'ri-table-line' },
  { key: 'roundtrip', label: 'Round-Trip', icon: 'ri-refresh-line' },
  { key: 'capacity', label: '容量分析', icon: 'ri-scales-line' },
  { key: 'attribution', label: '绩效归因', icon: 'ri-pie-chart-2-line' }
]

export interface MetricItem {
  key: string
  label: string
  format: 'pct' | 'num2' | 'int'
}

/** 风险 KPI 定义（Tab 4 风险分析用，key 对应 PerformanceReport.metrics 字段） */
export const RISK_KPI_ITEMS: Array<MetricItem & { color: string }> = [
  { key: 'var_95', label: 'VaR(95%)', format: 'pct', color: 'down' },
  { key: 'cvar_95', label: 'CVaR(95%)', format: 'pct', color: 'down' },
  { key: 'skewness', label: '偏度', format: 'num2', color: '' },
  { key: 'kurtosis', label: '峰度', format: 'num2', color: '' },
  { key: 'downside_volatility', label: '下行波动率', format: 'pct', color: '' },
  { key: 'tail_ratio', label: 'Tail Ratio', format: 'num2', color: '' }
]

/** 全量指标定义（Tab 7，higherBetter 为 null 表示无方向性） */
export const ALL_METRIC_ITEMS: Array<MetricItem & { higherBetter: boolean | null }> = [
  { key: 'total_return', label: '总收益', format: 'pct', higherBetter: true },
  { key: 'annual_return', label: '年化收益', format: 'pct', higherBetter: true },
  { key: 'sharpe_ratio', label: '夏普比率', format: 'num2', higherBetter: true },
  { key: 'calmar_ratio', label: '卡玛比率', format: 'num2', higherBetter: true },
  { key: 'sortino_ratio', label: '索提诺比率', format: 'num2', higherBetter: true },
  { key: 'omega_ratio', label: 'Omega 比率', format: 'num2', higherBetter: true },
  { key: 'max_drawdown', label: '最大回撤', format: 'pct', higherBetter: false },
  { key: 'max_drawdown_duration', label: '回撤持续(日)', format: 'int', higherBetter: false },
  { key: 'volatility', label: '年化波动率', format: 'pct', higherBetter: false },
  { key: 'alpha', label: 'Alpha', format: 'pct', higherBetter: true },
  { key: 'beta', label: 'Beta', format: 'num2', higherBetter: null },
  { key: 'information_ratio', label: '信息比率', format: 'num2', higherBetter: true },
  { key: 'win_rate', label: '上涨日占比', format: 'pct', higherBetter: true },
  { key: 'avg_win', label: '平均盈利', format: 'pct', higherBetter: true },
  { key: 'avg_loss', label: '平均亏损', format: 'pct', higherBetter: false },
  { key: 'skewness', label: '偏度', format: 'num2', higherBetter: null },
  { key: 'kurtosis', label: '峰度', format: 'num2', higherBetter: null },
  { key: 'var_95', label: 'VaR(95%)', format: 'pct', higherBetter: false },
  { key: 'cvar_95', label: 'CVaR(95%)', format: 'pct', higherBetter: false },
  { key: 'tail_ratio', label: 'Tail Ratio', format: 'num2', higherBetter: true },
  { key: 'downside_volatility', label: '下行波动率', format: 'pct', higherBetter: false }
]

/**
 * 从「指标对象」里按键取值。
 *
 * 为什么需要它：指标键来自配置表（`MetricItem.key: string`），而 `report.metrics`
 * 是一个收窄到具体字段的对象类型，直接用 `metrics[key]` 会触发 TS7053
 * （隐式 any 索引）。这里显式做一次边界收窄，比在模板里撒类型断言干净。
 */
export function pickMetricValue(metrics: unknown, key: string): number | null | undefined {
  if (!metrics || typeof metrics !== 'object') return undefined
  const val = (metrics as Record<string, unknown>)[key]
  return typeof val === 'number' ? val : null
}

/** 指标格式化：pct=百分比、num2=两位小数、int=整数 */
export function formatMetric(val: number | null | undefined, format: string): string {
  if (val === null || val === undefined) return '—'
  switch (format) {
    case 'pct':
      return `${(val * 100).toFixed(2)}%`
    case 'num2':
      return val.toFixed(2)
    case 'int':
      return String(Math.round(val))
    default:
      return String(val)
  }
}

/** 按「越大越好 / 越小越好」给出涨跌色 class；无方向性时返回空 */
export function getMetricColor(
  val: number | null | undefined,
  item: { higherBetter: boolean | null }
): string {
  if (val === null || val === undefined) return ''
  if (item.higherBetter === null) return ''
  return item.higherBetter ? (val >= 0 ? 'up' : 'down') : val <= 0 ? 'up' : 'down'
}
