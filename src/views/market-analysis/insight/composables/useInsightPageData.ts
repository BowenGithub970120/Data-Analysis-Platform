/**
 * useInsightPageData
 * 首次数据加载（训练 / 完整报告请求）
 */
import { nextTick, ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { getMarketInsightReport } from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { useMarketInsightModelStore } from '@/store/modules/market-insight'
import { buildDecompKeyReverseMap } from './useFeatureColumnTree'
import { SERIES_LABELS } from './useInsightState'
import type { MarketInsightModelResultRow } from '@/api/market/market-insight'

const loadPageRequestId = ref(0)

export function loadPageData(
  buildTargetMonthOptions: (sourceMonths: string[], currentMonth?: string) => string[],
  refreshCharts: () => Promise<void>
): (opts?: { quiet?: boolean }) => Promise<void> {
  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()

  return async (opts?: { quiet?: boolean }): Promise<void> => {
    const quiet = opts?.quiet ?? false
    const thisRequestId = ++loadPageRequestId.value
    console.warn(
      `[Insight] loadPageData #${thisRequestId} quiet=${quiet} summary=${!!store.summary}`
    )
    if (!quiet) {
      store.loading = true
      store.loadingText = '正在加载数据…'
    }
    try {
      const _backendModelMode =
        store.modelMode === '自动优选'
          ? 'auto'
          : store.modelMode === '系统推荐'
            ? 'recommended'
            : store.modelMode

      const result = await getMarketInsightReport({
        model_mode: _backendModelMode,
        history_window: store.historyWindow,
        horizon: store.forecastHorizon,
        target_month: store.targetMonth || undefined,
        seasonal_period: store.seasonalPeriod,
        seasonal_model: store.seasonalModel,
        backcast_targets: store.selectedBackcastTargets,
        model_params:
          Object.keys(modelStore.formValues).length > 0
            ? JSON.stringify(modelStore.formValues)
            : undefined,
        country_models:
          Object.keys(store.countryModels).length > 0
            ? JSON.stringify(store.countryModels)
            : undefined
      })
      if (thisRequestId !== loadPageRequestId.value) return
      if (result.error) throw new Error(result.error)
      if (!result.data) throw new Error('行情洞察报告为空')

      const controls = result.data.controls
      store.availableHistoryWindows = controls?.available_history_windows || [12, 18, 24, 36]
      const currentHw = controls?.history_window
      if (currentHw && !store.availableHistoryWindows.includes(currentHw)) {
        store.availableHistoryWindows = [...store.availableHistoryWindows, currentHw].sort(
          (a, b) => a - b
        )
      }
      const responseTargetMonths = (controls?.available_target_months || []).filter(Boolean)
      store.availableBackcastMonths = (controls?.available_backcast_months || []).filter(Boolean)
      if (!store.selectedBackcastTargets.length) {
        store.selectedBackcastTargets = controls?.default_backcast_targets || []
      } else {
        store.selectedBackcastTargets = store.selectedBackcastTargets.filter((item) =>
          store.availableBackcastMonths.includes(item)
        )
      }
      const fallbackTargetMonths = Array.from(
        new Set(
          [
            ...(result.data.forecastTimelineRows || []).map((item) => item?.month),
            ...(result.data.totalSeriesRows || []).map((item) => item?.month)
          ].filter((item): item is string => typeof item === 'string' && item.length > 0)
        )
      ).sort()
      const preferredTargetMonth =
        controls?.target_month ||
        store.targetMonth ||
        result.data.summary?.target_month ||
        fallbackTargetMonths.at(-1) ||
        ''
      store.availableTargetMonths = buildTargetMonthOptions(
        responseTargetMonths.length ? responseTargetMonths : fallbackTargetMonths,
        preferredTargetMonth
      )
      store.availableSeasonalPeriods = controls?.available_seasonal_periods || [3, 6, 12]
      store.availableSeasonalModels = controls?.available_seasonal_models || [
        { label: '加法模型', value: 'additive' },
        { label: '乘法模型', value: 'multiplicative' }
      ]
      store.availableModels = controls?.available_models?.length
        ? controls.available_models
        : [{ label: '自动优选', value: '自动优选' }]
      store.insightControls = controls || null
      if (!store.runtimeConfig) {
        store.runtimeConfig = result.data.runtimeConfig || null
      }
      store.seasonalPeriod = controls?.seasonal_period || store.seasonalPeriod
      store.seasonalModel = controls?.seasonal_model || store.seasonalModel
      const remoteHistoryWindow =
        controls?.history_window || result.data.runtimeConfig?.history_window
      if (remoteHistoryWindow && remoteHistoryWindow > 0) {
        store.historyWindow = remoteHistoryWindow
      }
      store.chartShowFittedLines = controls?.chart_show_fitted_lines ?? store.chartShowFittedLines
      store.chartShowCountryShare =
        controls?.chart_show_country_share ?? store.chartShowCountryShare

      store.setSuppressFlag(true)
      try {
        store.targetMonth =
          controls?.target_month ||
          result.data.summary?.target_month ||
          store.availableTargetMonths.at(-1) ||
          ''
      } finally {
        nextTick(() => {
          store.setSuppressFlag(false)
        })
      }
      if (store.targetMonth && !store.availableTargetMonths.includes(store.targetMonth)) {
        store.availableTargetMonths = Array.from(
          new Set([...store.availableTargetMonths, store.targetMonth])
        ).sort()
      }

      store.summary = result.data.summary
      store.forecastInterval = result.data.forecastInterval || null
      store.forecastVersion = result.data.forecastVersion || null
      store.forecastVersionList = result.data.forecastVersionList || []
      store.biasReviewPreview = result.data.biasReviewPreview || []
      store.modelDiagnostics = result.data.modelDiagnostics || null
      store.countryModelDetailMap = result.data.countryModelDetailMap || {}
      store.bottomUpTotalForecast = result.data.bottomUpTotalForecast ?? null
      store.bottomUpTotalTimeline = result.data.bottomUpTotalTimeline || []
      store.topDownTotalForecast = result.data.topDownTotalForecast ?? null
      store.topDownTotalTimeline = result.data.topDownTotalTimeline ?? []
      store.topDownModelDetail = result.data.topDownModelDetail ?? null
      store.reconciliationResults = result.data.reconciliationResults ?? null
      store.reconciliationAlgorithm = 'ols'
      store.backcastRows = result.data.backcastRows || []
      store.forecastTimelineRows = result.data.forecastTimelineRows || []
      store.totalSeriesRows = result.data.totalSeriesRows || []
      store.countryStructureRows = result.data.countryStructureRows || []
      store.countryDiagnosticsMap = result.data.countryDiagnosticsMap || {}
      store.countryAllModelsMap = result.data.countryAllModelsMap || {}
      store.seasonalDecompositionMap = result.data.seasonalDecompositionMap || {
        total_import: result.data.seasonalDecomposition
      }

      const prevModelResults: Record<string, MarketInsightModelResultRow> = {
        ...store.modelResults
      }
      if (result.data.modelRows && Array.isArray(result.data.modelRows)) {
        for (const row of result.data.modelRows) {
          const name = row.model_name
          if (name) {
            prevModelResults[name] = row
          }
        }
      }
      store.modelResults = prevModelResults

      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      const prevDetailMap: Record<string, any> = { ...store.modelDetailMap }
      if (result.data.modelDetailMap) {
        Object.assign(prevDetailMap, result.data.modelDetailMap)
      }
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
      store.modelDetailMap = prevDetailMap as Record<string, any>
      store.selectedSeasonalSeries = (() => {
        const dataKeys = new Set(
          Object.keys(store.seasonalDecompositionMap).filter((k) => {
            const d = store.seasonalDecompositionMap[k]
            return d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
          })
        )
        if (dataKeys.size === 0) return []
        const reverseMap = buildDecompKeyReverseMap(
          store.availableColumns,
          dataKeys,
          store.seasonalDecompositionMap,
          SERIES_LABELS
        )
        for (const [colKey, decompKey] of reverseMap) {
          if (decompKey === 'total_import') return [colKey]
        }
        const firstColKey = [...reverseMap.keys()].find((colKey) => {
          const decompKey = reverseMap.get(colKey)
          return decompKey && dataKeys.has(decompKey)
        })
        return firstColKey ? [firstColKey] : []
      })()

      store.diagnosticsBootstrap = null
      await refreshCharts()
    } catch (error: unknown) {
      if (thisRequestId !== loadPageRequestId.value) return
      console.error('[Insight] loadPageData failed, preserve previous state:', error)
      ElMessage.error(error instanceof Error ? error.message : '行情洞察页面加载失败')
    } finally {
      if (thisRequestId === loadPageRequestId.value) {
        if (!quiet) {
          store.loading = false
        }
      }
    }
  }
}
