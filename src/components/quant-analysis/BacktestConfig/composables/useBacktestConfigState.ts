// ── useBacktestConfigState.ts ──────────────────────────────────────────────────
// State 层：所有 ref / computed / store 同步 watch
// 依赖：useQuantStrategyStore, useQuantBacktestStore, useQuantDataSourceStore
// =============================================================================

import { ref, computed, watch } from 'vue'
import type {
  BacktestRequest,
  BacktestStreamController,
  UploadedCsvInfo,
  SpecialDataUploadInfo,
  BacktestStreamEvent
} from '@/api/quant/backtrader'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
import { useQuantSharedStore } from '@/store/modules/quant-shared'
import type { StrategyParameterField, ResearchStrategy } from '@/strategies'

export {
  BacktestRequest,
  BacktestStreamController,
  UploadedCsvInfo,
  SpecialDataUploadInfo,
  BacktestStreamEvent
}

// ── 常量 ──────────────────────────────────────────────────────────────────────
export const intradayWindowParamKeys = new Set([
  'trade_start_time',
  'force_close_time',
  'morning_begin',
  'morning_end',
  'afternoon_begin',
  'afternoon_end',
  'obs_window',
  'noon_obs_window'
])

export function createDefaultParams(): BacktestRequest {
  return {
    symbol: '',
    strategy: '',
    start_date: '2022-01-01',
    end_date: new Date().toISOString().slice(0, 10),
    initial_capital: 1000000,
    commission: 0.0003,
    period: '1d',
    data_source: 'auto' as const,
    commission_template: 'stock_a_share',
    stamp_duty: 0.001,
    min_commission: 5,
    futures_fee_mode: 'value',
    futures_fee_per_lot: 10,
    benchmark_symbol: '',
    reference_period: '1d',
    margin_ratio: 0.12,
    contract_multiplier: 300,
    option_type: 'call',
    expiry_date: '',
    strike_price: 3,
    risk_free_rate: 0.025,
    execution_mode: 'default',
    slippage_mode: 'none',
    slippage_value: 0,
    slip_open: true,
    slip_match: true,
    slip_out: false,
    slip_limit: true,
    liquidity_limit_mode: 'none',
    liquidity_limit_value: 0,
    liquidity_minmov: 0.01
  }
}

