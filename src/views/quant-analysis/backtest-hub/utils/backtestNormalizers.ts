/**
 * backtestNormalizers.ts
 * 回测相关的工具函数集合
 * 从 useBacktestExecution.ts 提取而来
 */

interface NormalizedTradeRow {
  date: string
  side: 'buy' | 'sell'
  price: number
  volume: number
  amount: number
  commission: number
  pnl: number
  pnl_rate: number
  holding_days: number | undefined
}

interface BacktraderResultPoint {
  date: string
  value: number
}

interface NormalizedDrawdownPoint {
  date: string
  drawdown: number
}

interface KlinePoint {
  date: string
  open: number
  high: number
  low: number
  close: number
  volume: number
}

// ── 任务状态标签映射 ─────────────────────────────────────────
const taskStatusLabelMap: Record<string, string> = {
  success: '已完成',
  failed: '失败',
  cancelled: '已取消',
  running: '执行中',
  queued: '排队中'
}

const streamStepLabelMap: Record<string, string> = {
  done: '完成',
  running: '执行中',
  queued: '排队中',
  failed: '失败',
  cancelled: '已取消',
  fallback: '回退执行',
  'batch-prepare': '批量准备',
  'batch-result': '结果整理',
  'batch-done': '批量完成',
  'partial-failed': '部分失败'
}

/**
 * 格式化任务状态标签
 */
export const formatTaskStatusLabel = (status?: string | null): string => {
  const key = String(status || '')
    .trim()
    .toLowerCase()
  return taskStatusLabelMap[key] || (status ? String(status) : '未知状态')
}

/**
 * 格式化流式步骤标签
 */
export const formatStreamStepLabel = (step?: string | null): string => {
  const key = String(step || '')
    .trim()
    .toLowerCase()
  return streamStepLabelMap[key] || (step ? String(step) : '执行中')
}

/**
 * 归一化任务消息
 */
export const normalizeTaskMessage = (message?: string | null): string => {
  const raw = String(message || '').trim()
  if (!raw) return ''
  if (raw === '回测流式任务已结束') return '结果整理中'
  if (raw === '回测完成') return '结果整理中'
  return raw
}

/**
 * 归一化任务错误消息
 */
export const normalizeTaskErrorMessage = (message?: string | null): string => {
  const raw = String(message || '').trim()
  if (!raw) return ''
  if (raw === '回测流式任务已结束') return ''
  return raw
}

/**
 * 解析指标数值
 * @param value - 输入值
 * @param isPercent - 是否为百分比
 */
export const parseMetricNumber = (value: unknown, isPercent = false): number => {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return isPercent ? (Math.abs(value) > 1 ? value / 100 : value) : value
  }
  if (typeof value === 'string') {
    const normalized = value.replace(/[¥,%\s,]/g, '')
    const parsed = Number(normalized)
    if (Number.isFinite(parsed)) {
      return isPercent ? parsed / 100 : parsed
    }
  }
  return 0
}

/**
 * 从资金曲线构建收益率数组
 */
export const buildReturnsFromEquityCurve = (equityCurve: number[]) =>
  equityCurve.map((value, index, list) => {
    if (index === 0) return 0
    const prev = Number(list[index - 1] || 0)
    return prev ? (Number(value || 0) - prev) / prev : 0
  })

/**
 * 归一化单条交易记录
 */
export const normalizeTradeRow = (trade: Record<string, unknown>): NormalizedTradeRow => {
  const rawDate = trade.date || trade.datetime || trade.trade_date || ''
  const sideText = String(trade.side || trade.direction || trade.action || '').toLowerCase()
  const side =
    sideText.includes('sell') || sideText.includes('short') || sideText.includes('平')
      ? 'sell'
      : 'buy'
  const volume = Number(trade.volume ?? trade.size ?? trade.qty ?? trade.quantity ?? 0)
  const price = Number(trade.price ?? trade.executed_price ?? trade.execution_price ?? 0)
  const amount = Number(trade.amount ?? trade.value ?? volume * price)
  const commission = Number(trade.commission ?? trade.comm ?? 0)
  const pnl = Number(trade.pnl ?? trade.profit ?? trade.profit_loss ?? trade.net_pnl ?? 0)
  const rawPnlRate = Number(trade.pnl_rate ?? trade.profit_rate ?? trade.return_rate ?? 0)
  const pnlRate = Math.abs(rawPnlRate) > 1 ? rawPnlRate : rawPnlRate * 100
  const holdingDaysRaw = Number(
    trade.holding_days ?? trade.holdingDays ?? trade.hold_days ?? trade.duration ?? 0
  )
  return {
    date: String(rawDate).slice(0, 10),
    side,
    price,
    volume,
    amount,
    commission,
    pnl,
    pnl_rate: pnlRate,
    holding_days: Number.isFinite(holdingDaysRaw) && holdingDaysRaw > 0 ? holdingDaysRaw : 0
  }
}

