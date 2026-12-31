/**
 * useBacktestExecution
 * 职责：回测完成处理、结果归一化、批量结果管理、任务状态 UI 文本
 */
import { computed, ref, type ComputedRef } from 'vue'
import { ElMessage } from '@/utils/element'
import { canAccessTrading, QUANT_TRADING_DENIED_MSG } from '@/views/quant-analysis/quant-common'
import { useRouter } from 'vue-router'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { useQuantSharedStore } from '@/store/modules/quant-shared'
import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { performanceApi } from '@/api/quant/performance'
import type {
  BacktestResult,
  AssetType,
  DataSource,
  SharedBacktestParams
} from '@/types/quant-analysis'
import type { Trade } from '@/api/quant/backtrader'
import type { KlineItem } from './useBacktestCharts'
import { normalizeDataSourceLabel } from './dataSourceLabel'
import {
  formatStreamStepLabel,
  normalizeTaskMessage,
  normalizeTaskErrorMessage,
  parseMetricNumber,
  buildReturnsFromEquityCurve,
  extractTradesFromResult,
  mapStrategyAsset,
  inferTradeTabDisabled,
  normalizeBacktraderResult
} from '../utils/backtestNormalizers'

// 重新导出工具函数供外部使用
export { mapStrategyAsset, inferTradeTabDisabled }

type BacktestTaskRow = {
  id: string
  strategyName: string
  status: string
  progress: number
  step?: string
  message?: string
  currentSymbol?: string
  currentIndex?: number
  totalSymbols?: number
  errorMessage?: string
  dataSource?: string
  updatedAt: string
}

/** 引擎返回的回测结果（含蛇形字段用于归一化） */
interface NormalizingResult extends BacktestResult {
  equity_curve?: Array<{ date?: string; value?: number }>
  benchmark_returns?: number[]
  benchmark_symbol?: string
  relative_return?: number
  symbol?: string
  kline?: KlineItem[]
  taskId?: string
  strategyVersion?: string
  strategyStatus?: BacktestResult['strategyStatus']
  evaluationStatus?: BacktestResult['evaluationStatus']
  evaluationSummary?: string
  evaluationReasons?: string[]
}