// ── Composable ─────────────────────────────────────────────────────────────────
export function useBacktestConfigState(props: {
  assetType?: 'stock' | 'futures' | 'options'
  forcedDataSource?: string | null
}) {
  const strategyStore = useQuantStrategyStore()
  const backtestStore = useQuantBacktestStore()
  const dsStore = useQuantDataSourceStore()
  const sharedStore = useQuantSharedStore()

  // ── Store refs ─────────────────────────────────────────────────────────────
  const selectedStrategy = computed(() => strategyStore.selectedResearchStrategy)
  const currentTask = computed(() => backtestStore.sortedBacktestTasks[0] || null)

  // ── Params ─────────────────────────────────────────────────────────────────
  const params = ref<BacktestRequest>({
    ...createDefaultParams(),
    commission_template: props.assetType === 'futures' ? 'futures_value' : 'stock_a_share'
  })
  const selectedSymbols = ref<string[]>(['000001.SZ'])
  const recentSymbols = ref<string[]>([])
  const uploadedCsv = ref<UploadedCsvInfo | null>(null)
  const uploadedSpecialData = ref<SpecialDataUploadInfo | null>(null)
  const strategyChooserVisible = ref(false)
  const loading = ref(false)

  // ── Stream ─────────────────────────────────────────────────────────────────
  const streamState = ref({
    active: false,
    progress: 0,
    step: '',
    message: '',
    done: false,
    error: false
  })
  const streamTimeline = ref<
    Array<{
      step: string
      message: string
      timestamp: number
      key: string
      tone: string
      title: string
      desc: string
    }>
  >([])
  const activeStreamController = ref<BacktestStreamController | null>(null)

  // ── Computed ───────────────────────────────────────────────────────────────
  const localDataSource = computed(() => {
    if (props.forcedDataSource) return props.forcedDataSource
    return params.value.data_source || 'akshare'
  })

  const presetSymbols = computed(() =>
    props.assetType === 'futures'
      ? ['IF2412', 'rb2501', 'IC主力']
      : ['000001.SZ', '600036.SH', '510300.SH', '000300.SH']
  )

  const benchmarkPresetSymbols = computed(() =>
    props.assetType === 'futures' ? ['IF9999'] : ['000300.SH', '510300.SH', '000905.SH']
  )

  const invalidSymbols = computed(() => {
    return selectedSymbols.value.filter((s) => {
      if (localDataSource.value === 'csv') return false
      if (props.assetType === 'futures')
        return !/^[a-zA-Z]{1,3}\d{3,4}$/i.test(s.replace('主力', ''))
      return !/^\d{6}\.(SZ|SH)$/i.test(s)
    })
  })

  const isBatchMode = computed(
    () => localDataSource.value !== 'csv' && selectedSymbols.value.length > 1
  )
  const runModeText = computed(() =>
    isBatchMode.value ? `批量 (${selectedSymbols.value.length})` : '单标的'
  )

  const xtquantConnected = computed(() => dsStore.xtquantStatus === 'connected')

  const selectedStrategyProviderReady = computed(() => {
    if (!selectedStrategy.value?.requiresSpecialData) return true
    return selectedStrategy.value?.dataProfile === 'bond_premium'
  })

  const selectedStrategyDataProfileLabel = computed(() => {
    const profile = String(selectedStrategy.value?.dataProfile || 'ohlcv')
    const labelMap: Record<string, string> = {
      ohlcv: '标准 OHLCV',
      bond_premium: '可转债溢价率',
      fear_greed_sentiment: '恐惧贪婪情绪',
      put_call_sentiment: 'Put/Call 情绪',
      vix_sentiment: 'VIX 波动率',
      crypto_sentiment: '加密情绪'
    }
    return labelMap[profile] || profile
  })

  const selectedStrategyRequiredColumnsLabel = computed(() => {
    const columns = Array.isArray(selectedStrategy.value?.requiredColumns)
      ? selectedStrategy.value?.requiredColumns
      : []
    return columns.length ? columns.join(' / ') : 'open / high / low / close / volume'
  })

  const specialDataMissingColumns = computed(() => {
    const required = Array.isArray(selectedStrategy.value?.requiredColumns)
      ? selectedStrategy.value.requiredColumns
      : []
    const uploaded = Array.isArray(uploadedSpecialData.value?.columns)
      ? uploadedSpecialData.value.columns
      : []
    const uploadedSet = new Set(uploaded.map((column) => String(column).trim().toLowerCase()))
    return required.filter((column) => !uploadedSet.has(String(column).trim().toLowerCase()))
  })

  const specialDataReady = computed(() => {
    if (!selectedStrategy.value?.requiresSpecialData) return true
    if (selectedStrategyProviderReady.value) return true
    return !!uploadedSpecialData.value?.path && specialDataMissingColumns.value.length === 0
  })

  const specialDataStatusText = computed(() => {
    if (!selectedStrategy.value?.requiresSpecialData) return '当前策略不需要特殊数据'
    if (selectedStrategyProviderReady.value) return '已接入真实 Provider，可直接执行'
    if (!uploadedSpecialData.value?.path) {
      return `尚未上传特殊数据 CSV，需包含 ${selectedStrategyRequiredColumnsLabel.value}`
    }
    if (specialDataMissingColumns.value.length) {
      return `上传文件仍缺少字段：${specialDataMissingColumns.value.join(' / ')}`
    }
    return '特殊数据 CSV 校验通过，可用于执行回测'
  })

  const strategyLifecycleLabel = computed(() => {
    // ⚠️ 2026-11-02：状态统一走后端 9 态词汇（见 strategies/lifecycle.ts）。
    // 原先的 `ready_for_backtest` / `backtest_passed` / `backtest_failed`
    // 是前端自造词，与后端状态机对不上。
    switch (selectedStrategy.value?.status) {
      case 'backtesting':
        return '回测中'
      case 'pass':
        return '已通过'
      case 'fail':
        return '未通过'
      case 'paper':
        return '模拟交易'
      case 'live_ready':
        return '实盘就绪'
      case 'active':
        return '实盘运行中'
      case 'paused':
        return '已暂停'
      case 'archived':
        return '已归档'
      default:
        return '草稿'
    }
  })

  const strategyRuntimeLabel = computed(() => {
    switch (selectedStrategy.value?.runtimeType) {
      case 'signal_adapter':
        return '信号适配'
      case 'demo_strategy':
        return '示例策略'
      case 'single_feed_multi_period':
        return '单数据多周期'
      default:
        return '标准策略'
    }
  })

  const strategyAssetScopeLabel = computed(() => {
    switch (selectedStrategy.value?.assetScope) {
      case 'bond':
        return '债券/可转债'
      case 'futures':
        return '期货'
      case 'crypto':
        return '加密资产'
      case 'stock':
        return '股票'
      default:
        return '通用'
    }
  })

  const strategyParams = computed<StrategyParameterField[]>(() => {
    const p = selectedStrategy.value?.params
    return Array.isArray(p) ? p : []
  })

  const assetSpecificParamKeys = computed(() => {
    if (props.assetType === 'futures') return new Set(['margin_ratio', 'contract_multiplier'])
    if (props.assetType === 'options')
      return new Set(['option_type', 'expiry_date', 'strike_price', 'risk_free_rate'])
    return new Set<string>()
  })

  const renderableStrategyParams = computed(() =>
    strategyParams.value.filter((field) => {
      if (!field.key?.trim() || !field.label?.trim()) return false
      if (assetSpecificParamKeys.value.has(field.key)) return false
      if (intradayWindowParamKeys.has(field.key)) return false
      if (field.type === 'select') return Array.isArray(field.options) && field.options.length > 0
      return ['number', 'integer', 'boolean', 'text'].includes(field.type)
    })
  )

  const intradayWindowFields = computed(() =>
    strategyParams.value.filter((field) => {
      if (!field.key?.trim() || !field.label?.trim()) return false
      return intradayWindowParamKeys.has(field.key)
    })
  )

  const assetLabel = computed(() => {
    if (props.assetType === 'futures') return '期货合约'
    if (props.assetType === 'options') return '期权合约'
    return '股票代码'
  })

  const symbolPlaceholder = computed(() => {
    if (props.assetType === 'futures') return '输入或选择多个合约，如 IF2412、rb2501、IC主力'
    if (props.assetType === 'options') return '输入或选择多个期权代码，如 10004435'
    return '输入或选择多个代码，如 000001.SZ、600036.SH、510300.SH'
  })

  const benchmarkPlaceholder = computed(() => {
    if (props.assetType === 'futures') return '可选：输入基准合约，如 IF9999'
    if (props.assetType === 'options') return '可选：输入基准代码，如 510050.SH'
    return '可选：输入基准代码，如 000300.SH、510300.SH'
  })

  const runButtonText = computed(() => {
    if (isBatchMode.value) return `执行批量回测（${selectedSymbols.value.length}）`
    return localDataSource.value === 'csv' ? '执行 CSV 回测' : '执行回测'
  })

  const canRun = computed(() => {
    const hasData =
      params.value.data_source === 'csv'
        ? !!params.value.csv_path
        : selectedSymbols.value.length > 0
    const needsXtquant = params.value.data_source === 'xtquant'
    const xtquantReady = !needsXtquant || xtquantConnected.value
    const specialDataOk = !selectedStrategy.value?.requiresSpecialData || specialDataReady.value
    const assetCompatible =
      selectedStrategy.value?.assetScope === 'futures'
        ? props.assetType === 'futures'
        : selectedStrategy.value?.assetScope === 'bond' ||
            selectedStrategy.value?.assetScope === 'crypto'
          ? props.assetType === 'stock'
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
  })

  // ── Store 同步 ──────────────────────────────────────────────────────────
  // 当 store 中选中的策略变化时，自动同步 strategy id 并应用参数默认值
  // 这样从策略研究页跳转回测页时，策略参数表单会正确填充默认值
  watch(
    () => strategyStore.selectedResearchStrategyId,
    (id) => {
      if (!id) return
      params.value.strategy = id
      const strategy = strategyStore.selectedResearchStrategy
      if (strategy?.id && strategy.params?.length) {
        applyStrategyParams(strategy.params, strategy, {})
      }
    },
    { immediate: true }
  )

  // ── Helpers ────────────────────────────────────────────────────────────────
  function resetStreamState() {
    streamState.value = {
      active: false,
      progress: 0,
      step: '',
      message: '',
      done: false,
      error: false
    }
    streamTimeline.value = []
  }

  function releaseStreamController(cancelRemote = false) {
    const ctrl = activeStreamController.value
    if (ctrl) {
      if (cancelRemote) {
        ctrl.cancel()
      }
      activeStreamController.value = null
    }
  }

  function updateStreamState(event: BacktestStreamEvent) {
    streamState.value = {
      active: !event.done && !event.error,
      progress: event.progress ?? streamState.value.progress,
      step: event.step || streamState.value.step,
      message: event.message || streamState.value.message,
      done: !!event.done,
      error: !!event.error
    }
    if (event.step || event.message) {
      const step = event.step || ''
      const msg = event.message || ''
      streamTimeline.value.push({
        step,
        message: msg,
        timestamp: Date.now(),
        key: step || String(Date.now()),
        tone: event.error ? 'danger' : event.done ? 'success' : 'neutral',
        title: step,
        desc: msg
      })
    }
  }

  function resetBaseParams() {
    const currentStrategyId = params.value.strategy
    const currentDataSource = params.value.data_source
    params.value = {
      ...createDefaultParams(),
      strategy: currentStrategyId,
      data_source: currentDataSource || 'akshare',
      commission_template: props.assetType === 'futures' ? 'futures_value' : 'stock_a_share'
    }
  }

  function applyStrategyParams(
    fields: StrategyParameterField[],
    strategy: ResearchStrategy | undefined,
    optimizerParams: Record<string, string | number | boolean>
  ) {
    if (!strategy?.id) {
      params.value.strategy = ''
      return
    }
    resetBaseParams()
    params.value.strategy = strategy.id
    if (!Array.isArray(fields)) return
    fields.forEach((field) => {
      if (field.key) {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
        ;(params.value as any)[field.key] = field.defaultValue ?? undefined
      }
    })
    if (optimizerParams && typeof optimizerParams === 'object') {
      Object.entries(optimizerParams).forEach(([key, value]) => {
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
        ;(params.value as any)[key] = value
      })
    }
  }

  function dedupeSymbols() {
    selectedSymbols.value = [...new Set(selectedSymbols.value)]
  }
  function clearSymbols() {
    selectedSymbols.value = []
  }
  function removeSymbol(symbol: string) {
    selectedSymbols.value = selectedSymbols.value.filter((s) => s !== symbol)
  }

  // ── 因子预设回填 ────────────────────────────────────────────────────
  /** 从因子分析页面跳转回测时，回填因子预设数据 */
  function applyFactorPreset(preset: {
    type?: 'single' | 'multi' | 'composition'
    factorName?: string
    factors?: string[]
    symbol?: string
    symbols?: string[]
    period?: string
    weights?: string
    factorNames?: string
  }) {
    // 填充标的代码
    const symbols: string[] = []
    if (preset.symbol) {
      symbols.push(preset.symbol)
    } else if (preset.symbols?.length) {
      symbols.push(...preset.symbols)
    }
    if (symbols.length) {
      selectedSymbols.value = symbols
      params.value.symbol = symbols[0]
    }

    // 填充周期
    if (preset.period) {
      params.value.period = preset.period
    }

    // 将因子信息写入 sharedBacktestParams 以便后续策略使用
    const factorMeta: Record<string, unknown> = {}
    if (preset.type) factorMeta.presetType = preset.type
    if (preset.factorName) factorMeta.factorName = preset.factorName
    if (preset.factorNames) factorMeta.factorNames = preset.factorNames
    if (preset.factors?.length) factorMeta.factors = preset.factors
    if (preset.weights) factorMeta.weights = preset.weights

    if (Object.keys(factorMeta).length) {
      sharedStore.sharedBacktestParams = {
        ...sharedStore.sharedBacktestParams,
        ...factorMeta
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      } as any
    }
  }

  return {
    strategyStore,
    backtestStore,
    dsStore,
    sharedStore,
    params,
    selectedSymbols,
    recentSymbols,
    uploadedCsv,
    uploadedSpecialData,
    strategyChooserVisible,
    loading,
    streamState,
    streamTimeline,
    activeStreamController,
    // computed
    selectedStrategy,
    currentTask,
    localDataSource,
    presetSymbols,
    benchmarkPresetSymbols,
    invalidSymbols,
    isBatchMode,
    runModeText,
    xtquantConnected,
    selectedStrategyProviderReady,
    selectedStrategyDataProfileLabel,
    selectedStrategyRequiredColumnsLabel,
    specialDataMissingColumns,
    specialDataReady,
    specialDataStatusText,
    strategyLifecycleLabel,
    strategyRuntimeLabel,
    strategyAssetScopeLabel,
    strategyParams,
    assetSpecificParamKeys,
    renderableStrategyParams,
    intradayWindowFields,
    assetLabel,
    symbolPlaceholder,
    benchmarkPlaceholder,
    runButtonText,
    canRun,
    // helpers
    createDefaultParams,
    resetStreamState,
    releaseStreamController,
    updateStreamState,
    resetBaseParams,
    applyStrategyParams,
    dedupeSymbols,
    clearSymbols,
    removeSymbol,
    applyFactorPreset
  }
}
