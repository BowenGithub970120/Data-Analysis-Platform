<template>
  <div class="backtest-hub quant-page art-full-height animate-slide-up">
    <PageHeader
      eyebrow="Backtest Command Center"
      title="策略回测"
      title-icon="ri-bar-chart-grouped-line"
      description="直接引用「策略研究」中的策略，集中完成单次回测、批量回测、评价分析和风险分析。"
    >
      <template #actions>
        <el-badge
          :value="sortedBacktestHistory.length"
          :hidden="sortedBacktestHistory.length === 0"
        >
          <button class="bh-history-btn" title="回测历史" @click="showHistory = true">
            <i class="ri-history-line"></i>
          </button>
        </el-badge>
      </template>
    </PageHeader>

    <BacktestTopBar
      :active-asset="activeAsset"
      :local-data-source="localDataSource"
      :latest-task="latestTask"
      :latest-task-status-text="latestTaskStatusText"
      :asset-types="assetTypes"
      :data-sources="dataSources"
      :syncing-sources="syncingSources"
      @update:active-asset="switchAsset($event)"
      @update:local-data-source="switchDataSource($event)"
      @sync-sources="syncSourcesStatus"
    />

    <transition name="bh-fade">
      <div v-if="activeAsset !== 'stock'" class="bh-asset-hint">
        <i :class="currentAssetMeta.icon"></i>
        <span>{{ currentAssetMeta.hint }}</span>
        <span v-if="activeAsset === 'futures'" class="bh-hint-pill">保证金交易</span>
        <span v-if="activeAsset === 'futures'" class="bh-hint-pill">T+0</span>
        <span v-if="activeAsset === 'options'" class="bh-hint-pill">非线性损益</span>
        <span v-if="activeAsset === 'options'" class="bh-hint-pill">Greeks 分析</span>
      </div>
    </transition>

    <!-- 参数模板工具栏（P2-3 新增） -->
    <div v-if="templates.length > 0" class="bh-template-bar glass-card">
      <span class="bh-template-bar__label"><i class="ri-bookmark-line"></i> 参数模板</span>
      <el-select
        v-model="selectedTemplateId"
        size="small"
        placeholder="加载参数模板"
        style="width: 200px"
        clearable
        @change="onTemplateSelect"
      >
        <el-option v-for="t in templates" :key="t.id" :label="t.name" :value="t.id" />
      </el-select>
      <el-button size="small" text type="primary" @click="templateManager.openSaveDialog()">
        <i class="ri-save-line"></i> 保存为模板
      </el-button>
    </div>

    <div class="bh-ops-row">
      <div class="glass-card bh-ops-card bh-ops-card--full">
        <BacktestConfig
          ref="backtestConfigRef"
          :key="`${activeAsset}-${localDataSource}-${selectedStrategyId}`"
          :asset-type="activeAsset"
          :forced-data-source="localDataSource"
          @config-change="handleBacktestConfigChange"
          @backtest-complete="handleBacktestCompleteCompat"
          @backtest-start="handleStartBacktest"
        />
      </div>
    </div>

    <div class="bh-results bh-results--refined">
      <div class="bh-results__hero glass-card">
        <div class="bh-results__header">
          <div class="bh-results__heading">
            <span class="bh-results__eyebrow">Research output</span>
            <h2 class="bh-results__title">
              <i class="ri-bar-chart-grouped-line"></i>
              结果与下一步
            </h2>
            <p class="bh-results__source">{{ resultSourceText }}</p>
            <p class="bh-results__source">回测结果仅供研究参考，不代表未来真实收益。</p>
          </div>
          <BacktestResultActions
            :has-eval-data="hasEvalData"
            :latest-failure-reason="latestFailureReason"
            :has-any-result="hasAnyResult"
            @go-to-paper-trade="goToPaperTrade"
            @deploy-to-live="handleDeployToLive"
            @open-factor-workspace="openFactorWorkspace"
            @show-compare="handleShowCompare"
            @export-eval-data="exportEvalData"
            @export-performance-report="exportPerformanceReport"
            @export-full-analysis-report="exportFullAnalysisReport"
            @export-remote-report="handleExportRemoteReport"
          />
        </div>
      </div>

      <QuantEmptyState
        v-if="!hasAnyResult"
        type="no-data"
        title="运行回测后，结果自动填充到此处"
        description="策略表现、评价分析、风险分析、交易分析与参数优化将依次展示"
        icon="ri-bar-chart-2-line"
      />

      <QuantEmptyState
        v-else-if="latestTaskPanel?.status === 'cancelled' && !latestBacktestResult"
        type="error"
        title="最近一次回测已取消"
        :description="latestTaskStatusText"
        icon="ri-stop-circle-line"
      />

      <BatchResultsOverview
        v-if="batchResultList.length > 1"
        :batch-result-list="batchResultList"
        :batch-headline="batchHeadline"
        @focus-result="focusResult"
      />

      <div v-else>
        <BacktestResultTabs
          :active-tab="activeResultTab"
          :tabs="resultTabs"
          @update:active-tab="handleResultTabChange"
        />

        <OverviewTab
          :batch-result-list="batchResultList"
          :batch-headline="batchHeadline"
          :latest-backtest-result="latestBacktestResult"
          :last-run-summary="lastRunSummary"
          :latest-task-failure-list="latestTaskFailureList"
          :latest-failure-hint="latestFailureHint"
          :latest-failure-reason="latestFailureReason"
          :has-eval-data="hasEvalData"
          :format-percent="formatPercent"
          :visualization-series="visualizationSeries"
          :equity-compare-chart-data="equityCompareChartData"
          :capital-trend-chart-data="capitalTrendChartData"
          :position-pnl-chart-data="positionPnlChartData"
          :trade-signal-kline="tradeSignalKline"
          :trade-signal-trades="tradeSignalTrades"
          @focus-result="focusResult"
          @handle-show-compare="handleShowCompare"
        />
        <EvaluationTab
          :latest-backtest-result="latestBacktestResult"
          :monthly-return-rows="monthlyReturnRows"
          :month-columns="monthColumns"
          :monthly-heatmap-rows="monthlyHeatmapRows"
          :format-percent="formatPercent"
          :get-monthly-cell-class="getMonthlyCellClass"
          :format-percent-cell="formatPercentCell"
          :yearly-summary-rows="yearlySummaryRows"
          :normalize-backtrader-result="normalizeBacktraderResult"
          :initial-capital="sharedBacktestParams.initialCapital ?? 100000"
        />
        <RiskTab
          :drawdown-periods="drawdownPeriods"
          :drawdown-chart-points="drawdownChartPoints"
          :risk-extension-cards="riskExtensionCards"
          :format-percent="formatPercent"
        />
        <TradeTab
          :latest-backtest-result="latestBacktestResult"
          :trade-list="tradeList"
          :visualization-series="visualizationSeries"
          :trade-signal-kline="tradeSignalKline"
          :trade-signal-trades="tradeSignalTrades"
          :trade-insight-cards="tradeInsightCards"
          :trade-pnl-chart-ref="tradePnlChartRef"
          :trade-holding-chart-ref="tradeHoldingChartRef"
          :trade-side-chart-ref="tradeSideChartRef"
          :trade-monthly-chart-ref="tradeMonthlyChartRef"
          @focus-result="focusResult"
        />
        <!-- 参数优化 Tab -->
        <div
          v-if="activeResultTab === 'optimization'"
          class="bh-tab-stack bh-tab-stack--optimization"
        >
          <OptimizationPanel
            :optimizer="optimizer"
            @rerun-optimization-result="rerunOptimizationResult"
          />
        </div>
        <!-- 回测对比 Tab -->
        <div v-if="activeResultTab === 'comparison'" class="bh-tab-stack bh-tab-stack--comparison">
          <ComparisonPanel />
        </div>

        <!-- 前向测试 Tab（P0-4: paper-trade 合并） -->
        <div v-if="activeResultTab === 'forward'" class="bh-tab-stack bh-tab-stack--forward">
          <ForwardTestPanel
            :strategy-id="selectedStrategyId"
            :strategy-name="selectedStrategy?.name"
            :latest-result="latestBacktestResult"
            :initial-capital="sharedBacktestParams.initialCapital"
          />
        </div>
      </div>
    </div>

    <CompareDialog
      v-model="showCompareDialog"
      :results="compareResults"
      @export="handleExportCompare"
    />

    <!-- 参数模板保存对话框（P2-3 新增） -->
    <ParamTemplateDialog v-model="templateShowSaveDialog" @confirm="templateManagerConfirmSave" />

    <BacktestHistory
      v-model="showHistory"
      @start-backtest="handleStartBacktest"
      @show-evaluation="showHistory = false"
      @replay-record="focusResult"
    />
  </div>
