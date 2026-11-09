/**
 * useBacktestSummary — 回测结果摘要 computed（佣金配置/执行配置/信号诊断等）
 * 从 backtest-hub/index.vue 拆出的交叉 computed
 */
import { computed, type Ref } from 'vue'

// ── 标签常量 ──────────────────────────────────────────────────────────
export const COMMISSION_TEMPLATE_LABELS: Record<string, string> = {
  stock_a_share: 'A股：佣金 + 印花税',
  futures_value: '期货：按成交额收取',
  futures_fixed: '期货：按手数固定收费',
  custom: '自定义模板'
}

export const EXECUTION_MODE_LABELS: Record<string, string> = {
  default: '默认：次日开盘成交',
  cheat_on_open: 'Cheat-On-Open',
  cheat_on_close: 'Cheat-On-Close'
}

export const SLIPPAGE_MODE_LABELS: Record<string, string> = {
  none: '无滑点',
  percent: '百分比滑点',
  fixed: '固定滑点'
}

export const LIQUIDITY_MODE_LABELS: Record<string, string> = {
  none: '不限额',
  fixed_size: '固定成交额',
  bar_percent: '%Bar 成交量百分比',
  bar_point_percent: '按价格区间切片成'
}

// ── 依赖类型 ──────────────────────────────────────────────────────────
// 注：回测结果/元数据来自后端动态 JSON 负载，调用方（index.vue）已通过
// 运行时收窄（?. / typeof / Array.isArray）消费，此处用 unknown 接收以保持类型安全。
export interface BacktestSummaryDeps {
  latestTaskPanel: Ref<unknown>
  latestBacktestResult: Ref<unknown>
  latestResolvedDataSource: Ref<string>
  latestFailureReason: Ref<string>
  batchResultList: Ref<unknown[]>
  batchHeadline: Ref<{ bestSymbol: string }>
  selectedStrategy: Ref<{ name?: string } | undefined>
  resolveDataSourceLabel: (source: string) => string
  hasEvalData: Ref<boolean>
  tradeList: Ref<unknown[]>
  optimizationSortedRows: Ref<unknown[]>
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 兼容 index.vue 既有 trade-tab 禁用判定签名
  inferTradeTabDisabled: (result: any, trades: any[]) => boolean
  latestMeta: Ref<Record<string, unknown>>
  sharedBacktestParams: Ref<Record<string, unknown>>
  backtestConfigSnapshot: Ref<{ params?: Record<string, unknown> } | null | undefined>
  selectedStrategyId: Ref<string>
}

