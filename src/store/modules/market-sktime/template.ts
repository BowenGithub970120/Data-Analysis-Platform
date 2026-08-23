import { ref } from 'vue'
import { defineStore } from 'pinia'
import { useMarketSktimeRepository } from '@/repositories/market-sktime'
import type {
  SktimeImpulseScenarioRecord,
  SktimeTemplateRecord,
  SktimeWorkbenchTemplatePayload
} from '@/api/market/market-sktime'
import { mapWorkbenchPayloadToRecord, mapRecordToWorkbenchPayload } from '@/utils/type-mapper'
import { useMarketSktimeDataStore } from './data'
import { useMarketSktimeModelStore } from './model'
import { useMarketSktimeExecutionStore } from './execution'

export interface SktimeTemplateStoreSelection {
  templateId: string
  impulseScenarioId: string
}

export const useMarketSktimeTemplateStore = defineStore('marketSktimeTemplate', () => {
  const repo = useMarketSktimeRepository()
  const dataStore = useMarketSktimeDataStore()
  const modelStore = useMarketSktimeModelStore()
  const executionStore = useMarketSktimeExecutionStore()

  const templates = ref<SktimeTemplateRecord[]>([])
  const impulseScenarios = ref<SktimeImpulseScenarioRecord[]>([])
  const templateName = ref('')
  const templateVisibility = ref('private')
  const selectedTemplateId = ref('')
  const selectedImpulseScenarioId = ref('')

  const impulseScenarioSummary = (scenario: SktimeImpulseScenarioRecord) => {
    const params = scenario.params || {}
    const strategy = String(params.shock_strategy || 'all')
    const value = Number(params.shock_value ?? 0)
    const type = String(params.shock_type || 'percent')
    const field = String(params.shock_field || '自动字段')
    const periodLabel =
      strategy === 'front_n'
        ? `前 ${Number(params.shock_front_n ?? 0) || executionStore.impulseFrontPeriods} 期`
        : strategy === 'custom'
          ? `自定义 ${String(params.shock_custom_periods_text || '').trim() || '未填写'}`
          : strategy === 'first'
            ? '仅首期'
            : '全区间'
    const valueLabel = type === 'percent' ? `${(value * 100).toFixed(2)}%` : String(value)
    return `${field} · ${periodLabel} · ${valueLabel}`
  }

  const isSelectedImpulseScenario = (scenarioId: string) =>
    selectedImpulseScenarioId.value === scenarioId

  const loadTemplates = async () => {
    const result = await repo.getTemplates()
    templates.value = result.data || []
    if (!selectedTemplateId.value && templates.value.length) {
      selectedTemplateId.value = templates.value[0].id
    } else if (
      selectedTemplateId.value &&
      !templates.value.some((item) => item.id === selectedTemplateId.value)
    ) {
      selectedTemplateId.value = templates.value[0]?.id || ''
    }
    return result
  }

  const loadImpulseScenarios = async () => {
    const result = await repo.getImpulseScenarios()
    impulseScenarios.value = result.data || []
    if (!selectedImpulseScenarioId.value && impulseScenarios.value.length) {
      selectedImpulseScenarioId.value = impulseScenarios.value[0].id
    } else if (
      selectedImpulseScenarioId.value &&
      !impulseScenarios.value.some((item) => item.id === selectedImpulseScenarioId.value)
    ) {
      selectedImpulseScenarioId.value = impulseScenarios.value[0]?.id || ''
    }
    return result
  }

  const buildWorkbenchPayload = (): SktimeWorkbenchTemplatePayload => ({
    model_form_values: modelStore.formValues,
    execution_settings: {
      horizon: executionStore.horizon,
      max_model_count: executionStore.maxModelCount,
      multi_selected_model_keys: executionStore.multiSelectedModelKeys,
      benchmark_model_keys: executionStore.benchmarkModelKeys,
      seasonality_override: executionStore.scenarioSeasonalityOverride,
      auto_apply_best_model: executionStore.autoApplyBestModel,
      auto_tune_enabled: executionStore.autoTuneEnabled,
      leaderboard_sort_key: executionStore.leaderboardSortKey,
      show_confidence_interval: executionStore.showConfidenceInterval,
      show_benchmark_overlay: executionStore.showBenchmarkOverlay,
      preprocess_fill_method: executionStore.preprocessFillMethod,
      preprocess_difference_order: executionStore.preprocessDifferenceOrder,
      backtest_enabled: executionStore.backtestConfig.enabled,
      backtest_window_mode: executionStore.backtestConfig.window_mode,
      backtest_horizon_mode: executionStore.backtestConfig.horizon_mode,
      backtest_window_size: executionStore.backtestConfig.window_size,
      backtest_step_size: executionStore.backtestConfig.step_size,
      backtest_max_windows: executionStore.backtestConfig.max_windows,
      exogenous_text: executionStore.exogenousText,
      future_exogenous_text: executionStore.futureExogenousText,
      target_date: executionStore.targetDate,
      target_forecast_mode: executionStore.targetForecastMode,
      impulse_shock_name: executionStore.impulseShockName,
      impulse_shock_type: executionStore.impulseShockType,
      impulse_shock_value: executionStore.impulseShockValue,
      impulse_shock_field: executionStore.impulseShockField,
      impulse_shock_strategy: executionStore.impulseShockStrategy,
      impulse_front_n: executionStore.impulseFrontPeriods,
      impulse_custom_periods_text: executionStore.impulseCustomPeriodsText
    }
  })

  const saveTemplate = async () => {
    const result = await repo.saveTemplate({
      name: templateName.value.trim(),
      model_key: modelStore.selectedModel,
      params: mapWorkbenchPayloadToRecord(buildWorkbenchPayload()),
      visibility: templateVisibility.value
    })
    if (result.data) {
      templates.value = [result.data, ...templates.value]
      templateName.value = ''
    }
    return result
  }

  const saveImpulseScenario = async (name: string, visibility = 'private') => {
    const result = await repo.saveImpulseScenario({
      name,
      model_key: modelStore.selectedModel,
      visibility,
      params: {
        shock_name: executionStore.impulseShockName,
        shock_type: executionStore.impulseShockType,
        shock_value: executionStore.impulseShockValue,
        shock_field: executionStore.impulseShockField,
        shock_strategy: executionStore.impulseShockStrategy,
        shock_front_n: executionStore.impulseFrontPeriods,
        shock_custom_periods_text: executionStore.impulseCustomPeriodsText
      }
    })
    if (result.data) {
      impulseScenarios.value = [result.data, ...impulseScenarios.value]
    }
    return result
  }

  const applyTemplate = (templateId: string) => {
    const template = templates.value.find((item) => item.id === templateId)
    if (!template) return false
    const payload = mapRecordToWorkbenchPayload(template.params as Record<string, unknown>)
    // 使用 actions 替代直接写 ref
    modelStore.setSelectedModelAndFormValues(template.model_key, {
      ...(payload.model_form_values || template.params || {})
    })
    if (payload.execution_settings) {
      executionStore.applyTemplateSettings(payload.execution_settings as Record<string, unknown>)
    }
    selectedTemplateId.value = templateId
    return true
  }

  const loadMarketSeries = async () => {
    const result = await repo.loadMarketSeries({
      source: dataStore.marketSource,
      symbol: dataStore.marketSymbol,
      start_date: dataStore.marketStartDate,
      end_date: dataStore.marketEndDate,
      frequency: dataStore.marketFrequency
    })
    if (result.data) {
      dataStore.importRows(
        result.data.points
          .filter((item) => item.value !== null && item.value !== undefined)
          .map((item) => ({ timestamp: item.timestamp, value: Number(item.value) }))
      )
      dataStore.updateDatasetMeta({
        datasetName: `${result.data.source}:${result.data.symbol}`,
        seriesName: `${result.data.symbol} 收盘价`
      })
    }
    return result
  }

  const loadProjectSeries = async () => {
    const result = await repo.loadProjectSeries({
      source_key: dataStore.projectSource,
      field: dataStore.projectField,
      exogenous_fields: dataStore.projectExogenousFields,
      symbol: dataStore.projectSymbol,
      start_date: dataStore.marketStartDate,
      end_date: dataStore.marketEndDate,
      frequency: dataStore.marketFrequency
    })
    if (result.data) {
      const cleanedRows = result.data.points
        .filter(
          (item: { timestamp: string; value: number | null }) =>
            item.value !== null && item.value !== undefined
        )
        .map((item: { timestamp: string; value: number | null }) => ({
          timestamp: item.timestamp,
          value: Number(item.value)
        }))
      const exogenousRows = Array.isArray(result.data.exogenous_points)
        ? result.data.exogenous_points
            .filter(
              (row): row is { timestamp: string; [key: string]: string | number | null } =>
                !!row && typeof row.timestamp === 'string'
            )
            .map(
              (row) => ({ ...row }) as { timestamp: string; [key: string]: string | number | null }
            )
        : []
      const exogenousColumns = Array.isArray(result.data.exogenous_fields)
        ? result.data.exogenous_fields.filter((f): f is string => Boolean(f))
        : []
      dataStore.importRows(cleanedRows)
      dataStore.setProjectSeriesBundle({
        target: cleanedRows,
        exogenousRows,
        exogenousColumns
      })
      if (exogenousRows.length && exogenousColumns.length) {
        executionStore.applyTemplateSettings({
          exogenous_text: JSON.stringify(exogenousRows, null, 2)
        })
      }
      dataStore.updateDatasetMeta({
        datasetName: result.data.source_label,
        seriesName: result.data.field_label,
        frequency: result.data.frequency || dataStore.projectSourceMeta.defaultFrequency
      })
    }
    return result
  }

  const applyImpulseScenario = (scenarioId: string) => {
    const scenario = impulseScenarios.value.find((item) => item.id === scenarioId)
    if (!scenario) return false
    // 使用 action 替代直接写 ref
    executionStore.applyImpulseScenarioSettings(scenario.params || {})
    selectedImpulseScenarioId.value = scenarioId
    return true
  }

  return {
    templates,
    impulseScenarios,
    templateName,
    templateVisibility,
    selectedTemplateId,
    selectedImpulseScenarioId,
    impulseScenarioSummary,
    isSelectedImpulseScenario,
    loadTemplates,
    loadImpulseScenarios,
    saveTemplate,
    saveImpulseScenario,
    applyTemplate,
    applyImpulseScenario,
    loadMarketSeries,
    loadProjectSeries
  }
})