</template>

<script setup lang="ts">
  // @ts-nocheck
  defineOptions({ name: 'QuantBacktest' })
  import { computed, onMounted, ref, nextTick, watch, onBeforeUnmount } from 'vue'
  import { useRouter, useRoute } from 'vue-router'
  import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
  import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import { quantEventBus } from '@/store/modules/quant-event-bus'
  import type { BacktestRequest } from '@/api/quant/backtrader'
  import type { AssetType } from '@/types/quant-analysis'
  import type { BacktestResult } from '@/types/quant-analysis'
  // 组件
  import BacktestHistory from '@/components/quant-analysis/BacktestHistory.vue'
  import BacktestConfig from '@/components/quant-analysis/BacktestConfigWrap.vue'
  import DrawdownChart from '@/components/quant-analysis/DrawdownChart.vue'
  import EvalMetricsPanel from '@/components/quant-analysis/EvalMetricsPanel.vue'
  import ReturnHeatmap from '@/components/quant-analysis/ReturnHeatmap.vue'
  import RiskMetricsPanel from '@/components/quant-analysis/RiskMetricsPanel.vue'
  import TradeSignalChart from '@/components/quant-analysis/TradeSignalChart.vue'
  import TradeTable from '@/components/quant-analysis/TradeTable.vue'
  import ComparisonPanel from '@/components/quant-analysis/ComparisonPanel.vue'
  import ForwardTestPanel from './components/ForwardTestPanel.vue'
  import OptimizationPanel from './components/OptimizationPanel.vue'
  import BacktestResultActions from './components/BacktestResultActions.vue'
  import OverviewTab from './components/OverviewTab.vue'
  import EvaluationTab from './components/EvaluationTab.vue'
  import RiskTab from './components/RiskTab.vue'
  import TradeTab from './components/TradeTab.vue'
  import BacktestTopBar from './components/BacktestTopBar.vue'
  import BatchResultsOverview from './components/BatchResultsOverview.vue'
  import BacktestResultTabs from './components/BacktestResultTabs.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import PageHeader from '../components/PageHeader.vue'
  import ArtKLineChart from '@/components/core/charts/art-k-line-chart/index.vue'
  import ArtLineChart from '@/components/core/charts/art-line-chart/index.vue'
  import QuantTearSheetPanel from '@/components/quant-analysis/tearsheet/QuantTearSheetPanel.vue'
  // composables
  import { useBacktestDataSource } from './composables/useBacktestDataSource'
  import {
    useBacktestExecution,
    mapStrategyAsset,
    inferTradeTabDisabled
  } from './composables/useBacktestExecution'
  import { useBacktestMetrics, formatPercent } from './composables/useBacktestMetrics'
  import { useBacktestCharts } from './composables/useBacktestCharts'
  import { useBacktestOptimizer } from './composables/useBacktestOptimizer'
  import { useBacktestExport } from './composables/useBacktestExport'
  import { useBacktestTemplates } from './composables/useBacktestTemplates'

  // ── 全局 store ────────────────────────────────────────────────
  const dsStore = useQuantDataSourceStore()
  const backtestStore = useQuantBacktestStore()
  const sharedStore = useQuantSharedStore()
  const router = useRouter()
  const route = useRoute()
  const sharedBacktestParams = computed(() => sharedStore.sharedBacktestParams ?? {})
  const sortedBacktestHistory = computed(() => backtestStore.sortedBacktestHistory || [])

  // ── UI 状态栏 ───────────────────────────────────────────────────
  const showHistory = ref(false)
  const showCompareDialog = ref(false)
  const showOptimizationPanel = ref(false)
  const showTearSheet = ref(false)
  const activeResultTab = ref<
    'overview' | 'evaluation' | 'risk' | 'trade' | 'optimization' | 'comparison'
  >('overview')
  const backtestConfigRef = ref<{
    cancelActiveBacktest: () => Promise<boolean>
    applyFactorPreset: (preset: Record<string, unknown>) => void
  } | null>(null)

  // ── 数据 & 资产类型 ─────────────────────────────────────────
  const dataSource = useBacktestDataSource()
  const {
    assetTypes,
    activeAsset,
    currentAssetMeta,
    localDataSource,
    dataSources,
    sourcesAvailability,
    syncingSources,
    syncSourcesStatus
  } = dataSource

  const switchAsset = (key: string) => {
    dataSource.switchAsset(key, () => {
      batchResultList.value = []
      tradeList.value = []
      optimizationResults.value = []
      optimizerPreview.value = []
      optimizationAppliedParams.value = null
      activeResultTab.value = 'overview'
    })
  }

  const switchDataSource = (key: string) => {
    dataSource.switchDataSource(key, () => {
      batchResultList.value = []
      tradeList.value = []
      optimizationAppliedParams.value = null
      activeResultTab.value = 'overview'
    })
  }

  // ── 回测执行 ──────────────────────────────────────────────────
  const execution = useBacktestExecution(activeAsset, localDataSource, sharedBacktestParams)
  const {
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
    resolveDataSourceLabel,
    normalizeBacktraderResult,
    handleBacktestComplete,
    handleBacktestCompleteCompat,
    handleBacktestConfigChange,
    focusResult,
    openFactorWorkspace,
    goToPaperTrade
  } = execution

  // ── 指标计算 ──────────────────────────────────────────────────
  const metrics = useBacktestMetrics(
    latestBacktestResult,
    batchResultList,
    tradeList,
    sharedBacktestParams
  )
  const {
    safeReturns,
    safeEquityCurve,
    safeTimestamps,
    safeBenchmarkReturns,
    benchmarkEquityCurve,
    monthColumns,
    monthlyReturnRows,
    monthlyHeatmapRows,
    yearlySummaryRows,
    drawdownPeriods,
    downsideDeviation,
    omegaRatio,
    tailRatio,
    riskExtensionCards,
    batchHeadline,
    tradeInsightCards,
    backtestDecision,
    getMonthlyCellClass,
    formatPercentCell
  } = metrics

  const drawdownChartPoints = computed(() => {
    const result = normalizeBacktraderResult(
      latestBacktestResult.value,
      sharedBacktestParams.value.initialCapital ?? 100000
    )
    return Array.isArray(result?.drawdown_curve) ? result.drawdown_curve : []
  })

  // ── 图表 ──────────────────────────────────────────────────────
  const charts = useBacktestCharts(
    latestBacktestResult,
    tradeList,
    safeTimestamps,
    safeEquityCurve,
    benchmarkEquityCurve,
    activeResultTab,
    showCompareDialog
  )
  const {
    tradePnlChartRef,
    tradeHoldingChartRef,
    tradeSideChartRef,
    tradeMonthlyChartRef,
    optimizationChartRef,
    tradeSignalOverlayRef,
    visualizationSeries,
    equityCompareChartData,
    capitalTrendChartData,
    positionPnlChartData,
    tradeSignalKline,
    tradeSignalTrades,
    compareResults,
    disposeAllCharts,
    handleWindowResize
  } = charts

  const syncActiveTabCharts = () => {
    charts.syncActiveTabCharts(
      optimizationScatterData.value as Array<{ name: string; value: [number, number, number] }>
    )
  }

  // ── 参数优化 ──────────────────────────────────────────────────
  const optimizer = useBacktestOptimizer(
    selectedStrategy,
    selectedStrategyId,
    activeAsset,
    sharedBacktestParams,
    localDataSource,
    latestBacktestResult,
    backtestConfigSnapshot,
    focusResult
  )
  const {
    optimizationObjective,
    optimizationRunning,
    optimizationSortBy,
    optimizationResults,
    optimizationAppliedParams,
    optimizationFailures,
    optimizationMeta,
    optimizerProgress,
    optimizationExecutionMode,
    optimizationMaxWorkers,
    optimizerRows,
    optimizerPreview,
    optimizationSortedRows,
    optimizationTopFiveAverage,
    optimizerStatsSummary,
    optimizerEnabledCount,
    optimizationObjectiveLabel,
    optimizerProgressPercent,
    optimizerCombinationCount,
    bestOptimizationResult,
    bestObjectiveDisplay,
    bestParamEntries,
    optimizationScatterData,
    optimizationSensitivity,
    optimizationRobustnessScore,
    getOptimizationRowRobustness,
    optimizationDriverTags,
    bestOptimizationNarrative,
    optimizerTypeLabel,
    estimateRowCount,
    optimizerExecutionLimit,
    syncOptimizerRows,
    resetOptimizerRows,
    runOptimizationPreview,
    runOptimization,
    applyOptimizationResult,
    exportOptimizationResults
  } = optimizer

  // ── 导出 ──────────────────────────────────────────────────────
  const exporter = useBacktestExport({
    latestBacktestResult,
    resultSourceText: computed(() => resultSourceText.value),
    lastRunSummary,
    batchHeadline,
    monthlyReturnRows,
    yearlySummaryRows,
    drawdownPeriods,
    tradeInsightCards,
    riskExtensionCards,
    optimizationSortedRows,
    optimizationRobustnessScore,
    optimizationObjective,
    capacityAnalysis,
    roundTripAnalysis,
    attributionAnalysis
  })
  const { exportEvalData, exportFullAnalysisReport, exportRemoteReport, exportPerformanceReport } =
    exporter

  const handleExportCompare = () => exporter.exportCompareResults(compareResults.value)

  const templateManagerConfirmSave = (name: string) => {
    templateManager.saveName.value = name
    templateManager.confirmSave(sharedBacktestParams.value)
  }

  // ── 参数模板（P2-3 新增）──
  const selectedTemplateId = ref<string>('')
  const templateManager = useBacktestTemplates()
  const {
    templates,
    showSaveDialog: templateShowSaveDialog,
    saveName: templateSaveName
  } = templateManager

  function onTemplateSelect(id: string) {
    if (!id) return
    const params = templateManager.applyTemplate(id)
    if (params && backtestConfigRef.value) {
      ElMessage.success('参数模板已加载')
    }
  }

  // ── 补充 computed（依赖多个 composable 的交叉状态）────────────
  const resultSourceText = computed(() => {
    const task = latestTaskPanel.value
    const result = latestBacktestResult.value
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

  const resultTabs = computed(() => [
    { key: 'overview' as const, label: '概览', icon: 'ri-dashboard-line', disabled: false },
    {
      key: 'evaluation' as const,
      label: '绩效分析',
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
    { key: 'comparison' as const, label: '回测对比', icon: 'ri-git-compare-line' },
    {
      key: 'forward' as const,
      label: '前向测试',
      icon: 'ri-exchange-dollar-line',
      disabled: !latestBacktestResult.value
    }
  ])

  // 对比入口
  const handleDeployToLive = () => {
    router.push({
      path: '/quant-analysis/live-trading',
      query: { strategy_id: selectedStrategyId.value, deploy: '1' }
    })
  }

  const handleExportRemoteReport = (format: string) => {
    exporter.exportRemoteReport({ latestResult: latestBacktestResult.value }, format)
  }

  const handleShowCompare = (results?: unknown[]) => {
    const list = Array.isArray(results)
      ? results
      : latestBacktestResult.value
        ? [latestBacktestResult.value]
        : []
    if (!list.length) return
    compareResults.value = list
    showCompareDialog.value = true
  }

  // 标签辅助
  const commissionTemplateLabels: Record<string, string> = {
    stock_a_share: 'A股：佣金 + 印花税',
    futures_value: '期货：按成交额收取',
    futures_fixed: '期货：按手数固定收费',
    custom: '自定义模板'
  }
  const executionModeLabels: Record<string, string> = {
    default: '默认：次日开盘成交',
    cheat_on_open: 'Cheat-On-Open',
    cheat_on_close: 'Cheat-On-Close'
  }
  const slippageModeLabels: Record<string, string> = {
    none: '无滑点',
    percent: '百分比滑点',
    fixed: '固定滑点'
  }
  const liquidityModeLabels: Record<string, string> = {
    none: '不限额',
    fixed_size: '固定成交额',
    bar_percent: '%Bar 成交量百分比',
    bar_point_percent: '按价格区间切片成'
  }

  const latestCommissionConfig = computed<Record<string, any>>(() => {
    const raw = latestMeta.value.commission_config
    return raw && typeof raw === 'object' ? raw : {}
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
      templateLabel: commissionTemplateLabels[template] || template,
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
      const lastSignal = signals[signals.length - 1] as Record<string, any> | undefined
      const lastSignalText = lastSignal?.date
        ? `最近信号：${String(lastSignal.date)} ${String(lastSignal.side || '').toUpperCase()}`
        : '信号与成交记录链路已贯通'
      message = `已记录${signalCount} 个信号，成交 ${tradeList.value.length} 笔。${lastSignalText}`
    }
    return { signalCount, pendingOrderCount, message }
  })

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
      executionModeLabel: executionModeLabels[executionMode] || executionMode,
      slippageLabel:
        slippageMode === 'none'
          ? slippageModeLabels.none
          : `${slippageModeLabels[slippageMode] || slippageMode} ${slippageMode === 'fixed' ? `¥${slippageValue.toFixed(2)}` : `${(slippageValue * 100).toFixed(4)}%`}`,
      liquidityLabel:
        liquidityMode === 'none'
          ? liquidityModeLabels.none
          : `${liquidityModeLabels[liquidityMode] || liquidityMode} ${liquidityValue}`
    }
  })

  // Tab 管理
  const ensureValidActiveResultTab = () => {
    const currentTab = resultTabs.value.find((tab) => tab.key === activeResultTab.value)
    if (currentTab && !currentTab.disabled) return
    const fallbackTab = resultTabs.value.find((tab) => !tab.disabled)
    activeResultTab.value = fallbackTab?.key || 'overview'
  }

  const handleResultTabChange = (key: typeof activeResultTab.value) => {
    const targetTab = resultTabs.value.find((tab) => tab.key === key)
    if (targetTab?.disabled) return
    activeResultTab.value = key
    syncActiveTabCharts()
  }

  // 重跑优化结果（依赖多个 composable 状态）
  const rerunOptimizationResult = async (
    row: Record<string, unknown> & {
      paramsSnapshot?: Record<string, string | number | boolean>
      stockCode?: string
    }
  ) => {
    if (!row.paramsSnapshot) {
      return
    }
    try {
      const { backtraderApi } = await import('@/api/quant/backtrader')
      const payload = {
        ...(backtestConfigSnapshot.value?.params || {}),
        ...row.paramsSnapshot,
        symbol: row.stockCode,
        strategy: selectedStrategyId.value,
        strategy_code: selectedStrategy.value?.code?.trim() || undefined,
        start_date: sharedBacktestParams.value.startDate,
        end_date: sharedBacktestParams.value.endDate,
        initial_capital: sharedBacktestParams.value.initialCapital,
        commission: sharedBacktestParams.value.commission,
        period: sharedBacktestParams.value.period,
        data_source: localDataSource.value,
        asset_type: activeAsset.value
      }
      const result = await backtraderApi.runBacktest(payload as BacktestRequest)
      await handleBacktestComplete({
        id: `rerun_${Date.now()}`,
        strategyName: selectedStrategy.value?.name || selectedStrategyId.value,
        strategyType: selectedStrategyId.value,
        assetType: activeAsset.value,
        stockCode: row.stockCode,
        stockName: row.stockName,
        startDate: sharedBacktestParams.value.startDate,
        endDate: sharedBacktestParams.value.endDate,
        totalReturn: Number(result.summary?.total_return || 0),
        annualReturn: Number(result.summary?.annual_return || 0),
        maxDrawdown: Number(result.summary?.max_drawdown || 0),
        sharpeRatio: Number(result.summary?.sharpe_ratio || 0),
        winRate: Number(result.summary?.win_rate || 0),
        profitLossRatio: Number(result.summary?.profit_loss_ratio || 0),
        calmarRatio: 0,
        returns: [],
        equityCurve: [],
        timestamps: [],
        createdAt: new Date().toISOString(),
        trades: Array.isArray(result.trades) ? result.trades : [],
        summary: result.summary,
        paramsSnapshot: row.paramsSnapshot
      } as BacktestResult)
      ElMessage.success('已按该组最优参数重新执行回测')
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '最优参数重跑失败')
    }
  }

  // 快捷键
  const handleKeydown = (e: KeyboardEvent) => {
    if (e.ctrlKey || e.metaKey) {
      switch (e.key.toLowerCase()) {
        case 'k':
          e.preventDefault()
          showHistory.value = true
          break
        case 'r':
          e.preventDefault()
          if (sharedStore.lastBacktestResult) {
            focusResult(sharedStore.lastBacktestResult)
            handleStartBacktest()
            ElMessage.success('已回填最近一次回测，可直接重新执行')
          } else {
            ElMessage.info('请先完成一次回测后再使用快捷重跑')
          }
          break
        case '1':
        case '2':
        case '3':
        case '4':
        case '5': {
          const tabMap = [
            'overview',
            'evaluation',
            'risk',
            'trade',
            'optimization',
            'comparison'
          ] as const
          const nextTab = tabMap[Number(e.key) - 1]
          const targetTab = resultTabs.value.find((tab) => tab.key === nextTab)
          if (targetTab && !targetTab.disabled) {
            activeResultTab.value = nextTab
          }
          break
        }
      }
    }
  }

  const handleStartBacktest = () => {
    showHistory.value = false
    document.querySelector('.bh-ops-row')?.scrollIntoView({ behavior: 'smooth' })
  }

  const handleCancelTask = () => execution.handleCancelTask(backtestConfigRef.value)

  // 回调包装（加 tab 切换
  const onBacktestCompleteCompat = async (result: unknown) => {
    await handleBacktestCompleteCompat(result)
    activeResultTab.value = 'overview'
    nextTick(() => syncActiveTabCharts())
  }

  const onFocusResult = (row: BacktestResult) => {
    focusResult(row)
    activeResultTab.value = 'overview'
    nextTick(() => syncActiveTabCharts())
  }

  // Watch
  watch(
    () => [
      visualizationSeries.value.klineData.length,
      visualizationSeries.value.tradeMarkers.length
    ],
    () => {
      if (activeResultTab.value === 'overview') nextTick(() => charts.renderTradeSignalOverlay())
    },
    { deep: false }
  )

  watch(
    resultTabs,
    () => {
      ensureValidActiveResultTab()
      syncActiveTabCharts()
    },
    { deep: true }
  )
  watch(activeResultTab, () => {
    syncActiveTabCharts()
  })
  watch(
    compareResults,
    () => {
      if (showCompareDialog.value) syncActiveTabCharts()
    },
    { deep: true }
  )
  watch(
    optimizationSortedRows,
    () => {
      syncActiveTabCharts()
    },
    { deep: true }
  )
  watch(
    [activeResultTab, tradeList],
    () => {
      syncActiveTabCharts()
    },
    { deep: true }
  )
  watch(
    latestBacktestResult,
    () => {
      if (!latestBacktestResult.value) return
      syncActiveTabCharts()
    },
    { deep: true }
  )

  onBeforeUnmount(() => {
    window.removeEventListener('keydown', handleKeydown)
    window.removeEventListener('resize', handleWindowResize)
    quantEventBus.off('strategySentToBacktest')
    disposeAllCharts()
  })

  onMounted(() => {
    if (selectedStrategy.value) {
      dsStore.setActiveAsset(mapStrategyAsset(selectedStrategy.value.assetType) as AssetType)
    }
    syncSourcesStatus()
    window.addEventListener('keydown', handleKeydown)
    window.addEventListener('resize', handleWindowResize)

    // ── 消费因子预设数据（#9 #10 闭环修复）────────────────────
    nextTick(() => {
      // 路径1: localStorage preset（单因子/多因子"保存并回测"按钮）
      const presetId = route.query.preset as string | undefined
      if (presetId) {
        try {
          const raw = localStorage.getItem(`factor-preset-${presetId}`)
          if (raw) {
            const preset = JSON.parse(raw)
            backtestConfigRef.value?.applyFactorPreset(preset)
            // 消费后清理，避免重复回填
            localStorage.removeItem(`factor-preset-${presetId}`)
            ElMessage.success('已加载因子分析预设，请选择策略后执行回测')
          }
        } catch (e) {
          console.warn('[BacktestHub] Failed to parse factor preset:', e)
        }
      }

      // 路径2: query params（因子合成"导出到回测"）
      const factorNames = route.query.factorNames as string | undefined
      const symbol = route.query.symbol as string | undefined
      const period = route.query.period as string | undefined
      const weights = route.query.weights as string | undefined
      if (factorNames) {
        backtestConfigRef.value?.applyFactorPreset({
          type: 'composition',
          factors: factorNames.split(','),
          symbol: symbol || undefined,
          period: period || undefined,
          weights: weights || undefined
        })
        ElMessage.success('已加载因子合成预设，请选择策略后执行回测')
      }

      // 路径3: 策略一键回测（P0-2 新增）
      const fromStrategy = route.query.fromStrategy as string | undefined
      if (fromStrategy) {
        ElMessage.success('已加载策略，请确认回测参数后执行')
      }
    })

    // ── 监听策略一键回测事件（P0-2 新增）────────────────────
    quantEventBus.on('strategySentToBacktest', (payload) => {
      nextTick(() => {
        ElMessage.success(`已加载策略: ${payload.strategyName || payload.strategyId}`)
        if (payload.backtestParams) {
          sharedStore.updateSharedBacktestParams({
            startDate: payload.backtestParams.startDate || sharedBacktestParams.value.startDate,
            endDate: payload.backtestParams.endDate || sharedBacktestParams.value.endDate,
            initialCapital:
              payload.backtestParams.initialCapital ?? sharedBacktestParams.value.initialCapital,
            period: payload.backtestParams.period || sharedBacktestParams.value.period
          })
        }
      })
    })
  })
</script>

<style lang="scss">
  @use '../quant-common';
  @use './styles/tokens';
  @use './styles/tab-containers';
  @use './styles/asset-switcher';
  @use './styles/result-tabs';
  @use './styles/dark-theme';
  @use './styles/responsive';
</style>