/**
 * 从结果对象中提取交易列表
 */
export const extractTradesFromResult = (
  source: Record<string, unknown> | null | undefined
): NormalizedTradeRow[] => {
  if (!source) return []
  const summary =
    source.summary && typeof source.summary === 'object'
      ? (source.summary as Record<string, unknown>)
      : {}
  const meta =
    source.meta && typeof source.meta === 'object' ? (source.meta as Record<string, unknown>) : {}
  const candidates = [
    source.trades,
    source.trade_list,
    (summary as Record<string, unknown>).trades,
    (summary as Record<string, unknown>).trade_list,
    (meta as Record<string, unknown>).trades,
    (meta as Record<string, unknown>).trade_list
  ]
  for (const candidate of candidates) {
    if (Array.isArray(candidate) && candidate.length) {
      return candidate.map((item) => normalizeTradeRow(item as Record<string, unknown>))
    }
  }
  return []
}

/**
 * 映射策略资产类型
 */
export const mapStrategyAsset = (assetType?: string): string => {
  if (assetType === 'futures') return 'futures'
  if (assetType === 'options') return 'options'
  return 'stock'
}

/**
 * 推断交易标签页是否禁用
 */
export const inferTradeTabDisabled = (
  result: Record<string, unknown> | null,
  trades: NormalizedTradeRow[] | Record<string, unknown>[]
): boolean => {
  if (!result) return true
  if (trades.length > 0) return false
  const summary = (
    result.summary && typeof result.summary === 'object' ? result.summary : {}
  ) as Record<string, unknown>
  const totalTrades = Number(summary.total_trades ?? summary.trade_count ?? 0)
  return totalTrades <= 0
}

/**
 * 归一化 BacktraderResult 用于 DrawdownChart 等子组件
 * @param result - 回测结果
 * @param initialCapital - 初始资金
 */
export const normalizeBacktraderResult = (
  result: Record<string, unknown> | null | undefined,
  initialCapital: number
) => {
  if (!result) return null
  const equityCurve: BacktraderResultPoint[] = Array.isArray(result.equityCurve)
    ? (result.equityCurve as unknown[]).map((value: unknown, index: number) => ({
        date: Array.isArray(result.timestamps) ? String(result.timestamps[index] || '') : '',
        value: Number(value || 0)
      }))
    : []
  const equityPeaks: number[] = []
  let runningPeak = 0
  const drawdownCurve: NormalizedDrawdownPoint[] = equityCurve.map((item) => {
    runningPeak = Math.max(runningPeak, item.value)
    equityPeaks.push(runningPeak)
    return {
      date: item.date,
      drawdown: runningPeak > 0 ? (item.value - runningPeak) / runningPeak : 0
    }
  })
  const meta =
    result.meta && typeof result.meta === 'object'
      ? (result.meta as Record<string, unknown>)
      : undefined
  const klineRaw = Array.isArray(meta?.kline)
    ? (meta.kline as Array<Record<string, unknown>>) || []
    : []
  const kline: KlinePoint[] = klineRaw.map((item) => ({
    date: String(item.date || item.time || ''),
    open: Number(item.open || 0),
    high: Number(item.high || 0),
    low: Number(item.low || 0),
    close: Number(item.close || 0),
    volume: Number(item.volume || 0)
  }))
  return {
    symbol: String(result.stockCode || ''),
    summary: {
      total_return: String(result.totalReturn ?? 0),
      annual_return: String(result.annualReturn ?? 0),
      sharpe_ratio: String(result.sharpeRatio ?? 0),
      max_drawdown: String(result.maxDrawdown ?? 0),
      max_drawdown_duration: 0,
      win_rate: String(result.winRate ?? 0),
      profit_loss_ratio: String(result.profitLossRatio ?? 0),
      total_trades: Array.isArray(result.trades) ? result.trades.length : 0,
      profit_trades: 0,
      loss_trades: 0,
      avg_holding_days: '0',
      final_value: String(equityCurve[equityCurve.length - 1]?.value ?? 0),
      initial_capital: String(initialCapital ?? 100000)
    },
    equity_curve: equityCurve,
    drawdown_curve: drawdownCurve,
    trades: Array.isArray(result.trades) ? (result.trades as NormalizedTradeRow[]) : [],
    kline,
    meta: meta as Record<string, string | number | boolean | undefined> | undefined,
    indicators: {
      dates: Array.isArray(result.timestamps) ? (result.timestamps as string[]) : [],
      close: Array.isArray(result.equityCurve) ? (result.equityCurve as number[]) : [],
      volume: []
    }
  }
}