export function useBacktestSummary(deps: BacktestSummaryDeps) {
  const {
    latestTaskPanel,
    latestBacktestResult,
    latestResolvedDataSource,
    latestFailureReason,
    batchResultList,
    batchHeadline,
    selectedStrategy,
    resolveDataSourceLabel,
    hasEvalData,
    tradeList,
    optimizationSortedRows,
    inferTradeTabDisabled,
    latestMeta,
    sharedBacktestParams,
    backtestConfigSnapshot
  } = deps

  // ── 结果来源文本 ──────────────────────────────────────────────────────
  const resultSourceText = computed(() => {
    const task = latestTaskPanel.value as Record<string, unknown> | null
    const result = latestBacktestResult.value as Record<string, unknown> | null
    const hasBatch = batchResultList.value.length > 1
    const sourceLabel = resolveDataSourceLabel(latestResolvedDataSource.value)
    if (task?.status === 'cancelled' && !result) return `最近一次${sourceLabel}回测已取消`
    if (task?.status === 'failed' && !result)
      return latestFailureReason.value || `最近一次${sourceLabel}回测失败`
    if (hasBatch)
      return `批量结果 ${batchResultList.value.length} · ${sourceLabel} · 最${batchHeadline.value.bestSymbol}`
    if (result?.stockCode)
      return `${result.stockCode} · ${sourceLabel} · ${selectedStrategy.value?.name || result.strategyName || '当前策略'}`
    return '等待新的回测结果'
  })

  // ── 结果 Tab 定义 ────────────────────────────────────────────────────
  const resultTabs = computed(() => [
    { key: 'overview' as const, label: '概览', icon: 'ri-dashboard-line', disabled: false },
    {
      key: 'evaluation' as const,
      label: '单次绩效',
      icon: 'ri-line-chart-line',
      disabled: !hasEvalData.value
    },
    {
      key: 'risk' as const,
      label: '风险分析',
      icon: 'ri-shield-check-line',
      disabled: !latestBacktestResult.value
    },
    {
      key: 'trade' as const,
      label: '交易分析',
      icon: 'ri-exchange-funds-line',
      count: tradeList.value.length || undefined,
      disabled: inferTradeTabDisabled(latestBacktestResult.value, tradeList.value)
    },
    {
      key: 'optimization' as const,
      label: '参数优化',
      icon: 'ri-settings-line',
      count: optimizationSortedRows.value.length || undefined,
      disabled: false
    },
    { key: 'comparison' as const, label: '单次对比', icon: 'ri-git-compare-line' },
    {
      key: 'forward' as const,
      label: '前向测试',
      icon: 'ri-exchange-dollar-line',
      disabled: !latestBacktestResult.value
    }
  ])

  // ── 佣金配置摘要 ──────────────────────────────────────────────────────
  const latestCommissionConfig = computed<Record<string, unknown>>(() => {
    const raw = latestMeta.value?.commission_config
    return (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>
  })

  const commissionConfigSummary = computed(() => {
    const template = String(
      latestCommissionConfig.value.template ||
        latestMeta.value.commission_template ||
        sharedBacktestParams.value.commissionTemplate ||
        'stock_a_share'
    )
    const commission = Number(
      latestCommissionConfig.value.commission ?? sharedBacktestParams.value.commission ?? 0
    )
    const stampDuty = Number(
      latestCommissionConfig.value.stamp_duty ?? sharedBacktestParams.value.stampDuty ?? 0
    )
    const minCommission = Number(
      latestCommissionConfig.value.min_commission ?? sharedBacktestParams.value.minCommission ?? 0
    )
    const futuresFeeMode = String(
      latestCommissionConfig.value.futures_fee_mode ||
        sharedBacktestParams.value.futuresFeeMode ||
        'value'
    )
    const futuresFeePerLot = Number(
      latestCommissionConfig.value.futures_fee_per_lot ??
        sharedBacktestParams.value.futuresFeePerLot ??
        0
    )
    return {
      templateLabel: COMMISSION_TEMPLATE_LABELS[template] || template,
      commissionLabel:
        futuresFeeMode === 'fixed' || template === 'futures_fixed'
          ? `¥${commission.toFixed(2)}/手`
          : `${(commission * 100).toFixed(4)}%`,
      stampDutyLabel: stampDuty > 0 ? `${(stampDuty * 100).toFixed(4)}%` : '',
      minCommissionLabel: minCommission > 0 ? `¥${minCommission.toFixed(2)}` : '',
      futuresFeeLabel:
        futuresFeeMode === 'fixed' ? `按手数，¥${futuresFeePerLot.toFixed(2)}/手` : '按成交额'
    }
  })

  // ── 信号诊断 ──────────────────────────────────────────────────────────
  const backtestSignalDiagnostics = computed(() => {
    const meta = latestMeta.value || {}
    const signalCount = Number(meta.signal_count ?? 0)
    const pendingOrderCount = Number(meta.pending_order_count ?? 0)
    const signals = Array.isArray(meta.signals) ? meta.signals : []
    let message = '未返回额外诊断信'
    if (signalCount <= 0) {
      message = '当前回测未记录到任何下单信号，更可能是策略条件未触发'
    } else if (pendingOrderCount > 0) {
      message = `已记${signalCount} 个信号，但仍${pendingOrderCount} 个订单未完成，优先检查成交时流动资金限制。`
    } else if (signalCount > 0 && !tradeList.value.length) {
      message = `已记${signalCount} 个信号，但没有成交记录，需继续检查订单回写链路。`
    } else if (signalCount > 0 && tradeList.value.length) {
      const lastSignal = signals[signals.length - 1] as Record<string, unknown> | undefined
      const lastSignalText = lastSignal?.date
        ? `最近信号：${String(lastSignal.date)} ${String(lastSignal.side || '').toUpperCase()}`
        : '信号与成交记录链路已贯通'
      message = `已记录${signalCount} 个信号，成交 ${tradeList.value.length} 笔。${lastSignalText}`
    }
    return { signalCount, pendingOrderCount, message }
  })

  // ── 执行配置摘要 ──────────────────────────────────────────────────────
  const executionConfigSummary = computed(() => {
    const slippageMode = String(
      backtestConfigSnapshot.value?.params?.slippage_mode ||
        sharedBacktestParams.value.slippageMode ||
        'none'
    )
    const slippageValue = Number(
      backtestConfigSnapshot.value?.params?.slippage_value ??
        sharedBacktestParams.value.slippageValue ??
        0
    )
    const liquidityMode = String(
      backtestConfigSnapshot.value?.params?.liquidity_limit_mode ||
        sharedBacktestParams.value.liquidityLimitMode ||
        'none'
    )
    const liquidityValue = Number(
      backtestConfigSnapshot.value?.params?.liquidity_limit_value ??
        sharedBacktestParams.value.liquidityLimitValue ??
        0
    )
    const executionMode = String(
      backtestConfigSnapshot.value?.params?.execution_mode ||
        sharedBacktestParams.value.executionMode ||
        'default'
    )
    return {
      executionModeLabel: EXECUTION_MODE_LABELS[executionMode] || executionMode,
      slippageLabel:
        slippageMode === 'none'
          ? SLIPPAGE_MODE_LABELS.none
          : `${SLIPPAGE_MODE_LABELS[slippageMode] || slippageMode} ${slippageMode === 'fixed' ? `¥${slippageValue.toFixed(2)}` : `${(slippageValue * 100).toFixed(4)}%`}`,
      liquidityLabel:
        liquidityMode === 'none'
          ? LIQUIDITY_MODE_LABELS.none
          : `${LIQUIDITY_MODE_LABELS[liquidityMode] || liquidityMode} ${liquidityValue}`
    }
  })

  return {
    resultSourceText,
    resultTabs,
    commissionConfigSummary,
    backtestSignalDiagnostics,
    executionConfigSummary
  }
}
