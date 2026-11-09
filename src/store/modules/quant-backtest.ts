// 审计#9批次8: 类型错误已修复
/**
 * 回测子 Store — 管理回测历史、回测任务、回测记录 CRUD、导出
 *
 * 从 quant-analysis.ts 拆分而来（P1-3）
 * 循环依赖修复：移除 _broadcast / setBroadcastFn，改用 QuantEventBus 通信
 */
import { defineStore } from 'pinia'
import { ElMessage } from 'element-plus'
import { computed, ref } from 'vue'
import { useQuantBacktestRepository } from '@/repositories/quant-backtest'
import { safeRandomId } from '@/utils/id'
import type {
  BacktestResult,
  BacktestTaskRecord,
  UnifiedBacktestRecord
} from '@/types/quant-analysis'
import { quantEventBus } from './quant-event-bus'

const MAX_BACKTEST_HISTORY = 20

export const useQuantBacktestStore = defineStore(
  'quantBacktest',
  () => {
    const repo = useQuantBacktestRepository()
    const backtestHistory = ref<BacktestResult[]>([])
    const backtestTasks = ref<BacktestTaskRecord[]>([])
    /** 最近一次回测结果后端保存失败的原因；空串表示无错误（ADR-042：降级必须可见） */
    const syncError = ref<string>('')

    const sortedBacktestHistory = computed(() =>
      [...backtestHistory.value].sort(
        (a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
      )
    )
    const sortedBacktestTasks = computed(() =>
      [...backtestTasks.value].sort(
        (a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime()
      )
    )

    // ── 评分 ──────────────────────────────────────────────────────────────────

    const NORMALIZED_MAX_ANNUAL_RETURN = 0.3
    const NORMALIZED_MAX_SHARPE = 3.0
    const NORMALIZED_MAX_WINRATE = 0.7
    const NORMALIZED_MAX_DRAWDOWN = 0.15

    const evaluateBacktestResult = (
      record: Pick<
        BacktestResult,
        'annualReturn' | 'maxDrawdown' | 'sharpeRatio' | 'winRate' | 'trades'
      >
    ) => {
      const reasons: string[] = []
      if ((record.annualReturn || 0) <= 0) reasons.push('年化收益率未超过 0')
      if ((record.maxDrawdown || 0) >= 0.25) reasons.push('最大回撤超过 25%')
      if ((record.sharpeRatio || 0) <= 0.5) reasons.push('夏普比率未达到 0.5')
      if ((record.winRate || 0) <= 0.45) reasons.push('胜率低于 45%')
      if ((record.trades?.length || 0) < 3) reasons.push('交易样本不足 3 笔')

      const annualScore =
        Math.min(1, Math.max(0, (record.annualReturn || 0) / NORMALIZED_MAX_ANNUAL_RETURN)) * 30
      const sharpeScore =
        Math.min(1, Math.max(0, (record.sharpeRatio || 0) / NORMALIZED_MAX_SHARPE)) * 30
      const winRateScore =
        Math.min(1, Math.max(0, ((record.winRate || 0) - 0.3) / (NORMALIZED_MAX_WINRATE - 0.3))) *
        20
      const drawdownScore =
        Math.max(
          0,
          Math.min(
            1,
            (NORMALIZED_MAX_DRAWDOWN - (record.maxDrawdown || 0)) / NORMALIZED_MAX_DRAWDOWN
          )
        ) * 20
      const score =
        (record.annualReturn || 0) < 0
          ? Math.max(0, drawdownScore - 10)
          : Math.min(100, Math.round(annualScore + sharpeScore + winRateScore + drawdownScore))

      return {
        status: reasons.length ? ('fail' as const) : ('pass' as const),
        reasons,
        summary: reasons.length
          ? `未通过：${reasons.join('；')}`
          : '通过：收益、回撤、夏普与样本门槛均满足要求',
        score
      }
    }

    // ── 回测记录转换 ──────────────────────────────────────────────────────────

    const toBacktestRecord = (
      record: Omit<UnifiedBacktestRecord, 'id' | 'createdAt'>
    ): Omit<BacktestResult, 'id' | 'createdAt'> => ({
      strategyId: record.strategyId,
      strategyName: record.strategyName,
      strategyType: record.strategyType,
      assetType: record.assetType,
      stockCode: record.stockCode,
      stockName: record.stockName,
      startDate: record.startDate,
      endDate: record.endDate,
      totalReturn: record.metrics.totalReturn,
      annualReturn: record.metrics.annualReturn,
      maxDrawdown: record.metrics.maxDrawdown,
      sharpeRatio: record.metrics.sharpeRatio,
      winRate: record.metrics.winRate,
      profitLossRatio: record.metrics.profitLossRatio,
      calmarRatio: record.metrics.calmarRatio,
      returns: record.returns,
      equityCurve: record.equityCurve,
      timestamps: record.timestamps,
      note: record.note,
      trades: record.trades,
      summary: {
        period: record.period,
        initialCapital: record.initialCapital,
        commission: record.commission,
        riskMetrics: record.riskMetrics,
        dailyReturns: record.dailyReturns
      },
      alpha: record.metrics.alpha,
      beta: record.metrics.beta,
      infoRatio: record.metrics.infoRatio,
      volatility: record.metrics.volatility,
      tailRatio: record.riskMetrics.tailRatio,
      omegaRatio: record.riskMetrics.omegaRatio,
      correlation: record.riskMetrics.correlation,
      stability: record.riskMetrics.stability
    })

    // ── 回测记录 CRUD ─────────────────────────────────────────────────────────

    const addBacktestRecord = (record: Omit<BacktestResult, 'id' | 'createdAt'>) => {
      const evaluation = evaluateBacktestResult(record)
      const newRecord: BacktestResult = {
        ...record,
        id: safeRandomId('bt'),
        createdAt: new Date().toISOString(),
        evaluationStatus: record.evaluationStatus || evaluation.status,
        evaluationSummary: record.evaluationSummary || evaluation.summary,
        evaluationReasons: record.evaluationReasons || evaluation.reasons,
        strategyStatus:
          record.strategyStatus ||
          // ⚠️ 2026-11-02：状态词汇统一到后端 9 态（pass/fail），
          // 原先用的 backtest_passed / backtest_failed 是前端自造词。
          (evaluation.status === 'pass' ? 'pass' : 'fail')
      }
      backtestHistory.value = [newRecord, ...backtestHistory.value].slice(0, MAX_BACKTEST_HISTORY)
      syncBacktestRecordToBackend(newRecord)

      if (newRecord.strategyId) {
        quantEventBus.emit('backtestLifecycleUpdated', {
          strategyId: newRecord.strategyId,
          status: newRecord.strategyStatus,
          latestBacktestId: newRecord.id,
          latestBacktestScore: evaluation.score,
          latestEvaluation: newRecord.evaluationStatus,
          passReason:
            newRecord.evaluationStatus === 'pass' ? newRecord.evaluationSummary : undefined,
          failReason:
            newRecord.evaluationStatus === 'fail' ? newRecord.evaluationSummary : undefined
        })
      }

      // 通过事件总线通知新增记录（替代原 _broadcast）
      quantEventBus.emit('backtestRecordAdded', newRecord)
      return newRecord.id
    }

    const addUnifiedBacktestRecord = (
      record: Omit<UnifiedBacktestRecord, 'id' | 'createdAt'>
    ): string => {
      return addBacktestRecord(toBacktestRecord(record))
    }

    const deleteBacktestRecord = async (id: string) => {
      backtestHistory.value = backtestHistory.value.filter((record) => record.id !== id)
      try {
        await repo.deleteBacktestRecord(id)
      } catch (_error: unknown) {
        // 静默降级：本地删除成功即可
      }
    }

    const getBacktestRecord = (id: string) =>
      backtestHistory.value.find((record) => record.id === id)

    const clearBacktestHistory = async () => {
      const historyIds = backtestHistory.value.map((record) => record.id)
      backtestHistory.value = []
      await Promise.allSettled(historyIds.map((id) => repo.deleteBacktestRecord(id)))
    }

    const loadBacktestHistory = async () => {
      try {
        const remoteList = await repo.getBacktestHistory({ limit: 200, offset: 0 })
        backtestHistory.value = remoteList.slice(0, MAX_BACKTEST_HISTORY)
        return remoteList
      } catch (_error: unknown) {
        return backtestHistory.value
      }
    }

    // ── 后端同步 ──────────────────────────────────────────────────────────────

    const syncBacktestRecordToBackend = async (record: BacktestResult) => {
      try {
        syncError.value = ''
        await repo.saveBacktestRecord({
          id: record.id,
          strategyId: record.strategyId,
          strategyName: record.strategyName,
          strategyType: record.strategyType,
          assetType: record.assetType,
          stockCode: record.stockCode,
          stockName: record.stockName,
          startDate: record.startDate,
          endDate: record.endDate,
          totalReturn: record.totalReturn,
          annualReturn: record.annualReturn,
          maxDrawdown: record.maxDrawdown,
          sharpeRatio: record.sharpeRatio,
          winRate: record.winRate,
          profitLossRatio: record.profitLossRatio,
          calmarRatio: record.calmarRatio,
          returns: record.returns || [],
          equityCurve: record.equityCurve || [],
          timestamps: record.timestamps || [],
          trades: Array.isArray(record.trades) ? record.trades : [],
          summary: record.summary,
          alpha: record.alpha,
          beta: record.beta,
          volatility: record.volatility,
          benchmarkSymbol: record.benchmarkSymbol,
          benchmarkReturns: record.benchmarkReturns,
          relativeReturn: record.relativeReturn,
          note: record.note
        })
      } catch (error: unknown) {
        // ADR-042：降级必须可见。此前静默吞异常，用户会误以为结果已入库，
        // 而 backtest_history 实际保持 0 行（ADR-052 审计修正要求先修这里）。
        const message = error instanceof Error ? error.message : String(error)
        syncError.value = message
        console.error('[quant-backtest] 回测结果保存失败:', message)
        ElMessage.error('回测结果保存失败，请稍后重试；本次结果暂存在本地')
      }
    }

    // ── 回测任务 CRUD ─────────────────────────────────────────────────────────

    const createBacktestTask = (
      payload: Omit<BacktestTaskRecord, 'id' | 'createdAt' | 'updatedAt'>
    ) => {
      const task: BacktestTaskRecord = {
        ...payload,
        id: safeRandomId('task'),
        createdAt: new Date().toISOString(),
        updatedAt: new Date().toISOString()
      }
      backtestTasks.value = [task, ...backtestTasks.value].slice(0, MAX_BACKTEST_HISTORY)
      quantEventBus.emit('backtestLifecycleUpdated', {
        strategyId: payload.strategyId,
        status: 'backtesting'
      })
      return task.id
    }

    const updateBacktestTask = (id: string, updates: Partial<BacktestTaskRecord>) => {
      const index = backtestTasks.value.findIndex((task) => task.id === id)
      if (index === -1) return
      backtestTasks.value[index] = {
        ...backtestTasks.value[index],
        ...updates,
        updatedAt: new Date().toISOString()
      }
    }

    const cancelBacktestTask = (id: string) => {
      updateBacktestTask(id, {
        status: 'cancelled',
        message: '用户主动取消',
        completedAt: new Date().toISOString()
      })
    }

    // ── 导出 ──────────────────────────────────────────────────────────────────

    const exportBacktestHistory = (format: 'csv' | 'json' = 'csv') => {
      const records = sortedBacktestHistory.value
      if (records.length === 0) return null

      if (format === 'json') {
        return JSON.stringify(records, null, 2)
      }

      const headers = [
        '策略',
        '策略类型',
        '资产类型',
        '股票代码',
        '股票名称',
        '开始日期',
        '结束日期',
        '总收益率',
        '年化收益率',
        '最大回撤',
        '夏普比率',
        '胜率',
        '盈亏比',
        '卡玛比率',
        '创建时间',
        '备注'
      ]
      const rows = records.map((record) => [
        record.strategyName,
        record.strategyType,
        record.assetType,
        record.stockCode,
        record.stockName,
        record.startDate,
        record.endDate,
        `${(record.totalReturn * 100).toFixed(2)}%`,
        `${(record.annualReturn * 100).toFixed(2)}%`,
        `${(record.maxDrawdown * 100).toFixed(2)}%`,
        record.sharpeRatio.toFixed(2),
        `${(record.winRate * 100).toFixed(2)}%`,
        record.profitLossRatio.toFixed(2),
        record.calmarRatio.toFixed(2),
        record.createdAt,
        record.note || ''
      ])

      return [headers, ...rows]
        .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(','))
        .join('\n')
    }

    // ── 事件总线订阅 ──────────────────────────────────────────────────────────

    // 响应 Shared 的评估数据请求：查找回测记录并通过事件返回 EvalData
    const _onEvalDataRequested = ({ backtestId }: { backtestId: string }) => {
      const record = getBacktestRecord(backtestId)
      if (record) {
        quantEventBus.emit('evalDataSettled', {
          source: 'backtest',
          backtestId,
          returns: record.returns,
          timestamps: record.timestamps,
          benchmarkReturns: record.benchmarkReturns
        })
      }
    }
    quantEventBus.on('evalDataRequested', _onEvalDataRequested)

    // 处理远端 Tab 发来的回测记录
    const _onRemoteBacktestRecordAdded = (payload: Omit<BacktestResult, 'id' | 'createdAt'>) => {
      addBacktestRecord(payload)
    }
    quantEventBus.on('remoteBacktestRecordAdded', _onRemoteBacktestRecordAdded)

    // ── 清理 ──────────────────────────────────────────────────────────────────
    const _cleanup = () => {
      quantEventBus.off('evalDataRequested', _onEvalDataRequested)
      quantEventBus.off('remoteBacktestRecordAdded', _onRemoteBacktestRecordAdded)
    }

    return {
      backtestHistory,
      backtestTasks,
      syncError,
      sortedBacktestHistory,
      sortedBacktestTasks,
      evaluateBacktestResult,
      toBacktestRecord,
      addBacktestRecord,
      addUnifiedBacktestRecord,
      deleteBacktestRecord,
      getBacktestRecord,
      clearBacktestHistory,
      loadBacktestHistory,
      createBacktestTask,
      updateBacktestTask,
      cancelBacktestTask,
      exportBacktestHistory,
      _cleanup
    }
  },
  {
    persist: {
      pick: ['backtestHistory', 'backtestTasks']
    }
  }
)
