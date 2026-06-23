import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import dayjs from 'dayjs'
import { useMarketSktimeRepository } from '@/repositories/market-sktime'
import type {
  ForecastBiasReviewPayload,
  ForecastVersionPayload,
  SktimeAnalyzeResult,
  SktimeBacktestConfig,
  SktimeBacktestSummary,
  SktimeDecisionCards,
  SktimeDiagnosticsSummary,
  SktimeImpulseResult,
  SktimeLeaderboardRow,
  SktimeMultiModelResult,
  SktimePredictPoint,
  SktimePredictResult,
  SktimePreprocessPayload,
  SktimePreprocessResult,
  SktimeProjectSeriesPreview,
  SktimeProjectSourceStatus,
  SktimeScenarioGuidance,
  SktimeTaskResult,
  SktimeTrainPayload,
  SktimeTrainResult,
  SktimeVisualizeResult
} from '@/api/market/market-sktime'
import { useMarketSktimeDataStore } from './data'
import { useMarketSktimeModelStore } from './model'
import {
  type SktimeJsonValidation,
  parseExogenousText,
  collectNumericExogenousColumns,
  buildExogenousTemplate,
  validateExogenousText as _validateExogenousText,
  buildFutureTimestamp,
  resolveForecastHorizon
} from './execution-helpers'

export type { SktimeJsonValidation }

