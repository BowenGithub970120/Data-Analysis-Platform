/**
 * 统一百分比格式化（单一事实源，Q-P1.3 口径统一）。
 *
 * 约定：入参为「小数 / 分数」（如 0.1234 表示 12.34%），函数内部 ×100。
 * 与后端 backtest / performance 指标口径一致（收益率、回撤、波动率、Alpha 等均为分数）。
 *
 * 不可用值（null / undefined / NaN）→ '—'（诚实显示，不伪装为 0，见 Q-P0.8 数据治理红线）。
 * 正数显式带 '+' 号（金融惯例，与原 useRiskMetrics / EvalMetricsPanel / useBacktestMetrics 实现一致）。
 */

export function formatPercent(value: number | null | undefined, decimals = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—'
  }
  const sign = value >= 0 ? '+' : ''
  return `${sign}${(value * 100).toFixed(decimals)}%`
}
