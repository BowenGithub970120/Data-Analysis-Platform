// ── useBacktestConfigActions.ts ────────────────────────────────────────────────
// 动作层：API 调用、事件处理、Run
// 依赖：useBacktestConfigState、useBacktestConfigFormatters
// =============================================================================

import type { useBacktestConfigState } from './useBacktestConfigState'
import { watch } from 'vue'
import { ElMessage } from '@/utils/element'
import type { UploadFile } from '@/utils/element'
import {
  backtraderApi,
  type BacktestResult,
  type BacktestStreamEvent
} from '@/api/quant/backtrader'
import type { AssetType } from '@/types/quant-analysis'
import type { ResearchStrategy, StrategyParameterField } from '@/strategies'
import { checkStrategyContent } from '@/strategies/lifecycle'
import { useBacktestConfigFormatters } from './'

export type { BacktestResult, BacktestStreamEvent }

export function useBacktestConfigActions(
  state: ReturnType<typeof useBacktestConfigState>,
  emitBacktestComplete?: (result: BacktestResult) => void
) {
  const {
    strategyStore,
    backtestStore,
    sharedStore,
    params,
    selectedSymbols,
    recentSymbols,
    uploadedCsv,
    uploadedSpecialData,
    loading,
    streamState,
    activeStreamController,
    selectedStrategy,
    localDataSource,
    invalidSymbols,
    xtquantConnected,
    selectedStrategyProviderReady,
    selectedStrategyDataProfileLabel,
    specialDataReady,
    specialDataStatusText,
    isBatchMode,
    resetStreamState,
    releaseStreamController,
    updateStreamState,
    applyStrategyParams
  } = state

  const { validateStrategyCode } = useBacktestConfigFormatters()

  // ── Internal helpers ───────────────────────────────────────────────────────
  function buildStrategyCodePayload() {
    return selectedStrategy.value?.code || ''
  }

  function emitCompletedResult(
    result: BacktestResult,
    _taskId: string,
    _symbol?: string,
    _summary?: Record<string, unknown>
  ) {
    if (!result) {
      console.error('[BacktestConfig] emitCompletedResult 收到 null 结果')
      ElMessage.error('回测结果为空，请检查后端日志')
      return
    }
    // 通过回调通知父组件（backtest-hub）处理回测结果
    if (emitBacktestComplete) emitBacktestComplete(result)
    else console.error('[emitCompletedResult] emitBacktestComplete is undefined!')
  }

  function updateTaskFromStream(taskId: string, event: Partial<BacktestStreamEvent>) {
    const updates: Record<string, unknown> = {}
    if (event.progress != null) updates.progress = event.progress
    if (event.step) updates.step = event.step
    if (event.message) updates.message = event.message
    if (event.done) {
      updates.status = 'success'
      updates.completedAt = new Date().toISOString()
    }
    if (event.error) updates.errorMessage = event.message || '回测失败'
    if (event.symbol) updates.currentSymbol = event.symbol
    if (event.index != null) updates.currentIndex = event.index
    if (event.total != null) updates.totalSymbols = event.total
    if (Object.keys(updates).length) backtestStore.updateBacktestTask(taskId, updates)
  }

  function syncTaskIdFromStream(taskId: string, _event: BacktestStreamEvent) {
    return taskId
  }

  // ── Handlers ──────────────────────────────────────────────────────────────
  async function handleImportText() {
    try {
      const text = await navigator.clipboard.readText()
      const incoming = text
        .split(/[\s,;，；\n\r\t]+/)
        .map((s) => s.trim())
        .filter(Boolean)
      if (!incoming.length) {
        ElMessage.warning('剪贴板中没有可导入的代码')
        return
      }
      selectedSymbols.value = [...selectedSymbols.value, ...incoming]
      const deduped = [...new Set(selectedSymbols.value)]
      selectedSymbols.value = deduped
      ElMessage.success(`已导入 ${incoming.length} 个代码`)
    } catch (error: unknown) {
      console.error('[useBacktestConfigActions->deduped] error:', error)
      ElMessage.warning('读取剪贴板失败，请检查浏览器权限')
    }
  }

  async function handleCsvSelect(uploadFile: UploadFile) {
    const rawFile = uploadFile.raw
    if (!rawFile) {
      ElMessage.warning('未获取到 CSV 文件，请重新选择')
      return
    }
    try {
      const data = await backtraderApi.uploadCsv(rawFile)
      uploadedCsv.value = data
      params.value.csv_path = data.path
      params.value.symbol = data.filename.replace(/\.csv$/i, '') || 'CSV_DATA'
      ElMessage.success(`CSV 上传成功，共 ${data.row_count} 行`)
    } catch (error: unknown) {
      uploadedCsv.value = null
      params.value.csv_path = undefined
      ElMessage.error(error instanceof Error ? error.message : 'CSV 上传失败')
    }
  }

  async function handleSpecialDataSelect(uploadFile: UploadFile) {
    const rawFile = uploadFile.raw
    if (!rawFile) {
      ElMessage.warning('未获取到特殊数据文件，请重新选择')
      return
    }
    try {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const data = (await backtraderApi.uploadCsv(rawFile)) as any
      uploadedSpecialData.value = data
      params.value.csv_path = data.path
      params.value.data_profile = selectedStrategy.value?.dataProfile || 'ohlcv'
      params.value.required_columns = Array.isArray(selectedStrategy.value?.requiredColumns)
        ? [...selectedStrategy.value.requiredColumns]
        : undefined
      const missing = (selectedStrategy.value?.requiredColumns || []).filter(
        (col) =>
          !(data.columns || []).map((c: string) => c.toLowerCase()).includes(col.toLowerCase())
      )
      if (missing.length) {
        ElMessage.warning(`上传成功，但仍缺少字段：${missing.join(' / ')}`)
        return
      }
      ElMessage.success(`特殊数据上传成功，共 ${data.row_count} 行`)
    } catch (error: unknown) {
      uploadedSpecialData.value = null
      params.value.csv_path = undefined
      ElMessage.error(error instanceof Error ? error.message : '特殊数据上传失败')
    }
  }

  function handleLibrarySelect(strategy: {
    id: string
    params?: unknown[]
    code?: string
    dataProfile?: string
    requiredColumns?: string[]
    status?: string
    name?: string
    version?: string
    assetScope?: string
    requiresSpecialData?: boolean
    runtimeType?: string
  }) {
    strategyStore.setSelectedResearchStrategy(strategy.id)
    // 应用策略参数的默认值
    const fields = Array.isArray(strategy?.params)
      ? (strategy.params as unknown as StrategyParameterField[])
      : []
    applyStrategyParams(fields, strategy as unknown as ResearchStrategy, {})
  }

  // ── Run ────────────────────────────────────────────────────────────────────
  function getCanRun(assetType?: string) {
    const hasData =
      params.value.data_source === 'csv'
        ? !!params.value.csv_path
        : selectedSymbols.value.length > 0
    const needsXtquant = params.value.data_source === 'xtquant'
    const xtquantReady = !needsXtquant || xtquantConnected.value
    const specialDataOk = !selectedStrategy.value?.requiresSpecialData || specialDataReady.value
    const assetCompatible =
      selectedStrategy.value?.assetScope === 'futures'
        ? assetType === 'futures'
        : selectedStrategy.value?.assetScope === 'bond' ||
            selectedStrategy.value?.assetScope === 'crypto'
          ? assetType === 'stock'
          : true
    return (
      hasData &&
      !!params.value.strategy &&
      !loading.value &&
      invalidSymbols.value.length === 0 &&
      xtquantReady &&
      specialDataOk &&
      assetCompatible
    )
  }

  async function confirmBatchRun(assetType?: string): Promise<boolean> {
    if (params.value.data_source === 'xtquant' && !xtquantConnected.value) {
      ElMessage.warning('xtquant 当前未连接，无法使用该数据源执行回测')
      return false
    }
    if (selectedStrategy.value?.assetScope === 'futures' && assetType !== 'futures') {
      ElMessage.warning('当前策略适用于期货语义，请切换到期货资产页后再执行')
      return false
    }
    if (selectedStrategy.value?.requiresSpecialData) {
      if (!specialDataReady.value) {
        ElMessage.warning(specialDataStatusText.value)
        return false
      }
      ElMessage.warning(
        selectedStrategyProviderReady.value
          ? `该策略依赖 ${selectedStrategyDataProfileLabel.value} 数据画像，将优先尝试真实 provider。`
          : `该策略依赖特殊扩展列数据，将使用已上传的 ${selectedStrategyDataProfileLabel.value} CSV 进行回测。`
      )
    }
    if (
      selectedStrategy.value?.runtimeType === 'demo_strategy' ||
      selectedStrategy.value?.runtimeType === 'signal_adapter'
    ) {
      ElMessage.info('当前策略属于示例/演示策略，结果更适合用于功能验证')
    }
    if (!isBatchMode.value) return true
    ElMessage.info(`即将执行 ${selectedSymbols.value.length} 个标的的批量回测`)
    return true
  }

  function cancelActiveBacktest() {
    releaseStreamController(true)
    streamState.value = {
      ...streamState.value,
      active: false,
      done: true,
      error: false,
      message: '用户取消'
    }
    loading.value = false
  }

  async function runBatchBacktestViaApi(taskId: string, symbols: string[], assetType?: string) {
    const basePayload = {
      ...params.value,
      asset_type: assetType || 'stock',
      strategy_code: buildStrategyCodePayload(),
      data_profile: selectedStrategy.value?.dataProfile || params.value.data_profile,
      required_columns: Array.isArray(selectedStrategy.value?.requiredColumns)
        ? [...selectedStrategy.value.requiredColumns]
        : params.value.required_columns
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } as any

    streamState.value = {
      active: true,
      progress: 12,
      step: 'batch-prepare',
      message: `正在提交 ${symbols.length} 个标的的批量回测`,
      done: false,
      error: false
    }
    backtestStore.updateBacktestTask(taskId, {
      status: 'running',
      progress: 12,
      step: 'batch-prepare',
      message: streamState.value.message,
      currentIndex: 0,
      totalSymbols: symbols.length,
      currentSymbol: symbols[0]
    })

    const response = await backtraderApi.batchRunBacktest({
      symbol_list: symbols,
      base_request: basePayload
    })
    const items = Array.isArray(response.items) ? response.items : []
    const failures = Array.isArray(response.failures) ? response.failures : []

    if (!items.length && failures.length)
      throw new Error(failures.map((item) => `${item.symbol}: ${item.error}`).join('；'))

    items.forEach(
      (
        item: { symbol: string; result: BacktestResult; summary?: Record<string, unknown> },
        index: number
      ) => {
        streamState.value = {
          active: true,
          progress: Math.min(95, Math.round(((index + 1) / Math.max(items.length, 1)) * 100)),
          step: 'batch-result',
          message: `已整理 ${index + 1}/${items.length} 个结果`,
          done: false,
          error: false
        }
        backtestStore.updateBacktestTask(taskId, {
          status: 'running',
          progress: streamState.value.progress,
          step: 'batch-result',
          message: streamState.value.message,
          currentIndex: index + 1,
          totalSymbols: symbols.length,
          currentSymbol: item.symbol
        })
        emitCompletedResult(item.result, taskId, item.symbol, item.summary)
      }
    )

    const hasFailure = failures.length > 0
    streamState.value = {
      active: false,
      progress: 100,
      step: hasFailure ? 'partial-failed' : 'batch-done',
      message: hasFailure
        ? `完成 ${items.length}/${symbols.length} 个标的，失败 ${failures.length} 个`
        : `批量回测完成，共 ${items.length} 个标的`,
      done: true,
      error: hasFailure
    }
    backtestStore.updateBacktestTask(taskId, {
      status: hasFailure ? 'failed' : 'success',
      progress: 100,
      step: streamState.value.step,
      message: streamState.value.message,
      currentIndex: symbols.length,
      totalSymbols: symbols.length,
      currentSymbol: response.best_symbol || symbols[0],
      completedAt: new Date().toISOString(),
      errorMessage: hasFailure
        ? failures
            .map((item: Record<string, unknown>) => `${item.symbol}: ${item.error}`)
            .join('；')
        : undefined
    })
    if (hasFailure) ElMessage.warning(streamState.value.message)
    else ElMessage.success(`批量回测完成，共 ${items.length} 个代码`)
  }

  async function runBacktest(_asset?: AssetType | string) {
    const assetType = typeof _asset === 'string' ? _asset : undefined
    // ⚠️ 2026-11-02：闸门判据从「状态词」改为「内容完备性」。
    // 原先依赖前端自造状态词 `ready_for_backtest` / `draft` 来区分
    // 「内容齐备可回测」与「内容不全」，但状态词汇已统一到后端 9 态
    // （后端状态机无 `ready_for_backtest`），继续用它会导致：
    //   - DB 里 121 条 status='ready_for_backtest' 的预置库策略
    //     归一后全变 'draft' → 被误判为草稿而**全部无法发起回测**；
    //   - 与生命周期推进语义混淆（draft 也可能是刚建好、只差一次回测的策略）。
    // 内容完备性改为从名称/说明/代码/参数本身推导，与生命周期正交。
    const content = checkStrategyContent(selectedStrategy.value)
    const contentReady = content.hasSummary && content.hasCode && content.hasParams
    if (!contentReady) {
      const missing: string[] = []
      if (!content.hasSummary) missing.push('说明')
      if (!content.hasCode) missing.push('代码')
      if (!content.hasParams) missing.push('参数')
      ElMessage.warning(`当前策略缺少${missing.join('、')}，请先补全并保存后再发起回测`)
      return
    }
    const codeError = validateStrategyCode(selectedStrategy.value?.code || '')
    if (codeError) {
      ElMessage.warning({ message: codeError, duration: 6000 })
      return
    }

    let taskId = backtestStore.createBacktestTask({
      strategyId: String(params.value.strategy || ''),
      strategyName: selectedStrategy.value?.name || String(params.value.strategy || ''),
      strategyVersion: selectedStrategy.value?.version,
      assetType: (assetType || 'stock') as AssetType,
      symbols:
        params.value.data_source === 'csv'
          ? [String(params.value.symbol || '')]
          : [...selectedSymbols.value],
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      dataSource: params.value.data_source as any,
      status: 'queued',
      progress: 0,
      message: '任务已创建，等待执行'
    })
    loading.value = true
    resetStreamState()

    try {
      if (!params.value.strategy) {
        ElMessage.warning('请先在上方选择引用策略')
        return
      }
      await confirmBatchRun(assetType)

      const handleStreamEvent = (event: BacktestStreamEvent) => {
        taskId = syncTaskIdFromStream(taskId, event)
        updateStreamState(event)
        updateTaskFromStream(taskId, event)
      }

      if (params.value.data_source === 'csv') {
        const payload = {
          ...params.value,
          asset_type: assetType,
          strategy_code: buildStrategyCodePayload(),
          data_profile: selectedStrategy.value?.dataProfile || params.value.data_profile,
          required_columns: Array.isArray(selectedStrategy.value?.requiredColumns)
            ? [...selectedStrategy.value.requiredColumns]
            : params.value.required_columns
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        } as any
        try {
          const controller = await backtraderApi.runBacktestStream(payload, {
            onMessage: handleStreamEvent,
            onResult: (result) => emitCompletedResult(result, taskId, params.value.symbol),
            onDone: releaseStreamController
          })
          activeStreamController.value = controller
          // 等待流完成（正常结束或出错）
          await controller.settled
        } catch (streamError: unknown) {
          releaseStreamController()
          const streamMsg = streamError instanceof Error ? streamError.message : '未知错误'
          if (streamMsg === '回测任务已取消' || streamMsg === 'cancel')
            throw new Error('回测任务已取消')
          updateTaskFromStream(taskId, {
            type: 'fallback',
            step: 'fallback',
            message: `流式回测不可用，已切换普通回测：${streamMsg}`,
            progress: Math.max(streamState.value.progress, 30),
            done: false,
            symbol: String(params.value.symbol || ''),
            index: 1,
            total: 1
          })
          const data = await backtraderApi.runBacktest(payload)
          emitCompletedResult(data, taskId, params.value.symbol)
        }
        streamState.value = { ...streamState.value, active: false, progress: 100, done: true }
        backtestStore.updateBacktestTask(taskId, {
          status: 'success',
          progress: 100,
          completedAt: new Date().toISOString(),
          message: '结果已生成',
          currentSymbol: String(params.value.symbol || ''),
          currentIndex: 1,
          totalSymbols: 1
        })
        return
      }

      const symbols = [...selectedSymbols.value]
      if (isBatchMode.value) {
        await runBatchBacktestViaApi(taskId, symbols, assetType)
        return
      }

      const failures: Array<{ symbol: string; message: string }> = []
      for (let index = 0; index < symbols.length; index += 1) {
        const symbol = symbols[index]
        const payload = {
          ...params.value,
          symbol,
          asset_type: assetType,
          strategy_code: buildStrategyCodePayload(),
          csv_path:
            selectedStrategy.value?.requiresSpecialData && !selectedStrategyProviderReady.value
              ? uploadedSpecialData.value?.path
              : params.value.csv_path,
          data_profile: selectedStrategy.value?.dataProfile || params.value.data_profile,
          required_columns: Array.isArray(selectedStrategy.value?.requiredColumns)
            ? [...selectedStrategy.value.requiredColumns]
            : params.value.required_columns
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        } as any

        streamState.value = {
          active: true,
          progress: Math.round((index / symbols.length) * 100),
          step: `处理 ${symbol}`,
          message: `批量任务 ${index + 1}/${symbols.length}`,
          done: false,
          error: false
        }
        backtestStore.updateBacktestTask(taskId, {
          status: 'running',
          progress: streamState.value.progress,
          step: `处理 ${symbol}`,
          message: streamState.value.message,
          currentSymbol: symbol,
          currentIndex: index + 1,
          totalSymbols: symbols.length
        })

        try {
          const controller = await backtraderApi.runBacktestStream(payload, {
            onMessage: (event) => {
              handleStreamEvent({
                ...event,
                symbol: event.symbol || symbol,
                index: event.index || index + 1,
                total: event.total || symbols.length
              })
              if (!event.done && symbols.length > 1 && typeof event.progress === 'number') {
                streamState.value.progress = Math.min(
                  99,
                  Math.round(((index + event.progress / 100) / symbols.length) * 100)
                )
                backtestStore.updateBacktestTask(taskId, {
                  progress: streamState.value.progress,
                  currentSymbol: symbol,
                  currentIndex: index + 1,
                  totalSymbols: symbols.length
                })
              }
            },
            onResult: (result) => emitCompletedResult(result, taskId, symbol),
            onDone: releaseStreamController
          })
          activeStreamController.value = controller
          // 等待流完成（正常结束或出错）
          await controller.settled
        } catch (streamError: unknown) {
          releaseStreamController()
          const streamMsg = streamError instanceof Error ? streamError.message : '未知错误'
          if (streamMsg === '回测任务已取消' || streamMsg === 'cancel')
            throw new Error('回测任务已取消')
          try {
            updateTaskFromStream(taskId, {
              type: 'fallback',
              step: 'fallback',
              message: `${symbol} 流式回测失败，已切换普通回测：${streamMsg}`,
              progress: streamState.value.progress,
              done: false,
              symbol,
              index: index + 1,
              total: symbols.length
            })
            const data = await backtraderApi.runBacktest(payload)
            emitCompletedResult(data, taskId, symbol)
          } catch (fallbackError: unknown) {
            const fallbackMsg =
              fallbackError instanceof Error
                ? fallbackError.message
                : streamError instanceof Error
                  ? streamError.message
                  : '回测失败'
            failures.push({ symbol, message: fallbackMsg })
            backtestStore.updateBacktestTask(taskId, {
              status: 'running',
              progress: Math.round(((index + 1) / symbols.length) * 100),
              step: 'partial-failed',
              message: `${symbol} 回测失败，继续执行其余标的`,
              currentSymbol: symbol,
              currentIndex: index + 1,
              totalSymbols: symbols.length,
              errorMessage: failures.map((item) => `${item.symbol}: ${item.message}`).join(' | ')
            })
          }
        }
      }

      const hasFailure = failures.length > 0
      streamState.value = {
        ...streamState.value,
        active: false,
        progress: 100,
        done: true,
        error: hasFailure,
        step: hasFailure ? '部分完成' : isBatchMode.value ? '批量回测完成' : '回测完成',
        message: hasFailure
          ? `完成 ${symbols.length - failures.length}/${symbols.length} 个标的，失败 ${failures.length} 个`
          : isBatchMode.value
            ? `已完成 ${symbols.length} 个标的`
            : '结果已返回'
      }
      backtestStore.updateBacktestTask(taskId, {
        status: hasFailure ? 'failed' : 'success',
        progress: 100,
        completedAt: new Date().toISOString(),
        message: streamState.value.message,
        currentIndex: symbols.length,
        totalSymbols: symbols.length,
        errorMessage: hasFailure
          ? failures.map((item) => `${item.symbol}: ${item.message}`).join('；')
          : undefined
      })
      if (hasFailure) ElMessage.warning(streamState.value.message)
      else
        ElMessage.success(
          isBatchMode.value ? `批量回测完成，共 ${symbols.length} 个代码` : '回测完成'
        )
    } catch (error: unknown) {
      const errMsg = error instanceof Error ? error.message : '回测请求失败'
      const isCancelled = errMsg === '回测任务已取消' || errMsg === 'cancel'
      backtestStore.updateBacktestTask(taskId, {
        status: isCancelled ? 'cancelled' : 'failed',
        progress: streamState.value.progress,
        completedAt: new Date().toISOString(),
        errorMessage: isCancelled ? undefined : errMsg,
        message: isCancelled ? '用户主动取消' : errMsg
      })
      if (!isCancelled && params.value.strategy)
        strategyStore.updateStrategyLifecycle(String(params.value.strategy), {
          status: 'fail',
          failReason: errMsg
        })
      streamState.value = {
        ...streamState.value,
        active: false,
        done: isCancelled,
        error: !isCancelled,
        message: isCancelled ? '回测任务已取消' : errMsg
      }
      if (!isCancelled) ElMessage.error(errMsg)
    } finally {
      releaseStreamController()
      loading.value = false
    }
  }

  // ── Watches ────────────────────────────────────────────────────────────────
  function setupWatchers() {
    watch(
      [params, selectedSymbols],
      () => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any
        const p = params.value as any
        sharedStore.updateSharedBacktestParams({
          startDate: String(params.value.start_date || ''),
          endDate: String(params.value.end_date || ''),
          initialCapital: Number(params.value.initial_capital || 0),
          commission: Number(params.value.commission || 0),
          commissionTemplate: p.commission_template,
          stampDuty: Number(params.value.stamp_duty || 0),
          minCommission: Number(params.value.min_commission || 0),
          futuresFeeMode: p.futures_fee_mode,
          futuresFeePerLot: Number(params.value.futures_fee_per_lot || 0),
          period: String(params.value.period || '1d'),
          benchmarkSymbol: String(params.value.benchmark_symbol || ''),
          referencePeriod: params.value.reference_period,
          marginRatio: p.margin_ratio,
          contractMultiplier: p.contract_multiplier,
          optionType: p.option_type,
          expiryDate: p.expiry_date,
          strikePrice: p.strike_price,
          riskFreeRate: p.risk_free_rate,
          slippageMode: params.value.slippage_mode,
          slippageValue: Number(params.value.slippage_value || 0),
          slipOpen: !!params.value.slip_open,
          slipMatch: !!params.value.slip_match,
          slipOut: !!params.value.slip_out,
          slipLimit: !!params.value.slip_limit,
          liquidityLimitMode: params.value.liquidity_limit_mode,
          liquidityLimitValue: Number(params.value.liquidity_limit_value || 0),
          liquidityMinmov: Number(params.value.liquidity_minmov || 0.01),
          executionMode: params.value.execution_mode
        })
      },
      { deep: true }
    )

    watch(
      selectedSymbols,
      (symbols) => {
        params.value.symbol = symbols[0] || ''
        if (symbols.length)
          recentSymbols.value = [...new Set([...symbols, ...recentSymbols.value])].slice(0, 8)
      },
      { immediate: true, deep: true }
    )

    watch(localDataSource, (source) => {
      if (source === 'csv') {
        uploadedSpecialData.value = null
        return
      }
      if (!selectedStrategy.value?.requiresSpecialData || selectedStrategyProviderReady.value) {
        uploadedSpecialData.value = null
        if (!uploadedCsv.value) params.value.csv_path = undefined
      }
    })
  }

  return {
    handleImportText,
    handleCsvSelect,
    handleSpecialDataSelect,
    handleLibrarySelect,
    confirmBatchRun,
    runBacktest,
    cancelActiveBacktest,
    getCanRun,
    setupWatchers
  }
}
