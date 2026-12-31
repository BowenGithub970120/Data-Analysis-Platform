<template>
  <div class="backtest-hub quant-page art-full-height animate-slide-up">
    <PageHeader v-bind="header" :data-source="headerDataSource">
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
      <AuthButton
        explain
        size="small"
        text
        type="primary"
        action="save-template"
        @click="templateManager.openSaveDialog()"
      >
        <i class="ri-save-line"></i> 保存为模板
      </AuthButton>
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
      <!-- 单一决策首屏：结论 → 准入依据 → 下一步 -->
      <div class="bh-results__hero">
        <div class="bh-results__heading">
          <h2 class="bh-results__title">
            <i class="ri-bar-chart-grouped-line"></i>
            结果与下一步
          </h2>
          <div class="bh-results__verdict" role="status" aria-live="polite">
            <span
              v-if="heroVerdict.showCode"
              class="bh-results__code"
              :class="`is-${heroVerdict.cls}`"
              >{{ heroVerdict.code }}</span
            >
            <strong class="bh-results__conclusion">{{ heroVerdict.headline }}</strong>
          </div>
          <p
            v-for="(line, index) in heroVerdict.details"
            :key="index"
            class="bh-results__detail"
            :class="{ 'is-error': line.isError }"
          >
            {{ line.text }}
          </p>
          <div v-if="basisChips.length" class="bh-results__basis" aria-label="准入结论依据">
            <span
              v-for="chip in basisChips"
              :key="chip.text"
              class="bh-results__basis-chip"
              :class="chip.cls"
              >{{ chip.text }}</span
            >
          </div>
          <div class="bh-results__source">
            <span>{{ resultSourceText }}</span>
            <span>{{ latestBacktestResult?.strategyName || selectedStrategy?.name || '—' }}</span>
            <span>{{ latestBacktestResult?.stockCode || '—' }}</span>
            <span
              >{{ latestBacktestResult?.startDate || '—' }} ~
              {{ latestBacktestResult?.endDate || '—' }}</span
            >
          </div>
        </div>
        <BacktestResultActions
          :has-eval-data="hasEvalData"
          :has-any-result="hasAnyResult"
          :gate="gate"
          :status="heroVerdict.status"
          :disabled-reason="disabledReason"
          :is-batch="isBatch"
          :batch-count="batchResultList.length"
          :latest-failure-reason="latestFailureReason"
          @go-to-forward="handleGoToForward"
          @go-to-paper-trade="goToPaperTrade"
          @deploy-to-live="handleDeployToLive"
          @open-factor-workspace="openFactorWorkspace"
          @show-compare="handleShowCompare"
          @add-to-compare="handleAddToCompare"
          @tearsheet="handleOpenTearSheet"
          @export-eval-data="exportEvalData"
          @export-performance-report="exportPerformanceReport"
          @export-full-analysis-report="exportFullAnalysisReport"
          @export-remote-report="handleExportRemoteReport"
        />
      </div>

      <ResultKpiStrip
        v-if="hasAnyResult && !latestFailureReason && batchResultList.length <= 1"
        :kpis="kpis"
      />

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

      <div
        v-else
        :id="`bh-result-panel-${activeResultTab}`"
        role="tabpanel"
        :aria-labelledby="`bh-result-tab-${activeResultTab}`"
        tabindex="0"
      >
        <BacktestResultTabs
          :active-tab="activeResultTab"
          :tabs="resultTabs"
          @update:active-tab="handleResultTabChange"
        />

        <OverviewTab
          v-if="activeResultTab === 'overview'"
          :latest-backtest-result="latestBacktestResult"
          :last-run-summary="lastRunSummary"
          :latest-task-failure-list="latestTaskFailureList"
          :latest-failure-hint="latestFailureHint"
          :visualization-series="visualizationSeries"
          :equity-compare-chart-data="equityCompareChartData"
          :trade-signal-kline="tradeSignalKline"
          :trade-signal-trades="tradeSignalTrades"
        />
        <EvaluationTab
          v-if="activeResultTab === 'evaluation'"
          ref="evaluationTabRef"
          :latest-backtest-result="latestBacktestResult"
          :monthly-return-rows="monthlyReturnRows"
          :month-columns="monthColumns"
          :monthly-heatmap-rows="monthlyHeatmapRows"
          :format-percent="formatPercent"
          :get-monthly-cell-class="getMonthlyCellClass"
          :format-percent-cell="formatPercentCell"
          :yearly-summary-rows="yearlySummaryRows"
          :normalize-backtrader-result="normalizeBacktraderResultProp"
          :initial-capital="sharedBacktestParams.initialCapital ?? 100000"
        />
        <!-- 风险与交易（合并 Tab：风险指标与交易行为共用同一份结果） -->
        <div v-if="activeResultTab === 'risk'" class="bh-tab-merge bh-tab-merge--risk-trade">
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
        </div>

        <!-- 进阶分析（参数优化 / 单次对比 / 前向测试） -->
        <div v-if="activeResultTab === 'advanced'" class="bh-tab-stack bh-tab-stack--optimization">
          <div class="bh-advanced-switch">
            <el-segmented v-model="advancedView" :options="advancedOptions" />
          </div>
          <OptimizationPanel
            v-if="advancedView === 'optimization'"
            :optimizer="optimizer"
            @rerun-optimization-result="rerunOptimizationResult"
          />
          <ComparisonPanel v-else-if="advancedView === 'comparison'" />
          <ForwardTestPanel
            v-else
            :strategy-id="selectedStrategyId"
            :strategy-name="selectedStrategy?.name"
            :latest-result="latestBacktestResult"
            :initial-capital="sharedBacktestParams.initialCapital"
          />
        </div>
      </div>

      <p class="bh-results__disclaimer">回测结果仅供研究参考，不代表未来真实收益</p>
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
  import { quantPageHeaderProps } from '@/views/quant-analysis/page-config'
  import { resolveDataSourceState } from './composables/dataSourceLabel'
  const header = quantPageHeaderProps('backtest')
  defineOptions({ name: 'QuantBacktest' })

  interface BacktestConfigInstance {
    applyFactorPreset: (preset: unknown) => void
  }
  import { computed, onMounted, ref, nextTick, watch, onBeforeUnmount } from 'vue'
  import { useRouter, useRoute } from 'vue-router'
  import { useQuantDataSourceStore } from '@/store/modules/quant-datasource'
  import { useQuantBacktestStore } from '@/store/modules/quant-backtest'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import { quantEventBus } from '@/store/modules/quant-event-bus'
  import type { BacktestRequest } from '@/api/quant/backtrader'
  import type { AssetType, DataSource } from '@/types/quant-analysis'
  import type { BacktestResult } from '@/types/quant-analysis'
  // 组件
  import BacktestHistory from '@/components/quant-analysis/BacktestHistory.vue'
  import BacktestConfig from '@/components/quant-analysis/BacktestConfigWrap.vue'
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
  import ResultKpiStrip from './components/ResultKpiStrip.vue'
  import { useBacktestGate } from './composables/useBacktestGate'
  import { useBacktestHero } from './composables/useBacktestHero'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import PageHeader from '../components/PageHeader.vue'
  import { canAccessTrading, QUANT_TRADING_DENIED_MSG } from '../quant-common'
  // composables
  import { useBacktestDataSource } from './composables/useBacktestDataSource'
  import { useBacktestExecution, mapStrategyAsset } from './composables/useBacktestExecution'
  import { useBacktestMetrics } from './composables/useBacktestMetrics'
  import { formatPercent } from '@/utils/format'
  import { useBacktestCharts } from './composables/useBacktestCharts'
  import { useBacktestOptimizer } from './composables/useBacktestOptimizer'
  import { useBacktestExport } from './composables/useBacktestExport'
  import { useBacktestTemplates } from './composables/useBacktestTemplates'
  import { useBacktestSummary } from './composables/useBacktestSummary'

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
  const activeResultTab = ref<'overview' | 'evaluation' | 'risk' | 'advanced'>('overview')
  // 进阶分析内部的二级切换
  const advancedView = ref<'optimization' | 'comparison' | 'forward'>('optimization')
  const advancedOptions = [
    { label: '参数优化', value: 'optimization' },
    { label: '单次对比', value: 'comparison' },
    { label: '前向测试', value: 'forward' }
  ]
  const backtestConfigRef = ref<BacktestConfigInstance | null>(null)
  const evaluationTabRef = ref<{ openTearSheet: () => void } | null>(null)

  // ── 数据 & 资产类型 ─────────────────────────────────────────
  const dataSource = useBacktestDataSource()
  const {
    assetTypes,
    activeAsset,
    currentAssetMeta,
    localDataSource,
    dataSources,
    syncingSources,
    syncSourcesStatus
  } = dataSource

  const switchAsset = (key: string) => {
    dataSource.switchAsset(key as AssetType, () => {
      batchResultList.value = []
      tradeList.value = []
      optimizationResults.value = []
      optimizerPreview.value = []
      optimizationAppliedParams.value = null
      activeResultTab.value = 'overview'
    })
  }

  const switchDataSource = (key: string) => {
    dataSource.switchDataSource(key as DataSource, () => {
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

  /** V0.2：页头可信态按本次回测结果的真实来源覆盖配置基线 */
  const headerDataSource = computed(() =>
    resolveDataSourceState(latestResolvedDataSource.value, !!latestBacktestResult.value)
  )

  // 包装以匹配 EvaluationTab 的 prop 类型 (result: unknown, capital: number) => unknown
  const normalizeBacktraderResultProp = (result: unknown, capital: number): unknown =>
    normalizeBacktraderResult(result as Record<string, unknown> | null | undefined, capital)

  // ── 指标计算 ──────────────────────────────────────────────────
  const metrics = useBacktestMetrics(
    latestBacktestResult,
    batchResultList,
    tradeList,
    sharedBacktestParams
  )
  const {
    safeEquityCurve,
    safeTimestamps,
    benchmarkEquityCurve,
    monthColumns,
    monthlyReturnRows,
    monthlyHeatmapRows,
    yearlySummaryRows,
    drawdownPeriods,
    riskExtensionCards,
    batchHeadline,
    tradeInsightCards,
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
    visualizationSeries,
    equityCompareChartData,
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
    optimizationResults,
    optimizationAppliedParams,
    optimizerPreview,
    optimizationSortedRows,
    optimizationScatterData,
    optimizationRobustnessScore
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
  const { exportEvalData, exportFullAnalysisReport, exportPerformanceReport } = exporter

  const handleExportCompare = () => exporter.exportCompareResults(compareResults.value)

  const templateManagerConfirmSave = (name: string) => {
    templateManager.saveName.value = name
    templateManager.confirmSave(sharedBacktestParams.value)
  }

  // ── 参数模板（P2-3 新增）──
  const selectedTemplateId = ref<string>('')
  const templateManager = useBacktestTemplates()
  const { templates, showSaveDialog: templateShowSaveDialog } = templateManager

  function onTemplateSelect(id: string) {
    if (!id) return
    const params = templateManager.applyTemplate(id)
    if (params && backtestConfigRef.value) {
      ElMessage.success('参数模板已加载')
    }
  }

  // ── 补充 computed（依赖多个 composable 的交叉状态）────────────
  const summary = useBacktestSummary({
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
    latestMeta,
    sharedBacktestParams,
    backtestConfigSnapshot,
    selectedStrategyId
  })

  const { resultSourceText, resultTabs } = summary

  // ── 单一准入判定 ──────────────────────────────────────────────
  const { gate, kpis } = useBacktestGate(latestBacktestResult)

  // ── 决策首屏：结论 → 准入依据 → 下一步（批量态只从 batchHeadline/batchResultList 派生）──
  const isBatch = computed(() => batchResultList.value.length > 1)
  const isCancelled = computed(
    () => latestTaskPanel.value?.status === 'cancelled' && !latestBacktestResult.value
  )
  const { heroVerdict, basisChips, disabledReason } = useBacktestHero({
    hasAnyResult,
    hasEvalData,
    isCancelled,
    isBatch,
    latestFailureReason,
    latestFailureHint,
    latestTaskStatusText,
    batchResultList,
    batchHeadline,
    gate
  })

  // ── P0 单一数据源 ─────────────────────────────────────────────
  // 页面内所有分析区块（OverView/Evaluation/风险面板/体检卡/诊断洞察）
  // 必须读同一份结果。历史回放或页面刷新时 latestBacktestResult 可能来自
  // 回测历史兜底，而共享 store 仍为空，导致风险分析等区块显示"暂无数据"。
  // 这里在结果变化时统一回填 store，保证两侧始终一致。
  watch(
    latestBacktestResult,
    (result) => {
      if (result && sharedStore.lastBacktestResult !== result) {
        sharedStore.setLastBacktestResult(result)
      }
    },
    { immediate: true }
  )

  const handleDeployToLive = () => {
    if (!canAccessTrading()) {
      ElMessage.warning(QUANT_TRADING_DENIED_MSG)
      return
    }
    router.push({
      path: '/quant-analysis/trading',
      query: { tab: 'live', strategy_id: selectedStrategyId.value, deploy: '1' }
    })
  }

  const handleExportRemoteReport = (format: string) => {
    exporter.exportRemoteReport(
      { latestResult: latestBacktestResult.value },
      format as 'json' | 'html' | 'excel' | 'pdf'
    )
  }

  const handleShowCompare = (results?: unknown[]) => {
    const list = (
      Array.isArray(results)
        ? results
        : latestBacktestResult.value
          ? [latestBacktestResult.value]
          : []
    ) as BacktestResult[]
    if (!list.length) return
    compareResults.value = list
    showCompareDialog.value = true
  }

  // ── 加入对比列表（调用 comparisonApi.create）──
  const handleAddToCompare = async () => {
    if (isBatch.value || !latestBacktestResult.value) return
    try {
      const { comparisonApi } = await import('@/api/quant/comparison')
      const taskId = latestBacktestResult.value.id || `bt_${Date.now()}`
      const strategyName = latestBacktestResult.value.strategyName || selectedStrategyId.value
      await comparisonApi.create({
        name: `${strategyName} - ${latestBacktestResult.value.stockCode || '回测'}`,
        backtest_task_ids: [String(taskId)],
        comparison_type: 'single'
      })
      ElMessage.success('已加入对比列表')
    } catch (error: unknown) {
      ElMessage.error(error instanceof Error ? error.message : '加入对比失败')
    }
  }

  // Tab 管理
  const ensureValidActiveResultTab = () => {
    const currentTab = resultTabs.value.find((tab) => tab.key === activeResultTab.value)
    if (currentTab && !currentTab.disabled) return
    const fallbackTab = resultTabs.value.find((tab) => !tab.disabled)
    activeResultTab.value = fallbackTab?.key || 'overview'
  }

  const handleGoToForward = () => {
    advancedView.value = 'forward'
    handleResultTabChange('advanced')
  }

  const handleOpenTearSheet = async () => {
    activeResultTab.value = 'evaluation'
    await nextTick()
    evaluationTabRef.value?.openTearSheet()
  }

  const handleResultTabChange = (key: string) => {
    const targetTab = resultTabs.value.find((tab) => tab.key === key)
    if (targetTab?.disabled) return
    activeResultTab.value = key as typeof activeResultTab.value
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

  // 快捷键（Alt+R 避免拦截浏览器刷新；Ctrl/Cmd+1..4 走统一的 Tab 切换）
  const handleKeydown = (e: KeyboardEvent) => {
    if (e.altKey && !e.ctrlKey && !e.metaKey && e.key.toLowerCase() === 'r') {
      e.preventDefault()
      if (sharedStore.lastBacktestResult) {
        focusResult(sharedStore.lastBacktestResult)
        handleStartBacktest()
        ElMessage.success('已回填最近一次回测，可直接重新执行')
      } else {
        ElMessage.info('请先完成一次回测后再使用快捷重跑')
      }
      return
    }
    if (e.ctrlKey || e.metaKey) {
      switch (e.key.toLowerCase()) {
        case 'k':
          e.preventDefault()
          showHistory.value = true
          break
        case '1':
        case '2':
        case '3':
        case '4': {
          e.preventDefault()
          if (!hasAnyResult.value || isBatch.value || latestFailureReason.value) {
            ElMessage.info('当前状态无分析视图可切换')
            return
          }
          const tabMap = ['overview', 'evaluation', 'risk', 'advanced'] as const
          const nextTab = tabMap[Number(e.key) - 1]
          handleResultTabChange(nextTab)
          break
        }
      }
    }
  }

  const handleStartBacktest = () => {
    showHistory.value = false
    document.querySelector('.bh-ops-row')?.scrollIntoView({ behavior: 'smooth' })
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
  watch(advancedView, () => {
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

  .bh-advanced-switch {
    display: flex;
    flex-wrap: wrap;
    gap: var(--qa-space-3);
    align-items: center;
    margin-bottom: var(--qa-space-3);
  }

  .bh-results__code {
    display: inline-flex;
    gap: var(--qa-space-1);
    align-items: center;
    height: 20px;
    padding: 0 var(--qa-space-2);
    font-family: var(--font-mono, monospace);
    font-size: var(--qa-font-xs);
    font-weight: 700;
    letter-spacing: 0.04em;
    vertical-align: middle;
    border: 1px solid var(--qa-border);
    border-radius: var(--radius-sm);

    &.is-wait {
      color: var(--qa-text-sub);
      border-color: var(--qa-border);
    }

    &.is-pass {
      color: var(--el-color-success);
      border-color: var(--el-color-success);
    }

    &.is-warn {
      color: var(--el-color-warning);
      border-color: var(--el-color-warning);
    }

    &.is-fail {
      color: var(--el-color-danger);
      border-color: var(--el-color-danger);
    }
  }

  .bh-results__code + .bh-results__conclusion::before {
    margin-right: var(--qa-space-2);
    color: var(--qa-border);
    content: '｜';
  }
</style>
