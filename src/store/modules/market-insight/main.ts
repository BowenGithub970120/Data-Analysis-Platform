/**
 * Market Insight Pinia Store
 * 行情分析页：所有响应式状态集中管理
 *
 * 替代原 useInsightState composable 的 ref 状态管理，
 * 提供全局单例、持久化、跨组件共享能力。
 */
import { defineStore } from 'pinia'
import { ref, computed, watch } from 'vue'
import type {
  ForecastBiasReviewPreviewRow,
  ForecastIntervalPayload,
  ForecastVersionPayload,
  MarketInsightAvailableColumn,
  MarketInsightBackcastRow,
  MarketInsightChartRow,
  MarketInsightControls,
  MarketInsightForecastBreakdownRow,
  MarketInsightModelDetail,
  MarketInsightModelResultRow,
  MarketInsightRuntimeConfig,
  MarketInsightSeriesDecomposition,
  MarketInsightFeatureSchemaResponse,
  MarketInsightSummary,
  ModelDiagnosticsData,
  ModelDiagnosticsMap,
  BootstrapBandData,
  TopDownModelDetail,
  ReconciliationResult
} from '@/api/market/market-insight'
import {
  getMarketInsightAvailableColumns,
  getMarketInsightFeatureColumnSchema,
  getDiagnosticsBootstrap
} from '@/api/market/market-insight'
import { getModelResultsHistory } from '@/api/market/market-insight'
import { loadUserState, saveUserState } from '@/api/market/market-insight-state'

