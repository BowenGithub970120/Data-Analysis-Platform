/**
 * 回测结果数据来源标签（V0.2 可信护栏 / D-A4-02 前端收尾）
 * ---------------------------------------------------------------------------
 * 后端在取数降级时会把 request.data_source 改成 "mock" 并写进响应 meta
 * （backtest_service.py:311）；未知来源或 mock 一律不得兜底显示成 akshare，
 * 否则模拟数据会被误读为真实行情（ADR-042「降级必须可见」）。
 *
 * 独立成零依赖模块，便于行为锁直接 import，不必拉起整个 useBacktestExecution
 * （后者依赖 router / store / API，易在单测里引入环境噪声）。
 */

/** 页面数据源可信态，与 page-config.ts 的 QuantDataSource 保持一致（此处重复声明以避免循环依赖） */
export type BacktestDataSourceState = 'real' | 'mock' | 'fixture' | 'unmeasured'

/** 把后端下发的 data_source 转成用户可读标签；未知来源显式暴露，不伪装 */
export function normalizeDataSourceLabel(source?: string | null): string {
  const key = String(source ?? '')
    .trim()
    .toLowerCase()
  if (key === 'mock') return '模拟数据 (mock)'
  if (key === 'xtquant') return 'xtquant'
  if (key === 'csv') return 'CSV'
  if (key === 'akshare') return 'akshare'
  return key ? `未知来源 (${key})` : '来源未标注'
}

/**
 * 按本次回测结果推导页头徽标状态。
 * 无结果时一律显示「未测量」，避免把配置基线里的真实记录误当成当前结果可信。
 */
export function resolveDataSourceState(
  source: string | null | undefined,
  hasResult: boolean
): BacktestDataSourceState {
  if (!hasResult) return 'unmeasured'
  const key = String(source ?? '')
    .trim()
    .toLowerCase()
  if (key === 'mock') return 'mock'
  if (key === 'fixture') return 'fixture'
  if (key) return 'real'
  return 'unmeasured'
}