// ── Composable ─────────────────────────────────────────────────
export function useBacktestExecution(
  activeAsset: ComputedRef<AssetType>,
  localDataSource: Ref<DataSource>,
  sharedBacktestParams: ComputedRef<SharedBacktestParams>
) {
  const strategyStore = useQuantStrategyStore()
  const sharedStore = useQuantSharedStore()
  const backtestStore = useQuantBacktestStore()
  const dsStore = useQuantDataSourceStore()
  const router = useRouter()
  const selectedResearchStrategy = computed(() => strategyStore.selectedResearchStrategy)
  const evalData = computed(() => sharedStore.evalData)

  const selectedStrategy = computed(() => selectedResearchStrategy.value)
  const selectedStrategyId = computed(() => strategyStore.selectedResearchStrategyId)

  const batchResultList = ref<BacktestResult[]>([])
  const tradeList = ref<Trade[]>([])
  const backtestConfigSnapshot = ref<{
    params: Record<string, unknown>
    selectedSymbols: string[]
    dataSource: string
    strategyId: string
  } | null>(null)
  const lastRunSummary = ref<{
    mode: string
    strategyName: string
    count: number
    avgReturn: number
    winRate: number
    bestSymbol: string
    worstSymbol: string
  } | null>(null)
  const capacityAnalysis = ref<Record<string, unknown> | null>(null)
  const roundTripAnalysis = ref<Record<string, unknown> | null>(null)
  const attributionAnalysis = ref<Record<string, unknown> | null>(null)

  const latestTask = computed(() => backtestStore.sortedBacktestTasks[0] || null)
  const sortedBacktestHistory = computed(() => backtestStore.sortedBacktestHistory || [])

  const latestBacktestResult = computed(
    () =>
      sharedStore.lastBacktestResult ||
      (sortedBacktestHistory.value.length > 0 ? sortedBacktestHistory.value[0] : null)
  )

  const hasEvalData = computed(() => {
    const result = latestBacktestResult.value
    return !!(
      evalData.value?.returns?.length ||
      (Array.isArray(result?.returns) && result.returns.length) ||
      (Array.isArray(result?.equityCurve) && result.equityCurve.length)
    )
  })

  const hasAnyResult = computed(
    () => !!latestBacktestResult.value || hasEvalData.value || batchResultList.value.length > 0
  )

  const latestTaskPanel = computed<BacktestTaskRow | null>(() => {
    const result = latestBacktestResult.value
    const sortedTasks = backtestStore.sortedBacktestTasks || []
    if (result?.strategyId) {
      const matchedTask = sortedTasks.find(
        (task) =>
          task.strategyId === result.strategyId &&
          task.status !== 'cancelled' &&
          (task.currentSymbol === result.stockCode || task.symbols.includes(result.stockCode))
      )
      if (matchedTask) {
        return {
          id: matchedTask.id,
          strategyName: matchedTask.strategyName,
          status: matchedTask.status,
          progress: matchedTask.progress,
          step: matchedTask.step,
          message: matchedTask.message,
          currentSymbol: matchedTask.currentSymbol,
          currentIndex: matchedTask.currentIndex,
          totalSymbols: matchedTask.totalSymbols,
          errorMessage: matchedTask.errorMessage,
          dataSource: matchedTask.dataSource,
          updatedAt: matchedTask.updatedAt
        }
      }
    }
    const fallbackTask = sortedTasks.find((task) => task.status !== 'cancelled') || latestTask.value
    if (!fallbackTask) return null
    return {
      id: fallbackTask.id,
      strategyName: fallbackTask.strategyName,
      status: fallbackTask.status,
      progress: fallbackTask.progress,
      step: fallbackTask.step,
      message: fallbackTask.message,
      currentSymbol: fallbackTask.currentSymbol,
      currentIndex: fallbackTask.currentIndex,
      totalSymbols: fallbackTask.totalSymbols,
      errorMessage: fallbackTask.errorMessage,
      dataSource: fallbackTask.dataSource,
      updatedAt: fallbackTask.updatedAt
    }
  })

  // D-A4-02 收尾：后端取数降级时会把 data_source 改为 "mock"，
  // 不得再兜底显示成 akshare（降级必须可见，ADR-042）
  const resolveDataSourceLabel = normalizeDataSourceLabel

  const latestMeta = computed<Record<string, unknown>>(() => {
    const raw = latestBacktestResult.value?.meta
    return raw && typeof raw === 'object' ? raw : {}
  })

  const latestResolvedDataSource = computed(() => {
    const metaSource = String(latestMeta.value.data_source || '')
      .trim()
      .toLowerCase()
    if (metaSource) return metaSource
    const taskSource = String(latestTaskPanel.value?.dataSource || '')
      .trim()
      .toLowerCase()
    if (taskSource) return taskSource
    return String(localDataSource.value || '')
      .trim()
      .toLowerCase()
  })

  const latestFailureReason = computed(() => {
    const task = latestTaskPanel.value
    // 只有失败任务才有失败原因，避免成功任务的进度消息被误判为 FAIL
    if (!task || task.status !== 'failed') return ''
    const raw = normalizeTaskErrorMessage(task.errorMessage || task.message)
    if (!raw) return ''
    if (/xtquant 数据源不可用|xtquant 无法获取参考周期数据|xtquant 数据获取失败/i.test(raw)) {
      return 'xtquant 未连接、无权限或当前标的/周期未返回数据'
    }
    if (/策略代码错误|未找到策略类|不允许导入模块|语法错误|next\(self\)/i.test(raw)) {
      return '当前策略代码不是可执行的 Backtrader 源码，或包含受限导入'
    }
    if (/获取数据为空|无法获取数据|参考周期数据/i.test(raw)) {
      return '行情数据为空，请检查标的代码、日期范围与周期设置'
    }
    return raw
  })

  const latestFailureHint = computed(() => {
    const task = latestTaskPanel.value
    if (!task || task.status !== 'failed') return ''
    const source = latestResolvedDataSource.value
    if (source === 'xtquant') {
      return '已按你的选择锁定 xtquant；若失败，不会再自动切换到 akshare。'
    }
    if (source === 'csv') {
      return '当前为 CSV 回测，请确认上传文件字段包含 datetime/open/high/low/close/volume。'
    }
    return '当前为 akshare 链路；若外部源不稳定，可能继续回退到 Eastmoney / 新浪。'
  })

  const latestTaskStatusTone = computed(() => {
    const status = latestTaskPanel.value?.status
    if (status === 'success') return 'badge-success'
    if (status === 'failed' || status === 'cancelled') return 'badge-waiting'
    return 'badge-waiting'
  })

  const latestTaskStatusText = computed(() => {
    const task = latestTaskPanel.value
    if (!task) return '暂无任务'
    if (task.status === 'failed') {
      return task.errorMessage || task.message || '任务执行失败'
    }
    if (task.status === 'cancelled') {
      return task.message || '任务已取消'
    }
    if (task.status === 'success') {
      return normalizeTaskMessage(task.message) || '任务已完成'
    }
    return normalizeTaskMessage(task.message) || formatStreamStepLabel(task.step) || '任务执行中'
  })

  const latestTaskFailureList = computed(() => {
    const raw = String(latestTaskPanel.value?.errorMessage || '')
    if (!raw.trim()) return [] as string[]
    return raw
      .split(/[；\n|]+/)
      .map((item) => item.trim())
      .filter(Boolean)
      .slice(0, 8)
  })

  // 订单手数估算
  const normalizeOrderSize = (price: number) => {
    if (!Number.isFinite(price) || price <= 0) return 0
    const capital = Number(sharedBacktestParams.value.initialCapital || 0)
    if (!Number.isFinite(capital) || capital <= 0) return 0
    const boardLot = activeAsset.value === 'stock' ? 100 : 1
    return Math.floor(capital / price / boardLot) * boardLot
  }

  // 加载高级绩效分析（容量分析、往返交易分析、归因分析）
  const loadAdvancedAnalysis = async (result: BacktestResult) => {
    const resultInput = result as unknown as Record<string, unknown>
    try {
      const [capacity, roundTrip, attribution] = await Promise.all([
        performanceApi.capacity(resultInput, {
          initialCapital: sharedBacktestParams.value.initialCapital
        }),
        performanceApi.roundTrip(resultInput, {
          initialCapital: sharedBacktestParams.value.initialCapital
        }),
        performanceApi.attribution(resultInput, {
          initialCapital: sharedBacktestParams.value.initialCapital
        })
      ])
      capacityAnalysis.value = capacity as unknown as Record<string, unknown>
      roundTripAnalysis.value = roundTrip as unknown as Record<string, unknown>
      attributionAnalysis.value = attribution as unknown as Record<string, unknown>
    } catch (error) {
      console.warn('高级绩效分析加载失败', error)
    }
  }

  // 回测完成主处理函数
  const handleBacktestComplete = async (result: BacktestResult) => {
    if (!result) {
      console.warn('[handleBacktestComplete] 收到空结果，跳过处理')
      return
    }
    try {
      const raw = result as NormalizingResult

      const rawSummary =
        raw.summary && typeof raw.summary === 'object'
          ? (raw.summary as Record<string, unknown>)
          : {}
      const taskId = String(raw.taskId || '')
      const rawEquityCurve = Array.isArray(raw.equity_curve) ? raw.equity_curve : []
      const normalizedEquityCurve = Array.isArray(result.equityCurve)
        ? result.equityCurve
        : rawEquityCurve.map((entry) => Number(entry?.value || 0))
      const normalizedTimestamps = Array.isArray(result.timestamps)
        ? result.timestamps
        : rawEquityCurve.map((entry) => String(entry?.date || ''))
      const normalizedReturns = Array.isArray(result.returns)
        ? result.returns
        : buildReturnsFromEquityCurve(normalizedEquityCurve)

      const rawSymbol = String(raw.symbol || '')
      const linkedStrategyId = raw.strategyId || raw.strategyType || selectedStrategy.value?.id
      const normalizedTrades = extractTradesFromResult(result as unknown as Record<string, unknown>)
      const normalizedBenchmarkReturns = Array.isArray(raw.benchmark_returns)
        ? raw.benchmark_returns
        : Array.isArray(rawSummary.benchmark_returns)
          ? (rawSummary.benchmark_returns as number[])
          : []
      const normalizedMeta =
        raw.meta && typeof raw.meta === 'object' ? (raw.meta as Record<string, unknown>) : undefined
      const rawKline = Array.isArray(raw.kline)
        ? raw.kline
        : Array.isArray(rawSummary.kline)
          ? (rawSummary.kline as Array<Record<string, unknown>>)
          : []
      const mergedMeta = rawKline.length
        ? { ...(normalizedMeta || {}), kline: rawKline }
        : normalizedMeta

      const normalizedResult = {
        ...result,
        strategyName: selectedStrategy.value?.name || result.strategyName,
        strategyType: result.strategyType || linkedStrategyId || selectedStrategyId.value,
        assetType: (result.assetType || activeAsset.value) as AssetType,
        stockCode: result.stockCode || rawSymbol || '-',
        stockName: result.stockName || result.stockCode || rawSymbol || '-',
        startDate:
          result.startDate || String(backtestConfigSnapshot.value?.params?.start_date || ''),
        endDate: result.endDate || String(backtestConfigSnapshot.value?.params?.end_date || ''),
        totalReturn: Number.isFinite(result.totalReturn)
          ? result.totalReturn
          : parseMetricNumber(rawSummary.total_return, true),
        annualReturn: Number.isFinite(result.annualReturn)
          ? result.annualReturn
          : parseMetricNumber(rawSummary.annual_return, true),
        maxDrawdown: Number.isFinite(result.maxDrawdown)
          ? result.maxDrawdown
          : parseMetricNumber(rawSummary.max_drawdown, true),
        sharpeRatio: Number.isFinite(result.sharpeRatio)
          ? result.sharpeRatio
          : parseMetricNumber(rawSummary.sharpe_ratio),
        winRate: Number.isFinite(result.winRate)
          ? result.winRate
          : parseMetricNumber(rawSummary.win_rate, true),
        profitLossRatio: Number.isFinite(result.profitLossRatio)
          ? result.profitLossRatio
          : parseMetricNumber(rawSummary.profit_loss_ratio),
        calmarRatio: Number.isFinite(result.calmarRatio) ? result.calmarRatio : 0,
        returns: normalizedReturns,
        equityCurve: normalizedEquityCurve,
        timestamps: normalizedTimestamps,
        trades: normalizedTrades,
        benchmarkSymbol:
          String(raw.benchmarkSymbol || rawSummary.benchmark_symbol || '').trim() || undefined,
        benchmarkReturns: normalizedBenchmarkReturns.map((item) => Number(item || 0)),
        relativeReturn: Number(raw.relative_return ?? rawSummary.relative_return ?? 0),
        meta: mergedMeta,
        summary: raw.summary && typeof raw.summary === 'object' ? raw.summary : undefined,
        alpha: Number(raw.alpha ?? 0),
        beta: Number(raw.beta ?? 0),
        sortinoRatio: Number(raw.sortinoRatio ?? 0),
        infoRatio: Number(raw.infoRatio ?? 0),
        volatility: Number(raw.volatility ?? 0),
        tailRatio: Number(raw.tailRatio ?? 0),
        omegaRatio: Number(raw.omegaRatio ?? 0),
        correlation: Number(raw.correlation ?? 0),
        stability: Number(raw.stability ?? 0)
      }

      const backtestId = backtestStore.addBacktestRecord({
        strategyId: linkedStrategyId,
        strategyVersion: raw.strategyVersion,
        strategyName: normalizedResult.strategyName,
        strategyType: normalizedResult.strategyType,
        strategyStatus: raw.strategyStatus,
        evaluationStatus: raw.evaluationStatus,
        evaluationSummary: raw.evaluationSummary,
        evaluationReasons: Array.isArray(raw.evaluationReasons) ? raw.evaluationReasons : undefined,
        assetType: normalizedResult.assetType,
        stockCode: normalizedResult.stockCode,
        stockName: normalizedResult.stockName,
        startDate: normalizedResult.startDate,
        endDate: normalizedResult.endDate,
        totalReturn: normalizedResult.totalReturn,
        annualReturn: normalizedResult.annualReturn,
        maxDrawdown: normalizedResult.maxDrawdown,
        sharpeRatio: normalizedResult.sharpeRatio,
        winRate: normalizedResult.winRate || 0,
        profitLossRatio: normalizedResult.profitLossRatio || 0,
        calmarRatio: normalizedResult.calmarRatio || 0,
        returns: normalizedResult.returns,
        equityCurve: normalizedResult.equityCurve,
        timestamps: normalizedResult.timestamps,
        note: result.note,
        trades: normalizedResult.trades as Trade[] | undefined,
        meta: normalizedResult.meta,
        summary: normalizedResult.summary,
        alpha: normalizedResult.alpha,
        beta: normalizedResult.beta,
        sortinoRatio: normalizedResult.sortinoRatio,
        infoRatio: normalizedResult.infoRatio,
        volatility: normalizedResult.volatility,
        benchmarkSymbol: normalizedResult.benchmarkSymbol,
        benchmarkReturns: normalizedResult.benchmarkReturns,
        relativeReturn: normalizedResult.relativeReturn,
        tailRatio: normalizedResult.tailRatio,
        omegaRatio: normalizedResult.omegaRatio,
        correlation: normalizedResult.correlation,
        stability: normalizedResult.stability
      })

      const persistedResult = {
        ...normalizedResult,
        id: backtestId,
        strategyId: linkedStrategyId,
        createdAt: new Date().toISOString()
      } as BacktestResult

      if (taskId) {
        backtestStore.updateBacktestTask(taskId, {
          status: 'success',
          progress: 100,
          completedAt: new Date().toISOString(),
          message: '回测结果已生成',
          strategyId: linkedStrategyId,
          strategyVersion: raw.strategyVersion,
          evaluationStatus: persistedResult.evaluationStatus
        })
      }

      sharedStore.setLastBacktestResult(persistedResult)
      sharedStore.setEvalDataFromBacktest(backtestId)

      const existingIndex = batchResultList.value.findIndex(
        (item) => item.stockCode === normalizedResult.stockCode
      )
      if (existingIndex >= 0) batchResultList.value.splice(existingIndex, 1, persistedResult)
      else batchResultList.value.push(persistedResult)

      tradeList.value = normalizedTrades

      const list = [...batchResultList.value]
      const avgReturn = list.reduce((sum, item) => sum + item.totalReturn, 0) / list.length
      const winRate = list.length
        ? (list.filter((item) => item.totalReturn > 0).length / list.length) * 100
        : 0
      const best = [...list].sort((a, b) => b.totalReturn - a.totalReturn)[0]
      const worst = [...list].sort((a, b) => a.totalReturn - b.totalReturn)[0]
      lastRunSummary.value = {
        mode: list.length > 1 ? '批量回测' : '单次回测',
        strategyName: normalizedResult.strategyName,
        count: list.length,
        avgReturn,
        winRate,
        bestSymbol: best?.stockCode || '-',
        worstSymbol: worst?.stockCode || '-'
      }

      // 加载高级绩效分析
      await loadAdvancedAnalysis(persistedResult as BacktestResult)

      ElMessage.success('回测完成，结果已填充至结果分析区')
      return { persistedResult }
    } catch (err) {
      console.error('[handleBacktestComplete] 结果处理异常:', err)
      ElMessage.error('回测结果处理失败，请查看控制台')
      throw err
    }
  }

  const handleBacktestCompleteCompat = (result: unknown) => {
    return handleBacktestComplete(result as BacktestResult)
  }

  const focusResult = (row: BacktestResult) => {
    const record = backtestStore.getBacktestRecord(row.id) || row
    sharedStore.setLastBacktestResult(record)
    tradeList.value = extractTradesFromResult(record as unknown as Record<string, unknown>)
    dsStore.setActiveAsset(record.assetType as AssetType)
    if (record.strategyType) {
      strategyStore.setSelectedResearchStrategy(record.strategyType)
    }
    sharedStore.updateSharedBacktestParams({
      startDate: record.startDate,
      endDate: record.endDate,
      benchmarkSymbol: record.benchmarkSymbol || ''
    })
    if (record.id) {
      sharedStore.setEvalDataFromBacktest(record.id)
    }
  }

  const handleCancelTask = async (
    backtestConfigRef: { cancelActiveBacktest?: () => Promise<boolean> } | null
  ) => {
    const task = backtestStore.sortedBacktestTasks[0]
    if (!task) return
    try {
      const cancelled = await backtestConfigRef?.cancelActiveBacktest?.()
      if (cancelled) {
        backtestStore.updateBacktestTask(task.id, {
          status: 'cancelled',
          progress: task.progress >= 100 ? task.progress : Math.max(task.progress || 0, 100),
          message: '用户主动取消',
          completedAt: new Date().toISOString(),
          errorMessage: ''
        })
        ElMessage.success('已发送取消请求')
        return
      }
      ElMessage.warning('当前没有可取消的运行中任务')
    } catch (err) {
      console.error('[handleCancelTask] 取消回测失败:', err)
      ElMessage.error('取消请求失败，请稍后重试')
    }
  }

  const handleBacktestConfigChange = (payload: {
    params: Record<string, string | number | boolean>
    selectedSymbols: string[]
    dataSource: string
    strategyId: string
  }) => {
    const normalizedParams = { ...payload.params }
    const shouldInjectSize =
      activeAsset.value === 'stock' &&
      (!Number(normalizedParams.size) || Number(normalizedParams.size) <= 0)
    if (shouldInjectSize) {
      const refPrice =
        Number(latestBacktestResult.value?.meta?.last_price) ||
        Number(latestBacktestResult.value?.meta?.close_price) ||
        Number(latestBacktestResult.value?.meta?.latest_price) ||
        Number(latestBacktestResult.value?.meta?.lastClose) ||
        0
      const size = normalizeOrderSize(refPrice)
      if (size > 0) {
        normalizedParams.size = size
      }
    }
    backtestConfigSnapshot.value = {
      params: normalizedParams,
      selectedSymbols: [...payload.selectedSymbols],
      dataSource: payload.dataSource,
      strategyId: payload.strategyId
    }
  }

  // 路由跳转
  const openFactorWorkspace = () => {
    const record = latestBacktestResult.value
    if (!record) return
    if (record.strategyId) strategyStore.setSelectedResearchStrategy(record.strategyId)
    if (record.id) sharedStore.setEvalDataFromBacktest(record.id)
    router.push({
      path: '/quant-analysis/factor',
      query: {
        from: 'backtest',
        symbol: record.stockCode,
        assetType: record.assetType,
        strategyId: record.strategyId || ''
      }
    })
  }

  const goToPaperTrade = () => {
    if (!canAccessTrading()) {
      ElMessage.warning(QUANT_TRADING_DENIED_MSG)
      return
    }
    const record = latestBacktestResult.value
    router.push({
      path: '/quant-analysis/trading',
      query: record
        ? {
            tab: 'paper',
            from: 'backtest',
            backtestId: record.id,
            strategyId: record.strategyId || ''
          }
        : { tab: 'paper' }
    })
  }

  return {
    // 状态
    selectedStrategy,
    selectedStrategyId,
    batchResultList,
    tradeList,
    backtestConfigSnapshot,
    lastRunSummary,
    capacityAnalysis,
    roundTripAnalysis,
    attributionAnalysis,
    latestTask,
    sortedBacktestHistory,
    latestBacktestResult,
    hasEvalData,
    hasAnyResult,
    latestTaskPanel,
    latestMeta,
    latestResolvedDataSource,
    latestFailureReason,
    latestFailureHint,
    latestTaskStatusTone,
    latestTaskStatusText,
    latestTaskFailureList,
    // 工具
    resolveDataSourceLabel,
    normalizeOrderSize,
    normalizeBacktraderResult,
    // 处理函数
    handleBacktestComplete,
    handleBacktestCompleteCompat,
    handleBacktestConfigChange,
    focusResult,
    handleCancelTask,
    openFactorWorkspace,
    goToPaperTrade
  }
}