export const useMarketSktimeExecutionStore = defineStore(
  'marketSktimeExecution',
  () => {
    const repo = useMarketSktimeRepository()
    const dataStore = useMarketSktimeDataStore()
    const modelStore = useMarketSktimeModelStore()

    const loading = ref(false)
    const projectSeriesPreview = ref<SktimeProjectSeriesPreview | null>(null)
    const projectSourceStatus = ref<SktimeProjectSourceStatus | null>(null)
    const preprocessResult = ref<SktimePreprocessResult | null>(null)
    const trainResult = ref<SktimeTrainResult | null>(null)
    const predictionResult = ref<SktimePredictResult | null>(null)
    const visualResult = ref<SktimeVisualizeResult | null>(null)
    const analyzeResult = ref<SktimeAnalyzeResult | null>(null)
    const activeTask = ref<SktimeTaskResult<SktimeAnalyzeResult> | null>(null)
    const horizon = ref(6)
    const benchmarkModelKeys = ref<string[]>([])
    const multiSelectedModelKeys = ref<string[]>([])
    const leaderboard = ref<SktimeLeaderboardRow[]>([])
    const multiModelResults = ref<SktimeMultiModelResult[]>([])
    const scenarioGuidance = ref<SktimeScenarioGuidance | null>(null)
    const diagnostics = ref<SktimeDiagnosticsSummary | null>(null)
    const backtest = ref<SktimeBacktestSummary | null>(null)
    const backtestConfig = ref<SktimeBacktestConfig>({
      enabled: true,
      window_mode: 'expanding',
      horizon_mode: 'multi',
      window_size: null,
      step_size: 1,
      max_windows: 12
    })
    const decisionCards = ref<SktimeDecisionCards | null>(null)
    const seasonalDecomposition = ref<SktimeAnalyzeResult['seasonal_decomposition'] | null>(null)
    const versions = ref<ForecastVersionPayload[]>([])
    const biasReviews = ref<ForecastBiasReviewPayload[]>([])
    const scenarioSeasonalityOverride = ref<'auto' | 'on' | 'off'>('auto')
    const maxModelCount = ref(4)
    const autoApplyBestModel = ref(true)
    const autoTuneEnabled = ref(true)
    const leaderboardSortKey = ref<'mape' | 'rmse' | 'mae'>('mape')
    const showConfidenceInterval = ref(true)
    const showBenchmarkOverlay = ref(true)
    const preprocessFillMethod = ref<'ffill' | 'bfill' | 'interpolate' | 'zero'>('interpolate')
    const preprocessDifferenceOrder = ref(0)
    const exogenousText = ref('')
    const futureExogenousText = ref('')
    const impulseResult = ref<SktimeImpulseResult | null>(null)
    const impulseShockName = ref('需求冲击')
    const impulseShockType = ref<'level' | 'percent'>('percent')
    const impulseShockValue = ref(0.05)
    const impulseShockField = ref('')
    const impulseShockStrategy = ref<'all' | 'first' | 'front_n' | 'custom'>('all')
    const impulseFrontPeriods = ref(3)
    const impulseCustomPeriodsText = ref('')
    const targetDate = ref('')
    const targetForecastMode = ref<'auto' | 'historical' | 'future'>('auto')

    const previewProjectInput = async () => {
      if (dataStore.marketSource !== 'project') {
        projectSeriesPreview.value = null
        projectSourceStatus.value = null
        return { data: null, error: null }
      }
      const result = await repo.previewProject({
        source_key: dataStore.projectSource,
        field: dataStore.projectField,
        exogenous_fields: dataStore.projectExogenousFields,
        symbol: dataStore.projectSymbol,
        start_date: dataStore.marketStartDate,
        end_date: dataStore.marketEndDate,
        frequency: dataStore.marketFrequency
      })
      projectSeriesPreview.value = result.data?.preview || null
      projectSourceStatus.value = result.data?.source_status || null
      return result
    }

    const testProjectInputSource = async () => {
      if (dataStore.marketSource !== 'project' || !dataStore.projectSource.startsWith('quant:')) {
        projectSourceStatus.value = null
        return { data: null, error: null }
      }
      const result = await repo.testProjectSource({
        source_key: dataStore.projectSource,
        symbol: dataStore.projectSymbol
      })
      projectSourceStatus.value = result.data || null
      return result
    }

    // ── 外生变量工具（来自 execution-helpers，store 内 wrapper 注入 dataStore context）──
    const validateExogenousText = (
      value: string,
      options?: { expectedRowCount?: number; expectedColumns?: string[]; label?: string }
    ): SktimeJsonValidation =>
      _validateExogenousText(value, {
        ...options,
        lastTimestamp: dataStore.timestamps.at(-1)
      })

    const exogenousColumns = computed(() =>
      collectNumericExogenousColumns(parseExogenousText(exogenousText.value))
    )

    const futureExogenousTemplate = computed(() =>
      buildExogenousTemplate(horizon.value, exogenousColumns.value, dataStore.timestamps.at(-1))
    )

    const trainExogenousValidation = computed(() => validateExogenousText(exogenousText.value))

    const futureExogenousValidation = computed(() =>
      validateExogenousText(futureExogenousText.value, {
        expectedRowCount: horizon.value,
        expectedColumns: exogenousColumns.value,
        label: 'future_exogenous'
      })
    )

    const trainProgress = computed(() => {
      if (activeTask.value?.progress !== undefined) return activeTask.value.progress
      if (visualResult.value) return 100
      if (predictionResult.value) return 82
      if (trainResult.value) return 62
      if (preprocessResult.value) return 35
      if (dataStore.hasData) return 12
      return 0
    })

    const activeTaskStatus = computed(() => activeTask.value?.status || 'idle')

    const normalizedTargetDate = computed(() => {
      const raw = String(targetDate.value || '').trim()
      if (!raw) return ''
      const parsed = dayjs(raw)
      if (!parsed.isValid()) return ''
      if (String(dataStore.frequency || 'M').toUpperCase() === 'M')
        return parsed.startOf('month').format('YYYY-MM-01')
      return parsed.format('YYYY-MM-DD')
    })

    const latestHistoricalTimestamp = computed(() => dataStore.timestamps.at(-1) || '')

    const resolvedTargetForecastMode = computed<'historical' | 'future' | null>(() => {
      if (!normalizedTargetDate.value) return null
      if (targetForecastMode.value === 'historical') return 'historical'
      if (targetForecastMode.value === 'future') return 'future'
      const latest = latestHistoricalTimestamp.value
      if (!latest) return null
      return normalizedTargetDate.value <= latest ? 'historical' : 'future'
    })

    const effectiveSeasonalityDetected = computed<boolean | null>(() => {
      if (scenarioSeasonalityOverride.value === 'on') return true
      if (scenarioSeasonalityOverride.value === 'off') return false
      return scenarioGuidance.value?.seasonality_detected ?? null
    })

    const selectedModelCount = computed(() => {
      const modelKeys = new Set([modelStore.selectedModel, ...multiSelectedModelKeys.value])
      return modelKeys.size
    })

    const impulseFieldOptions = computed(() => {
      const rows =
        parseExogenousText(futureExogenousText.value) ||
        parseExogenousText(exogenousText.value) ||
        []
      const keys = new Set<string>()
      rows.forEach((row) => {
        Object.entries(row).forEach(([key, value]) => {
          if (key !== 'timestamp' && typeof value === 'number' && Number.isFinite(value))
            keys.add(key)
        })
      })
      return [...keys]
    })

    const impulseResolvedPeriods = computed(() => {
      if (impulseShockStrategy.value === 'first') return [1]
      if (impulseShockStrategy.value === 'front_n')
        return Array.from(
          { length: Math.max(1, Math.min(horizon.value, impulseFrontPeriods.value)) },
          (_, index) => index + 1
        )
      if (impulseShockStrategy.value === 'custom') {
        const seen = new Set<number>()
        return impulseCustomPeriodsText.value
          .split(',')
          .map((item) => Number(item.trim()))
          .filter((step) => Number.isInteger(step) && step >= 1 && step <= horizon.value)
          .filter((step) => {
            if (seen.has(step)) return false
            seen.add(step)
            return true
          })
      }
      return Array.from({ length: horizon.value }, (_, index) => index + 1)
    })

    const impulsePeriodsValidation = computed<SktimeJsonValidation>(() => {
      if (impulseShockStrategy.value !== 'custom') {
        return {
          valid: true,
          message: '当前策略无需自定义期数',
          rowCount: 0,
          warnings: [],
          blockingWarnings: [],
          advisoryWarnings: []
        }
      }
      const raw = impulseCustomPeriodsText.value.trim()
      if (!raw) {
        return {
          valid: false,
          message: '请填写自定义期数，例如 1,3,5',
          rowCount: 0,
          warnings: ['未填写自定义期数'],
          blockingWarnings: ['未填写自定义期数'],
          advisoryWarnings: []
        }
      }
      const tokens = raw
        .split(',')
        .map((item) => item.trim())
        .filter(Boolean)
      const blockingWarnings: string[] = []
      const advisoryWarnings: string[] = []
      const invalidTokens = tokens.filter((item) => !/^\d+$/.test(item))
      if (invalidTokens.length) blockingWarnings.push(`包含非法期数：${invalidTokens.join('、')}`)
      const outOfRange = tokens
        .map((item) => Number(item))
        .filter((item) => Number.isInteger(item) && (item < 1 || item > horizon.value))
      if (outOfRange.length) blockingWarnings.push(`超出预测步长范围：${outOfRange.join('、')}`)
      const duplicates = tokens
        .map((item) => Number(item))
        .filter((item, index, arr) => Number.isInteger(item) && arr.indexOf(item) !== index)
      if (duplicates.length)
        advisoryWarnings.push(`存在重复期数：${[...new Set(duplicates)].join('、')}，已自动去重`)
      const resolved = impulseResolvedPeriods.value
      const warnings = [...blockingWarnings, ...advisoryWarnings]
      return {
        valid: blockingWarnings.length === 0 && resolved.length > 0,
        message:
          warnings.length === 0
            ? `将对第 ${resolved.join('、')} 期施加冲击`
            : blockingWarnings.length
              ? '自定义期数存在阻断问题'
              : `将对第 ${resolved.join('、')} 期施加冲击`,
        rowCount: resolved.length,
        warnings,
        blockingWarnings,
        advisoryWarnings
      }
    })

    const impulseWarningSummary = computed(() => ({
      blocking: [...(impulsePeriodsValidation.value.blockingWarnings || [])],
      advisory: [...(impulsePeriodsValidation.value.advisoryWarnings || [])]
    }))

    // 调试/单步链路：保留给执行面板与目标日期预测使用；生产主结果链路以 runAnalyze 为准。
    const runPreprocess = async (extra?: Partial<SktimePreprocessPayload>) => {
      loading.value = true
      try {
        const result = await repo.preprocess({
          dataset_name: dataStore.datasetName,
          series_name: dataStore.seriesName,
          timestamps: dataStore.timestamps,
          values: dataStore.values,
          frequency: dataStore.frequency,
          fill_method: preprocessFillMethod.value,
          difference_order: preprocessDifferenceOrder.value,
          ...extra
        })
        if (result.data) preprocessResult.value = result.data
        return result
      } finally {
        loading.value = false
      }
    }

    const runTrain = async (extra?: Partial<SktimeTrainPayload>) => {
      loading.value = true
      try {
        const result = await repo.train({
          dataset_name: dataStore.datasetName,
          series_name: dataStore.seriesName,
          timestamps: dataStore.timestamps,
          values: dataStore.values,
          model_name: modelStore.selectedModel,
          frequency: dataStore.frequency,
          forecast_horizon: horizon.value,
          tune: autoTuneEnabled.value,
          hyperparams: modelStore.formValues,
          exogenous: parseExogenousText(exogenousText.value),
          ...extra
        })
        if (result.data) trainResult.value = result.data
        return result
      } finally {
        loading.value = false
      }
    }

    const runPredict = async (nextHorizon?: number) => {
      if (!trainResult.value) return { data: null, error: '请先训练模型' }
      loading.value = true
      try {
        const result = await repo.predict(
          trainResult.value.model_id,
          nextHorizon ?? horizon.value,
          parseExogenousText(futureExogenousText.value)
        )
        if (result.data) predictionResult.value = result.data
        return result
      } finally {
        loading.value = false
      }
    }

    const runTargetDateForecast = async () => {
      const target = normalizedTargetDate.value
      const mode = resolvedTargetForecastMode.value
      if (!target || !mode) return { data: null, error: '请先选择目标预测日期' }
      const timestamps = [...dataStore.timestamps]
      const values = [...dataStore.values]
      if (timestamps.length < 3) return { data: null, error: '样本量不足，无法执行目标日期预测' }

      const targetIndex = timestamps.findIndex((item) => item === target)
      let trainTimestamps = timestamps
      let trainValues = values
      let predictHorizon = 1
      let historySeries = timestamps.map((timestamp, index) => ({
        timestamp,
        value: values[index]
      }))
      let forecastSeries: SktimePredictPoint[] = []
      let intervalSeries: SktimePredictResult['confidence_interval'] = []

      if (mode === 'historical') {
        if (targetIndex <= 0)
          return { data: null, error: '历史目标日期前至少需要一条样本作为预测基础' }
        trainTimestamps = timestamps.slice(0, targetIndex)
        trainValues = values.slice(0, targetIndex)
        predictHorizon = 1
      } else {
        const latest = latestHistoricalTimestamp.value
        predictHorizon = resolveForecastHorizon(latest, target, dataStore.frequency)
      }

      const trainResponse = await runTrain({
        dataset_name: dataStore.datasetName,
        series_name: dataStore.seriesName,
        timestamps: trainTimestamps,
        values: trainValues,
        frequency: dataStore.frequency,
        forecast_horizon: predictHorizon,
        hyperparams: modelStore.formValues,
        exogenous: parseExogenousText(exogenousText.value)
      })
      if (trainResponse.error || !trainResponse.data) return trainResponse

      const predictResponse = await runPredict(predictHorizon)
      if (predictResponse.error || !predictResponse.data) return predictResponse

      if (mode === 'historical') {
        const previousIndex = targetIndex - 1
        historySeries = timestamps
          .slice(0, targetIndex + 1)
          .map((timestamp, index) => ({ timestamp, value: values[index] }))
        forecastSeries = [
          {
            timestamp: timestamps[previousIndex],
            value: values[previousIndex]
          },
          {
            timestamp: target,
            value: predictResponse.data.prediction_points[0]?.value ?? values[targetIndex]
          }
        ]
        intervalSeries = (predictResponse.data.confidence_interval || [])
          .filter((item) => item.timestamp === target)
          .map((item) => ({ ...item }))
        const latestIndex = timestamps.length - 1
        const latestTimestamp = timestamps[latestIndex]
        const targetPoint =
          predictResponse.data.prediction_points.find((item) => item.timestamp === target) ||
          predictResponse.data.prediction_points.find(
            (item, index) =>
              buildFutureTimestamp(dayjs(latestTimestamp), index + 1, dataStore.frequency) ===
              target
          ) ||
          predictResponse.data.prediction_points.at(-1)
        if (!targetPoint) return { data: null, error: '未生成目标日期预测点' }
        historySeries = timestamps.map((timestamp, index) => ({ timestamp, value: values[index] }))
        forecastSeries = [
          {
            timestamp: latestTimestamp,
            value: values[latestIndex]
          },
          ...predictResponse.data.prediction_points
            .filter(
              (item, index) =>
                buildFutureTimestamp(dayjs(latestTimestamp), index + 1, dataStore.frequency) <=
                target
            )
            .map((item, index) =>
              index === predictHorizon - 1
                ? {
                    timestamp: target,
                    value: item.value
                  }
                : item
            )
        ]
        intervalSeries = (predictResponse.data.confidence_interval || [])
          .filter(
            (_item, index) =>
              buildFutureTimestamp(dayjs(latestTimestamp), index + 1, dataStore.frequency) <= target
          )
          .map((item, index) =>
            index === predictHorizon - 1
              ? {
                  ...item,
                  timestamp: target
                }
              : { ...item }
          )
      }

      // 兼容保留 visualResult：目标日期预测仍会生成局部图表数据，但结果页主展示已直接消费 train/prediction 等结构化结果。
      visualResult.value = {
        prediction_id: predictResponse.data.prediction_id,
        chart: {
          legend: ['历史值', '预测值'],
          history: historySeries,
          forecast: forecastSeries,
          interval: intervalSeries,
          hqchart: {
            symbol: dataStore.seriesName,
            period: String(dataStore.frequency || 'month').toLowerCase(),
            overlay: forecastSeries
          }
        }
      }

      return {
        data: {
          mode,
          targetDate: target,
          train: trainResponse.data,
          prediction: predictResponse.data
        },
        error: null
      }
    }

    // 兼容接口：用于单步刷新后端 visual 协议返回；结果页主图已不依赖该接口。
    const loadVisual = async () => {
      if (!predictionResult.value) return { data: null, error: '请先生成预测结果' }
      loading.value = true
      try {
        const result = await repo.visualize(predictionResult.value.prediction_id)
        if (result.data) visualResult.value = result.data
        return result
      } finally {
        loading.value = false
      }
    }

    const runImpulse = async () => {
      if (!trainResult.value) return { data: null, error: '请先训练模型后再执行脉冲分析' }
      if (impulseShockStrategy.value === 'custom' && !impulsePeriodsValidation.value.valid) {
        return {
          data: null,
          error:
            impulsePeriodsValidation.value.warnings?.[0] || impulsePeriodsValidation.value.message
        }
      }
      loading.value = true
      try {
        const result = await repo.impulse({
          model_id: trainResult.value.model_id,
          horizon: horizon.value,
          shock_name: impulseShockName.value,
          shock_type: impulseShockType.value,
          shock_value: impulseShockValue.value,
          shock_field: impulseShockField.value || undefined,
          shock_strategy: impulseShockStrategy.value,
          shock_periods:
            impulseShockStrategy.value === 'front_n'
              ? [impulseFrontPeriods.value]
              : impulseResolvedPeriods.value,
          future_exogenous: parseExogenousText(futureExogenousText.value)
        })
        if (result.data) impulseResult.value = result.data
        return result
      } finally {
        loading.value = false
      }
    }

    const applyModelSelectionLimit = (keys: string[]) => {
      multiSelectedModelKeys.value = [...keys].slice(0, Math.max(1, maxModelCount.value - 1))
    }

    /** 批量应用模板设置（替代外部直接写 ref） */
    const applyTemplateSettings = (settings: Record<string, unknown>) => {
      if (settings.horizon != null) horizon.value = Number(settings.horizon) || horizon.value
      if (settings.max_model_count != null)
        maxModelCount.value = Number(settings.max_model_count) || maxModelCount.value
      if (settings.multi_selected_model_keys)
        multiSelectedModelKeys.value = settings.multi_selected_model_keys as string[]
      if (settings.benchmark_model_keys)
        benchmarkModelKeys.value = settings.benchmark_model_keys as string[]
      if (settings.seasonality_override)
        scenarioSeasonalityOverride.value =
          settings.seasonality_override as typeof scenarioSeasonalityOverride.value
      if (settings.auto_apply_best_model != null)
        autoApplyBestModel.value = !!settings.auto_apply_best_model
      if (settings.auto_tune_enabled != null) autoTuneEnabled.value = !!settings.auto_tune_enabled
      if (settings.leaderboard_sort_key)
        leaderboardSortKey.value = settings.leaderboard_sort_key as typeof leaderboardSortKey.value
      if (settings.show_confidence_interval != null)
        showConfidenceInterval.value = !!settings.show_confidence_interval
      if (settings.show_benchmark_overlay != null)
        showBenchmarkOverlay.value = !!settings.show_benchmark_overlay
      if (settings.preprocess_fill_method)
        preprocessFillMethod.value =
          settings.preprocess_fill_method as typeof preprocessFillMethod.value
      if (settings.preprocess_difference_order != null)
        preprocessDifferenceOrder.value = Number(settings.preprocess_difference_order) || 0
      if (settings.backtest_enabled != null || settings.backtest_window_mode) {
        backtestConfig.value = {
          enabled:
            settings.backtest_enabled != null
              ? !!settings.backtest_enabled
              : backtestConfig.value.enabled,
          window_mode:
            (settings.backtest_window_mode as typeof backtestConfig.value.window_mode) ??
            backtestConfig.value.window_mode,
          horizon_mode:
            (settings.backtest_horizon_mode as typeof backtestConfig.value.horizon_mode) ??
            backtestConfig.value.horizon_mode,
          window_size:
            (settings.backtest_window_size as typeof backtestConfig.value.window_size) ??
            backtestConfig.value.window_size,
          step_size:
            (settings.backtest_step_size as typeof backtestConfig.value.step_size) ??
            backtestConfig.value.step_size,
          max_windows:
            (settings.backtest_max_windows as typeof backtestConfig.value.max_windows) ??
            backtestConfig.value.max_windows
        }
      }
      if (settings.exogenous_text != null) exogenousText.value = String(settings.exogenous_text)
      if (settings.future_exogenous_text != null)
        futureExogenousText.value = String(settings.future_exogenous_text)
      if (settings.target_date != null) targetDate.value = String(settings.target_date)
      if (settings.target_forecast_mode)
        targetForecastMode.value = settings.target_forecast_mode as typeof targetForecastMode.value
      if (settings.impulse_shock_name != null)
        impulseShockName.value = String(settings.impulse_shock_name)
      if (settings.impulse_shock_type)
        impulseShockType.value = settings.impulse_shock_type as typeof impulseShockType.value
      if (settings.impulse_shock_value != null)
        impulseShockValue.value = Number(settings.impulse_shock_value)
      if (settings.impulse_shock_field != null)
        impulseShockField.value = String(settings.impulse_shock_field)
      if (settings.impulse_shock_strategy)
        impulseShockStrategy.value =
          settings.impulse_shock_strategy as typeof impulseShockStrategy.value
      if (settings.impulse_front_n != null)
        impulseFrontPeriods.value = Number(settings.impulse_front_n)
      if (settings.impulse_custom_periods_text != null)
        impulseCustomPeriodsText.value = String(settings.impulse_custom_periods_text)
    }

    /** 批量应用脉冲场景设置（替代外部直接写 ref） */
    const applyImpulseScenarioSettings = (params: Record<string, unknown>) => {
      if (params.shock_name != null) impulseShockName.value = String(params.shock_name)
      if (params.shock_type)
        impulseShockType.value = params.shock_type as typeof impulseShockType.value
      if (params.shock_value != null) impulseShockValue.value = Number(params.shock_value)
      if (params.shock_field != null) impulseShockField.value = String(params.shock_field)
      if (params.shock_strategy)
        impulseShockStrategy.value = params.shock_strategy as typeof impulseShockStrategy.value
      if (params.shock_front_n != null) impulseFrontPeriods.value = Number(params.shock_front_n)
      if (params.shock_custom_periods_text != null)
        impulseCustomPeriodsText.value = String(params.shock_custom_periods_text)
    }

    const activateModelResult = (modelKey: string) => {
      const target = multiModelResults.value.find((item) => item.model_key === modelKey)
      if (!target) return false
      trainResult.value = target.train
      predictionResult.value = target.prediction
      visualResult.value = {
        prediction_id: target.prediction.prediction_id,
        chart: {
          legend: ['历史值', '预测值', '置信下界', '置信上界'],
          history: dataStore.rawRows.map((item) => ({
            timestamp: item.timestamp,
            value: item.value
          })),
          forecast: target.prediction.prediction_points,
          interval: target.prediction.confidence_interval,
          hqchart: {
            symbol: dataStore.seriesName,
            period: String(dataStore.frequency || 'month').toLowerCase(),
            overlay: target.prediction.prediction_points
          }
        }
      }
      return true
    }

    const pollTask = async (taskId: string, maxAttempts = 60) => {
      for (let attempt = 0; attempt < maxAttempts; attempt += 1) {
        const result = await repo.getTask(taskId)
        if (result.data) {
          activeTask.value = result.data as SktimeTaskResult<SktimeAnalyzeResult>
          if (result.data.status === 'success' && result.data.result) {
            analyzeResult.value = result.data.result as SktimeAnalyzeResult
            preprocessResult.value = analyzeResult.value.preprocess
            trainResult.value = analyzeResult.value.train
            predictionResult.value = analyzeResult.value.prediction
            visualResult.value = analyzeResult.value.visual
            leaderboard.value = analyzeResult.value.leaderboard || []
            multiModelResults.value = analyzeResult.value.multi_model_results || []
            scenarioGuidance.value = analyzeResult.value.scenario_guidance || null
            diagnostics.value = analyzeResult.value.diagnostics || null
            backtest.value = analyzeResult.value.backtest || null
            decisionCards.value = analyzeResult.value.decision_cards || null
            seasonalDecomposition.value = analyzeResult.value.seasonal_decomposition || null
            versions.value = analyzeResult.value.versions || []
            biasReviews.value = analyzeResult.value.bias_reviews || []
            if (autoApplyBestModel.value && leaderboard.value[0]) {
              activateModelResult(leaderboard.value[0].model_key)
            }
            return { data: analyzeResult.value, error: null }
          }
          if (result.data.status === 'failed') {
            return { data: null, error: result.data.error?.message || '分析任务失败' }
          }
        }
        await new Promise((resolve) => window.setTimeout(resolve, 1000))
      }
      return { data: null, error: '任务执行超时，请稍后重试' }
    }

    const refreshVersions = async () => {
      const resultId = analyzeResult.value?.task_id || activeTask.value?.task_id
      if (!resultId) return { data: null, error: '请先完成一次分析任务' }
      const result = await repo.getResultVersions(resultId)
      if (result.data) versions.value = result.data
      return result
    }

    const saveVersionUpdate = async (
      versionId: string,
      payload: { version_label?: string; adopted?: boolean; note?: string }
    ) => {
      const resultId = analyzeResult.value?.task_id || activeTask.value?.task_id
      if (!resultId) return { data: null, error: '请先完成一次分析任务' }
      const result = await repo.updateResultVersion(resultId, versionId, payload)
      if (result.data) {
        const index = versions.value.findIndex((item) => item.version_id === versionId)
        if (index >= 0) versions.value.splice(index, 1, result.data)
        else versions.value = [...versions.value, result.data]
        if (payload.adopted) {
          versions.value = versions.value.map((item) => ({
            ...item,
            adopted: item.version_id === versionId
          }))
        }
      }
      return result
    }

    const refreshBiasReviews = async () => {
      const resultId = analyzeResult.value?.task_id || activeTask.value?.task_id
      if (!resultId) return { data: null, error: '请先完成一次分析任务' }
      const result = await repo.getBiasReviews(resultId)
      if (result.data) biasReviews.value = result.data
      return result
    }

    const saveBiasReviewUpdate = async (
      reviewId: string,
      payload: {
        actual_value?: number
        root_causes?: string[]
        notes?: string
        improvement_actions?: string[]
      }
    ) => {
      const result = await repo.updateBiasReview(reviewId, payload)
      if (result.data) {
        const index = biasReviews.value.findIndex((item) => item.review_id === reviewId)
        if (index >= 0) biasReviews.value.splice(index, 1, result.data)
        else biasReviews.value = [...biasReviews.value, result.data]
      }
      return result
    }

    // 生产主链路：异步提交 analyze 任务并回填完整结果对象。
    const runAnalyze = async () => {
      loading.value = true
      try {
        const submit = await repo.submitAnalyzeTask({
          dataset_name: dataStore.datasetName,
          series_name: dataStore.seriesName,
          timestamps: dataStore.timestamps,
          values: dataStore.values,
          model_key: modelStore.selectedModel,
          frequency: dataStore.frequency,
          forecast_horizon: horizon.value,
          params: modelStore.formValues,
          exogenous: parseExogenousText(exogenousText.value),
          benchmark_model_keys: benchmarkModelKeys.value,
          model_keys: multiSelectedModelKeys.value,
          seasonality_detected: effectiveSeasonalityDetected.value,
          backtest_config: backtestConfig.value
        })
        if (submit.error || !submit.data)
          return { data: null, error: submit.error || '提交分析任务失败' }
        activeTask.value = {
          task_id: submit.data.task_id,
          status: submit.data.status,
          task_type: 'analyze',
          progress: 0,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          result: null,
          error: null
        }
        const result = await pollTask(submit.data.task_id)
        if (
          result.data?.train?.model_name &&
          result.data.train.model_name !== modelStore.selectedModel
        ) {
          const fallbackLabel = result.data.train.model_label || result.data.train.model_name
          return {
            data: result.data,
            error: `当前环境已自动回退为可用模型：${fallbackLabel}`
          }
        }
        return result
      } finally {
        loading.value = false
      }
    }

    const exportAnalyzeArtifact = async (
      artifactKey: 'leaderboard' | 'predictions' | 'diagnostics' | 'decision' | 'package'
    ) => {
      const resultId = analyzeResult.value?.task_id || activeTask.value?.task_id
      if (!resultId) {
        return { data: null, error: '请先完成一次分析任务' }
      }
      return repo.exportArtifact(resultId, artifactKey)
    }

    return {
      loading,
      preprocessResult,
      trainResult,
      predictionResult,
      visualResult,
      analyzeResult,
      activeTask,
      horizon,
      benchmarkModelKeys,
      multiSelectedModelKeys,
      leaderboard,
      multiModelResults,
      scenarioGuidance,
      diagnostics,
      backtest,
      backtestConfig,
      decisionCards,
      seasonalDecomposition,
      versions,
      biasReviews,
      scenarioSeasonalityOverride,
      maxModelCount,
      autoApplyBestModel,
      autoTuneEnabled,
      leaderboardSortKey,
      showConfidenceInterval,
      showBenchmarkOverlay,
      preprocessFillMethod,
      preprocessDifferenceOrder,
      exogenousText,
      futureExogenousText,
      impulseResult,
      impulseShockName,
      impulseShockType,
      impulseShockValue,
      impulseShockField,
      impulseShockStrategy,
      impulseFrontPeriods,
      impulseCustomPeriodsText,
      targetDate,
      targetForecastMode,
      projectSeriesPreview,
      projectSourceStatus,
      previewProjectInput,
      testProjectInputSource,
      validateExogenousText,
      trainExogenousValidation,
      futureExogenousValidation,
      exogenousColumns,
      futureExogenousTemplate,
      activeTaskStatus,
      normalizedTargetDate,
      latestHistoricalTimestamp,
      resolvedTargetForecastMode,
      trainProgress,
      effectiveSeasonalityDetected,
      selectedModelCount,
      impulseFieldOptions,
      impulseResolvedPeriods,
      impulsePeriodsValidation,
      impulseWarningSummary,
      runPreprocess,
      runTrain,
      runPredict,
      runTargetDateForecast,
      loadVisual,
      runImpulse,
      applyModelSelectionLimit,
      applyTemplateSettings,
      applyImpulseScenarioSettings,
      activateModelResult,
      pollTask,
      refreshVersions,
      saveVersionUpdate,
      refreshBiasReviews,
      saveBiasReviewUpdate,
      runAnalyze,
      exportAnalyzeArtifact
    }
  },
  {
    persist: {
      pick: [
        'horizon',
        'benchmarkModelKeys',
        'multiSelectedModelKeys',
        'scenarioSeasonalityOverride',
        'maxModelCount',
        'autoApplyBestModel',
        'autoTuneEnabled',
        // TEMP: Removed 'leaderboardSortKey' - may cause Maximum recursive updates exceeded error
        'showConfidenceInterval',
        'showBenchmarkOverlay',
        'preprocessFillMethod',
        'preprocessDifferenceOrder',
        'backtestConfig',
        'exogenousText',
        'futureExogenousText',
        'targetDate',
        'targetForecastMode',
        'impulseShockName',
        'impulseShockType',
        'impulseShockValue',
        'impulseShockField',
        'impulseShockStrategy',
        'impulseFrontPeriods',
        'impulseCustomPeriodsText'
      ]
    }
  }
)