export const useMarketInsightStore = defineStore(
  'marketInsight',
  () => {
    // ── UI 状态 ────────────────────────────────────────────────────
    const loading = ref(false)
    const savingVersion = ref(false)
    const deletingVersionId = ref('')
    const savingRuntimeConfig = ref(false)
    const activeSection = ref<'overview' | 'diagnostic'>('overview')
    const forecastDrawerVisible = ref(false)
    const seasonalDrawerVisible = ref(false)
    const settingsPanelVisible = ref(false)
    const versionDialogVisible = ref(false)

    // ── 参数控制 ────────────────────────────────────────────────────
    const modelMode = ref('自动优选')
    // chartShowFittedLines 统一控制拟合线+预测带（替代旧的 chartShowForecastBand）
    const chartShowFittedLines = ref(true)
    const chartShowCountryShare = ref(true)
    const chartFocus = ref<'total' | 'structure'>('total')
    const chartMetricMode = ref<'level' | 'share'>('level')
    const historyWindow = ref(18)
    const targetMonth = ref('')
    const forecastHorizon = ref(1)
    const selectedBackcastTargets = ref<string[]>([])
    const seasonalPeriod = ref(12)
    const seasonalModel = ref<'additive' | 'multiplicative'>('additive')

    // ── MAPE 评估参数 ────────────────────────────────────────────
    const mapeDecayEnabled = ref(true)
    const mapeDecayRate = ref(0.85)
    const mapeSegmentWindows = ref<number[]>([3, 6])
    const mapeShowTrendSignal = ref(true)

    // ── 模型核心参数（影响预测值）────────────────────────────────────
    const residualCorrectionEnabled = ref(true)
    const ensembleMaxModels = ref(4)

    // ── 因子分析参数 ──────────────────────────────────────────────
    const factorMethod = ref<'pca' | 'famd'>('pca')
    const factorNComponents = ref(3)
    const factorRotation = ref<'none' | 'varimax'>('varimax')

    // ── Bottom-Up 汇总策略 ───────────────────────────────────────
    const bottomUpAggregation = ref<'sum' | 'weighted_avg'>('sum')

    // ── 可选列表 ────────────────────────────────────────────────────
    const availableHistoryWindows = ref<number[]>([12, 18, 24, 36, 48])
    const availableTargetMonths = ref<string[]>([])
    const availableBackcastMonths = ref<string[]>([])
    const availableSeasonalPeriods = ref<number[]>([3, 6, 12])
    const availableSeasonalModels = ref<
      Array<{ label: string; value: 'additive' | 'multiplicative' }>
    >([])
    const availableModels = ref<Array<{ label: string; value: string }>>([])

    // ── 模型开关：仅启用的模型参与 backtest ────────────────────
    // 关键设计：默认空数组代表「运行全部注册模型」。
    //   - 后端 choose_candidate_models 在 enabled_models=None 时会跑所有 eligible 模型
    //   - 用户在设置面板勾选部分模型 → store.enabledModels 会被同步成勾选子集
    //   - 这样新用户首次训练即可看到 15 个模型的完整结果（ARIMA 族不再被默认排除）
    // 历史回退：旧版本默认只跑 6 个轻量模型，导致 ARIMA/SARIMA/ARIMAX/SARIMAX
    //         及重型模型（XGBoost、混合集成等）一直不出现在缓存中。
    const enabledModels = ref<string[]>([])

    // ── 分国模型配置：country_key → {model_mode, enabled_models, model_params, optimize} ────
    const countryModels = ref<
      Record<
        string,
        {
          model_mode: string
          enabled_models?: string[]
          model_params?: Record<string, any>
          optimize?: boolean
        }
      >
    >({})

    // 自动发现新模型并补充到 enabledModels 缓存中
    // 当用户的 enabledModels 不为空且非全选时，若 availableModels 出现了 enabledModels 中未包含的新模型，将其自动补全进去。
    // 这样可避免新注册的 ARIMA 族等模型被旧的持久化缓存静默过滤掉。
    watch(
      () => availableModels.value,
      (models) => {
        if (enabledModels.value.length > 0 && Array.isArray(models)) {
          const existingKeys = new Set(enabledModels.value)
          const newKeys = models
            .map((m: any) => (typeof m === 'string' ? m : m.value))
            .filter((k: string) => k && !existingKeys.has(k))

          if (newKeys.length > 0) {
            enabledModels.value.push(...newKeys)
          }
        }
      },
      { immediate: true, deep: true }
    )

    // ── 训练状态标识 ──────────────────────────────────────────────
    const trainingActive = ref(false)
    const loadingText = ref('正在加载数据…')

    // ── 配置 / 报告数据 ────────────────────────────────────────────
    const runtimeConfig = ref<MarketInsightRuntimeConfig | null>(null)
    const summary = ref<MarketInsightSummary | null>(null)
    const insightControls = ref<MarketInsightControls | null>(null)
    const forecastInterval = ref<ForecastIntervalPayload | null>(null)
    const forecastVersion = ref<ForecastVersionPayload | null>(null)
    const forecastVersionList = ref<ForecastVersionPayload[]>([])
    const biasReviewPreview = ref<ForecastBiasReviewPreviewRow[]>([])
    const backcastRows = ref<MarketInsightBackcastRow[]>([])
    const forecastTimelineRows = ref<MarketInsightForecastBreakdownRow[]>([])
    const totalSeriesRows = ref<MarketInsightChartRow[]>([])
    const countryStructureRows = ref<MarketInsightChartRow[]>([])
    const seasonalDecompositionMap = ref<
      Record<string, MarketInsightSeriesDecomposition | undefined>
    >({})
    const selectedSeasonalSeries = ref<string[]>([])

    // ── 每模型训练结果（key = model_key 英文，按模型持久化）────────
    const modelResults = ref<Record<string, MarketInsightModelResultRow>>({})
    // ── 每模型详细结果（预测值 + 指标 + 国别，供免训练切换）────────
    const modelDetailMap = ref<Record<string, MarketInsightModelDetail>>({})

    // ── 模型诊断图表数据 ──────────────────────────────────────────
    const modelDiagnostics = ref<ModelDiagnosticsData | null>(null)

    // ── 分国深度诊断：country_label → 诊断图表数据（直方图/ACF/PACF/相空间）──
    const countryDiagnosticsMap = ref<Record<string, ModelDiagnosticsData>>({})
    // ── 所有模型评估结果（诊断Tab对比用）────────────────────────────
    const countryAllModelsMap = ref<Record<string, any[]>>({})

    // ── 分国预测结果 ─────────────────────────────────────────────
    const countryModelDetailMap = ref<
      Record<string, import('@/api/market/market-insight').CountryModelDetail>
    >({})
    const bottomUpTotalForecast = ref<number | null>(null)
    const bottomUpTotalTimeline = ref<number[]>([])

    // ── Top-Down 基准参照 ─────────────────────────────────────────
    const topDownTotalForecast = ref<number | null>(null)
    const topDownTotalTimeline = ref<number[]>([])
    const topDownModelDetail = ref<TopDownModelDetail | null>(null)

    // ── 层次调和 ──────────────────────────────────────────────────
    /** 当前选中的调和算法 */
    const reconciliationAlgorithm = ref<'proportional' | 'ols' | 'mint'>('ols')
    /** 调和结果映射 */
    const reconciliationResults = ref<Record<string, ReconciliationResult> | null>(null)

    // 分国预测进度（训练中实时更新）
    const countryProgress = ref<{ finished: number; total: number; current: string } | null>(null)

    const diagnosticsBootstrap = ref<BootstrapBandData | null>(null)
    const diagnosticsBootstrapLoading = ref(false)

    // ── 多模型诊断视图：modelKey → 该模型完整诊断数据 ─────────────
    // 后端 result_builder.py 已经为每个 enabled 模型都算了 model_diagnostics
    // 并塞进 modelDetailMap[modelKey].model_diagnostics。这里派生一个 map
    // 供诊断 tab 同时展示所有模型的训练结果（不受「选择模型」限制）。
    const modelDiagnosticsMap = computed<ModelDiagnosticsMap>(() => {
      const result: ModelDiagnosticsMap = {}
      for (const [key, detail] of Object.entries(modelDetailMap.value)) {
        if (detail?.model_diagnostics) {
          result[key] = detail.model_diagnostics
        }
      }
      return result
    })

    // ── 从缓存切换展示模型（不触发训练）────────────────────
    // 后端 result_builder.py 现在对每个 enabled 模型都缓存了完整数据：
    //   forecast_interval / forecast_timeline_rows / total_line_rows /
    //   country_line_rows / model_diagnostics
    // 所以切模型时只需从 modelDetailMap[modelKey] 一把拉出来覆盖 store，
    // 然后 refreshCharts 触发图表重绘即可，整个过程 ~10ms，不调 /report 不重训。
    const switchDisplayedModel = async (modelKey: string) => {
      const detail = modelDetailMap.value[modelKey]
      if (!detail || !summary.value) return
      diagnosticsBootstrap.value = null
      // 找到该模型在 modelResults 中的行，同步切换「核心指标快览」里的样本量/特征数等
      const newMetrics = {
        ...summary.value.selected_model_metrics,
        mape: detail.metrics.mape ?? summary.value.selected_model_metrics.mape,
        mae: detail.metrics.mae ?? summary.value.selected_model_metrics.mae,
        rmse: detail.metrics.rmse ?? summary.value.selected_model_metrics.rmse
      }
      summary.value = {
        ...summary.value,
        selected_model: detail.model_name,
        total_forecast: detail.forecast_value,
        selected_model_metrics: newMetrics,
        country_forecast: detail.country_forecast
      }
      // 同步把 modelResults 中当前选中行也切到新模型（避免「核心指标快览」残留旧模型的数据）
      // modelResults 是 Record<model_key, ModelRow>，不是数组，需要 Object.entries 处理
      if (detail.model_name) {
        const _nextEntries = Object.entries(modelResults.value).map(([k, row]) =>
          row.model_name === detail.model_name
            ? [
                k,
                {
                  ...row,
                  mape: newMetrics.mape,
                  mae: newMetrics.mae,
                  rmse: newMetrics.rmse,
                  backtest_mbe: (detail.metrics as { mbe?: number | null }).mbe ?? row.backtest_mbe,
                  backtest_peak_deviation:
                    (detail.metrics as { peak_deviation?: number | null }).peak_deviation ??
                    row.backtest_peak_deviation
                }
              ]
            : [k, row]
        )
        modelResults.value = Object.fromEntries(_nextEntries)
      }
      // ── 关键：把后端为该模型缓存的全套展示数据灌进 store ──
      // 这几个字段原来只在「主模型」上算一份，切模型时不动 → 图表/区间会停留在旧模型上
      if (detail.forecast_interval) {
        forecastInterval.value = detail.forecast_interval as ForecastIntervalPayload
      }
      if (Array.isArray(detail.forecast_timeline_rows) && detail.forecast_timeline_rows.length) {
        forecastTimelineRows.value =
          detail.forecast_timeline_rows as unknown as MarketInsightForecastBreakdownRow[]
      }
      if (Array.isArray(detail.total_line_rows) && detail.total_line_rows.length) {
        totalSeriesRows.value = detail.total_line_rows as unknown as MarketInsightChartRow[]
      }
      if (Array.isArray(detail.country_line_rows) && detail.country_line_rows.length) {
        countryStructureRows.value = detail.country_line_rows as unknown as MarketInsightChartRow[]
      }
      if (detail.model_diagnostics) {
        modelDiagnostics.value = detail.model_diagnostics
      }
      // 立即把 summary 同步到后端 user-state，避免 2s debounce 期间刷新导致旧 summary 回退
      // (watch 仍会再触发一次冗余保存，但这是无害的；关键是即时落盘)
      saveUserState({
        summary: summary.value,
        modelDetailMap: modelDetailMap.value,
        modelResults: modelResults.value,
        forecastInterval: forecastInterval.value,
        forecastTimelineRows: forecastTimelineRows.value,
        totalSeriesRows: totalSeriesRows.value,
        countryStructureRows: countryStructureRows.value,
        modelDiagnostics: modelDiagnostics.value,
        reconciliationAlgorithm: reconciliationAlgorithm.value
      } as unknown as Record<string, unknown>).catch(() => {
        /* 后端不可用时静默忽略 */
      })
    }

    // ── P2: 异步加载 Bootstrap 置信区间 ──────────────────────────
    const loadBootstrap = async (modelKey: string, horizon: number, nIterations: number = 200) => {
      if (diagnosticsBootstrapLoading.value) return
      diagnosticsBootstrapLoading.value = true
      try {
        const { data, error } = await getDiagnosticsBootstrap({
          model_key: modelKey,
          horizon,
          n_iterations: nIterations
        })
        if (error) {
          console.warn('[market-insight] loadBootstrap 失败:', error)
          return
        }
        diagnosticsBootstrap.value = data
      } catch (err) {
        console.error('[market-insight] loadBootstrap 异常:', err)
      } finally {
        diagnosticsBootstrapLoading.value = false
      }
    }

    // ── 数据源配置 ────────────────────────────────────────────────────
    const availableColumns = ref<MarketInsightAvailableColumn[]>([])
    const featureColumnSchema = ref<MarketInsightFeatureSchemaResponse | null>(null)

    // ── 标志位辅助 ──────────────────────────────────────────────────
    let _suppressTargetMonthWatch = false
    const getSuppressFlag = () => _suppressTargetMonthWatch
    const setSuppressFlag = (val: boolean) => {
      _suppressTargetMonthWatch = val
    }

    // ── 加载可用特征列（preset 模式）─────────────────────────────────
    const loadAvailableColumns = async () => {
      if (availableColumns.value.length > 0) return // 已加载则跳过
      const { data, error } = await getMarketInsightAvailableColumns()
      if (error) {
        console.error('[market-insight] 加载可用特征列失败:', error)
        return
      }
      availableColumns.value = data ?? []
    }

    const loadFeatureColumnSchema = async (forceRefresh = false) => {
      if (!forceRefresh && featureColumnSchema.value?.feature_tree?.length) return
      const { data, error } = await getMarketInsightFeatureColumnSchema()
      if (error) {
        console.error('[market-insight] 加载特征列 schema 失败:', error)
        return
      }
      featureColumnSchema.value = data
    }

    // ── 一次性迁移：从后端 DB 拉取历史训练结果到 localStorage ──
    let _modelResultsSeeded = false
    const seedModelResults = async () => {
      if (_modelResultsSeeded || Object.keys(modelResults.value).length > 0) return
      _modelResultsSeeded = true
      try {
        const { data, error } = await getModelResultsHistory()
        if (error || !data) return
        modelResults.value = data
      } catch (error: unknown) {
        console.error('[main->seedModelResults] error:', error)
        // 静默失败，不影响页面
      }
    }

    // ── 后端同步：训练结果变更时自动保存（替代 localStorage 持久化）────
    let _syncTimer: ReturnType<typeof setTimeout> | null = null
    const _syncFields = [
      summary,
      backcastRows,
      forecastTimelineRows,
      totalSeriesRows,
      countryStructureRows,
      seasonalDecompositionMap,
      forecastInterval,
      biasReviewPreview,
      modelResults,
      modelDetailMap,
      modelDiagnostics,
      insightControls,
      availableModels
    ] as const
    watch(
      _syncFields,
      () => {
        if (_syncTimer) clearTimeout(_syncTimer)
        _syncTimer = setTimeout(() => {
          saveUserState({
            summary,
            backcastRows,
            forecastTimelineRows,
            totalSeriesRows,
            countryStructureRows,
            seasonalDecompositionMap,
            forecastInterval,
            biasReviewPreview,
            modelResults,
            modelDetailMap,
            modelDiagnostics,
            insightControls,
            availableModels,
            reconciliationAlgorithm
          } as unknown as Record<string, unknown>).catch(() => {})
        }, 2000)
      },
      { deep: true }
    )

    return {
      // UI
      loading,
      loadingText,
      savingVersion,
      deletingVersionId,
      savingRuntimeConfig,
      activeSection,
      forecastDrawerVisible,
      seasonalDrawerVisible,
      settingsPanelVisible,
      versionDialogVisible,
      // 参数
      modelMode,
      chartShowFittedLines,
      chartShowCountryShare,
      chartFocus,
      chartMetricMode,
      historyWindow,
      targetMonth,
      forecastHorizon,
      selectedBackcastTargets,
      seasonalPeriod,
      seasonalModel,
      // MAPE 评估参数
      mapeDecayEnabled,
      mapeDecayRate,
      mapeSegmentWindows,
      mapeShowTrendSignal,
      // 模型核心参数
      residualCorrectionEnabled,
      ensembleMaxModels,
      // 因子分析参数
      factorMethod,
      factorNComponents,
      factorRotation,
      // Bottom-Up
      bottomUpAggregation,
      // 可选列表
      availableHistoryWindows,
      availableTargetMonths,
      availableBackcastMonths,
      availableSeasonalPeriods,
      availableSeasonalModels,
      availableModels,
      enabledModels,
      trainingActive,
      // 数据
      runtimeConfig,
      summary,
      insightControls,
      forecastInterval,
      forecastVersion,
      forecastVersionList,
      biasReviewPreview,
      backcastRows,
      forecastTimelineRows,
      totalSeriesRows,
      countryStructureRows,
      seasonalDecompositionMap,
      selectedSeasonalSeries,
      modelResults,
      modelDetailMap,
      // 诊断图表
      modelDiagnostics,
      modelDiagnosticsMap,
      countryDiagnosticsMap,
      countryAllModelsMap,
      // 分国预测
      countryModels,
      countryModelDetailMap,
      bottomUpTotalForecast,
      bottomUpTotalTimeline,
      // Top-Down 基准参照
      topDownTotalForecast,
      topDownTotalTimeline,
      topDownModelDetail,
      // 层次调和
      reconciliationAlgorithm,
      reconciliationResults,
      countryProgress,
      diagnosticsBootstrap,
      diagnosticsBootstrapLoading,
      loadBootstrap,
      // 数据源配置
      availableColumns,
      featureColumnSchema,
      loadAvailableColumns,
      loadFeatureColumnSchema,
      seedModelResults,
      switchDisplayedModel,
      // 标志位辅助

      // ── 后端同步：训练结果自动保存（替代 localStorage）─────────────
      syncToBackend() {
        const payload: Record<string, unknown> = {}
        const RESULT_FIELDS = [
          'summary',
          'backcastRows',
          'forecastTimelineRows',
          'totalSeriesRows',
          'countryStructureRows',
          'seasonalDecompositionMap',
          'forecastInterval',
          'biasReviewPreview',
          'modelResults',
          'modelDetailMap',
          'modelDiagnostics',
          'insightControls',
          'availableModels',
          'countryModelDetailMap',
          'countryDiagnosticsMap',
          'bottomUpTotalForecast',
          'bottomUpTotalTimeline',
          'topDownTotalForecast',
          'topDownTotalTimeline',
          'topDownModelDetail',
          'reconciliationResults',
          'reconciliationAlgorithm'
        ]
        for (const key of RESULT_FIELDS) {
          payload[key] = (this as any)[key]
        }
        saveUserState(payload).catch(() => {
          /* 后端不可用时静默忽略 */
        })
      },
      getSuppressFlag,
      setSuppressFlag
    }
  },
  {
    persist: {
      pick: [
        'activeSection',
        'modelMode',
        'historyWindow',
        'forecastHorizon',
        'runtimeConfig',
        'seasonalPeriod',
        'seasonalModel',
        'chartShowFittedLines',
        'chartShowCountryShare',
        'selectedSeasonalSeries',
        'mapeDecayEnabled',
        'mapeDecayRate',
        'mapeSegmentWindows',
        'mapeShowTrendSignal',
        'residualCorrectionEnabled',
        'ensembleMaxModels',
        'factorMethod',
        'factorNComponents',
        'factorRotation',
        'bottomUpAggregation',
        'enabledModels',
        'countryModels',
        // ── 训练结果持久化（刷新页面不丢失）──────────────
        'summary',
        'backcastRows',
        'forecastTimelineRows',
        'totalSeriesRows',
        'countryStructureRows',
        'seasonalDecompositionMap',
        'forecastInterval',
        'biasReviewPreview',
        'modelResults',
        'modelDetailMap',
        'modelDiagnostics',
        'insightControls',
        'availableModels',
        'countryModelDetailMap',
        'countryDiagnosticsMap',
        'bottomUpTotalForecast',
        'bottomUpTotalTimeline',
        'topDownTotalForecast',
        'topDownTotalTimeline',
        'topDownModelDetail',
        'reconciliationResults',
        'reconciliationAlgorithm'
      ],
      afterHydrate(ctx: any) {
        // 一次性迁移：旧用户 localStorage 可能缓存了 mapeDecayEnabled=false（旧默认值）
        // 新默认值为 true，与 DB 配置 market_insight_config.json 一致
        if ((ctx.store as any).mapeDecayEnabled === false) {
          ;(ctx.store as any).mapeDecayEnabled = true
        }
        // 迁移：旧用户可能缓存了废弃的 'structure' Tab
        if ((ctx.store as any).activeSection === 'structure') {
          ;(ctx.store as any).activeSection = 'overview'
        }
        // 从后端加载训练结果（user-state）
        // ── 关键：smart merge，不要无脑覆盖 localStorage 中已有的「用户最新选择」 ──
        // 之前无脑 `store[key] = remote[key]` 会把刚被 switchDisplayedModel 切到新模型的
        // summary / modelMode 全部回退到 user-state 中的旧值（user-state 走 watch + 2s debounce，
        // 刚切完还没落盘）。
        // 规则：
        //   ① 刷新场景：localStorage 已有用户最新值（对象/数组非空）→ 不被 user-state 覆盖 ✓
        //   ② 新设备场景：localStorage 是默认空值（null/空对象/空数组）→ 用 user-state 初始化 ✓
        loadUserState()
          .then((remote) => {
            if (remote && Object.keys(remote).length > 0) {
              const store = ctx.store as any
              // 深度判定：insightControls / modelResults 这种「顶层非空但核心字段空」
              // 的脏状态，merge 时也要用后端 user-state 覆盖（不然后端有数据也拉不回）
              const isFieldShallowEmpty = (v: unknown) =>
                v === undefined ||
                v === null ||
                (Array.isArray(v) && v.length === 0) ||
                (typeof v === 'object' &&
                  !Array.isArray(v) &&
                  Object.keys(v as object).length === 0)
              const isCurrentEffectivelyEmpty = (key: string, current: unknown) => {
                if (isFieldShallowEmpty(current)) return true
                if (key === 'insightControls' && current && typeof current === 'object') {
                  const c = current as { model_recommendations?: unknown[] }
                  return isFieldShallowEmpty(c.model_recommendations)
                }
                if (key === 'modelResults' && current && typeof current === 'object') {
                  const keys = Object.keys(current as object)
                  if (keys.length === 0) return true
                  return keys.every((k) =>
                    isFieldShallowEmpty((current as Record<string, unknown>)[k])
                  )
                }
                return false
              }
              // ── 训练结果类字段：后端 user-state 始终是权威数据源，不受 smart merge 保护 ──
              // 否则用户更改 historyWindow 重新训练后，后端返回 48 期数据，但 localStorage
              // 仍保留旧训练的 24 期数据，afterRestore 的 smart merge 会拒绝覆盖，导致图表
              // 始终显示旧数据，训练结果看起来"没有生效"。
              const TRAINING_RESULT_KEYS = new Set([
                'totalSeriesRows',
                'forecastTimelineRows',
                'countryStructureRows',
                'modelDetailMap',
                'modelResults',
                'summary',
                'forecastInterval',
                'forecastVersion',
                'forecastVersionList',
                'biasReviewPreview',
                'backcastRows',
                'seasonalDecompositionMap',
                'insightControls',
                'availableHistoryWindows',
                'availableSeasonalPeriods',
                'availableSeasonalModels',
                'availableModels',
                'countryModelDetailMap',
                'countryDiagnosticsMap',
                'bottomUpTotalForecast',
                'bottomUpTotalTimeline',
                'topDownTotalForecast',
                'topDownTotalTimeline',
                'topDownModelDetail',
                'reconciliationResults',
                'reconciliationAlgorithm',
                'last_trained_at',
                'last_trained_params'
              ])
              for (const [key, val] of Object.entries(remote)) {
                if (val === undefined || val === null) continue
                const current = store[key]
                if (TRAINING_RESULT_KEYS.has(key) || isCurrentEffectivelyEmpty(key, current)) {
                  store[key] = val
                }
              }

              // ── 同步 historyWindow：从 insightControls / last_trained_params 恢复 ──
              // store.historyWindow 默认 18，若不从后端同步，刷新后图表 dataZoom
              // 仍按 18 计算窗口，即使用户设了 48 并重新训练。
              const remoteHw =
                (store.insightControls as any)?.history_window ||
                (store.last_trained_params as any)?.history_window
              if (remoteHw && remoteHw > 0) {
                store.historyWindow = remoteHw
              }

              // 自动发现新模型并补充到 enabledModels 缓存中
              if (
                store.enabledModels &&
                store.enabledModels.length > 0 &&
                store.availableModels &&
                Array.isArray(store.availableModels)
              ) {
                const existingKeys = new Set(store.enabledModels)
                const newKeys = store.availableModels
                  .map((m: any) => (typeof m === 'string' ? m : m.value))
                  .filter((k: string) => k && !existingKeys.has(k))
                if (newKeys.length > 0) {
                  store.enabledModels.push(...newKeys)
                }
              }
            }
          })
          .catch(() => {
            /* 后端不可用时静默回退到 localStorage */
          })
      }
    }
  }
)
