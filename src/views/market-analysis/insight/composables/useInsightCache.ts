/**
 * useInsightCache
 * 从后端 /user-state 缓存加载训练结果
 */
import { ref } from 'vue'
import { getMarketInsightRuntimeConfig, getDiagnosticsBootstrap } from '@/api/market/market-insight'
import { loadUserState } from '@/api/market/market-insight-state'
import { useMarketInsightStore } from '@/store/modules/market-insight'

const cacheLoadingPromise = ref<Promise<boolean> | null>(null)

/**
 * 关键设计：训练完成后 store 通过 watch + saveUserState 持久化到后端 user-state。
 * 再次进入页面或保存设置时直接读缓存而不是重新训练（2-3 分钟）。
 * 返回 true=命中缓存 / false=缓存为空。
 */
export function loadInsightCache(
  refreshCharts: () => Promise<void>
): (opts?: { force?: boolean }) => Promise<boolean> {
  const store = useMarketInsightStore()

  return async (opts?: { force?: boolean }): Promise<boolean> => {
    const force = opts?.force ?? false
    if (cacheLoadingPromise.value && !force) {
      return cacheLoadingPromise.value
    }
    const p = (async (): Promise<boolean> => {
      try {
        const remote = await loadUserState()
        if (!remote || Object.keys(remote).length === 0) {
          console.warn('[Insight] loadInsightCache: 后端缓存为空')
          return false
        }
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
        const storeAny = store as any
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
          'runtimeConfig',
          'targetMonth',
          'selectedBackcastTargets',
          'modelMode',
          'historyWindow',
          'forecastHorizon',
          'seasonalPeriod',
          'seasonalModel',
          'chartShowFittedLines',
          'chartShowCountryShare',
          'mapeDecayEnabled',
          'mapeDecayRate',
          'mapeSegmentWindows',
          'mapeShowTrendSignal',
          'residualCorrectionEnabled',
          'ensembleMaxModels',
          'enabledModels',
          'selectedSeasonalSeries',
          'countryModelDetailMap',
          'countryDiagnosticsMap',
          'bottomUpTotalForecast',
          'bottomUpTotalTimeline',
          'topDownTotalForecast',
          'topDownTotalTimeline',
          'topDownModelDetail',
          'reconciliationResults',
          'reconciliationAlgorithm',
          'countryAllModelsMap'
        ]
        const isFieldShallowEmpty = (v: unknown) =>
          v === undefined ||
          v === null ||
          (Array.isArray(v) && v.length === 0) ||
          (typeof v === 'object' && !Array.isArray(v) && Object.keys(v as object).length === 0)
        const isCurrentEffectivelyEmpty = (key: string, current: unknown) => {
          if (isFieldShallowEmpty(current)) return true
          if (key === 'insightControls' && current && typeof current === 'object') {
            const c = current as { model_recommendations?: unknown[] }
            return isFieldShallowEmpty(c.model_recommendations)
          }
          if (key === 'modelResults' && current && typeof current === 'object') {
            const keys = Object.keys(current as object)
            if (keys.length === 0) return true
            return keys.every((k) => isFieldShallowEmpty((current as Record<string, unknown>)[k]))
          }
          return false
        }
        const TRAINING_RESULT_KEYS_IN_CACHE = new Set([
          'totalSeriesRows',
          'countryStructureRows',
          'forecastTimelineRows',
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
          'modelDiagnostics'
        ])
        for (const key of RESULT_FIELDS) {
          const val = remote[key]
          if (val === undefined || val === null) continue
          const current = storeAny[key]
          if (TRAINING_RESULT_KEYS_IN_CACHE.has(key) || isCurrentEffectivelyEmpty(key, current)) {
            storeAny[key] = val
          }
        }
        const remoteHw =
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          (storeAny.insightControls as any)?.history_window ||
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
          (remote as any)?.last_trained_params?.history_window
        if (remoteHw && remoteHw > 0) {
          storeAny.historyWindow = remoteHw
        }
        if (!store.availableHistoryWindows.length || !store.availableSeasonalPeriods.length) {
          const runtimeResult = await getMarketInsightRuntimeConfig()
          if (runtimeResult.data) {
            store.availableHistoryWindows =
              runtimeResult.data.available_history_windows || store.availableHistoryWindows
            store.availableBackcastMonths =
              runtimeResult.data.available_backcast_months || store.availableBackcastMonths
            store.availableSeasonalPeriods =
              runtimeResult.data.available_seasonal_periods || store.availableSeasonalPeriods
            store.availableSeasonalModels =
              runtimeResult.data.available_seasonal_models || store.availableSeasonalModels
            // target month options built by caller (needs buildTargetMonthOptions)
            if (runtimeResult.data.available_models?.length) {
              store.availableModels = runtimeResult.data.available_models
            }
          }
        }
        await refreshCharts()
        if (store.modelDiagnostics?.is_time_series) {
          const selectedName = store.summary?.selected_model || ''
          let selectedModelKey = 'auto'
          const results = store.modelResults || {}
          for (const [key, row] of Object.entries(results as object)) {
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
            if ((row as any)?.model_name === selectedName) {
              selectedModelKey = key
              break
            }
          }
          try {
            const { data, error } = await getDiagnosticsBootstrap({
              model_key: selectedModelKey,
              horizon: store.forecastHorizon ?? 12,
              n_iterations: 200,
              recursive: true
            })
            if (data && !error) {
              store.diagnosticsBootstrap = data
            }
          } catch (e) {
            console.warn('[Insight] Bootstrap 获取失败（非致命）:', e)
          }
        }
        console.warn('[Insight] loadInsightCache 命中, summary=', !!store.summary)
        return true
      } catch (e) {
        console.error('[Insight] loadInsightCache 失败:', e)
        return false
      }
    })()
    cacheLoadingPromise.value = p
    return p
  }
}
