/**
 * useInsightDiagnosticComputed
 * 季节分解 + 特征列树 + 诊断/特征 + 模型家族感知
 *
 * 从 useInsightComputed 拆分（原 542 行），职责：诊断视图与特征配置 computeds
 */
import { computed, type ComputedRef } from 'vue'
import type { MarketInsightChartRow, MarketInsightControls } from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { SERIES_LABELS } from './useInsightState'
import {
  buildInsightFeatureColumnTree,
  buildDecompKeyReverseMap,
  type FeatureTreeNode
} from './useFeatureColumnTree'
import { useInsightFormatters } from './useInsightFormatters'

interface DiagnosticExternals {
  currentControls: ComputedRef<MarketInsightControls | null>
}

export function useInsightDiagnosticComputed(externals: DiagnosticExternals) {
  const store = useMarketInsightStore()
  const { formatInteger } = useInsightFormatters()
  const { currentControls } = externals

  // ── 季节分解 ──────────────────────────────────────────────────
  const seasonalColKeyToDecompMap = computed(() => {
    const dataKeys = new Set(
      Object.keys(store.seasonalDecompositionMap).filter(
        (k) =>
          store.seasonalDecompositionMap[k] &&
          (store.seasonalDecompositionMap[k]!.trend.length > 0 ||
            store.seasonalDecompositionMap[k]!.seasonal.length > 0 ||
            store.seasonalDecompositionMap[k]!.residual.length > 0)
      )
    )
    if (dataKeys.size === 0) return new Map<string, string>()
    return buildDecompKeyReverseMap(
      store.availableColumns,
      dataKeys,
      store.seasonalDecompositionMap,
      SERIES_LABELS
    )
  })

  const currentSeasonalLabel = computed(() => {
    const selected = store.selectedSeasonalSeries
    if (selected.length === 0) return '未选择序列'
    return selected
      .map((colKey) => {
        const decompKey = seasonalColKeyToDecompMap.value.get(colKey)
        if (decompKey)
          return (
            store.seasonalDecompositionMap[decompKey]?.source_label ||
            SERIES_LABELS[decompKey] ||
            colKey
          )
        const col = store.availableColumns.find((c) => c.col_key === colKey)
        return col?.col_label || colKey
      })
      .join('、')
  })

  const selectedSeasonalKeys = computed(() => {
    return store.selectedSeasonalSeries
      .map((colKey) => seasonalColKeyToDecompMap.value.get(colKey))
      .filter((k): k is string => !!k)
      .filter((k) => {
        const d = store.seasonalDecompositionMap[k]
        return d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
      })
  })

  const currentSeasonalDecomposition = computed(() => {
    return selectedSeasonalKeys.value.map((k) => store.seasonalDecompositionMap[k]!).filter(Boolean)
  })

  // ── 特征列树（供 FactorAnalysisPanel ElTreeSelect 使用） ─────────
  const featureColumnTree = computed<FeatureTreeNode[]>(() => {
    if (store.featureColumnSchema?.feature_tree?.length) {
      return store.featureColumnSchema.feature_tree as FeatureTreeNode[]
    }
    return buildInsightFeatureColumnTree(store.availableColumns)
  })

  const featureColumnLeafMap = computed(() => {
    const map = new Map<string, string>()
    for (const col of store.availableColumns) {
      map.set(col.col_key, col.col_label)
    }
    return map
  })

  // ── 国家序列辅助 ───────────────────────────────────────────────
  const hasCountrySeriesData = (key: string) =>
    store.countryStructureRows.some((row) => row[key as keyof MarketInsightChartRow] !== undefined)

  // ── 模型家族感知（供诊断面板条件渲染） ─────────────────────────
  const currentModelFamily = computed(
    () => store.summary?.selected_model_metrics.model_family || ''
  )
  const isFeatureModel = computed(() => {
    const family = currentModelFamily.value
    return (
      family === 'feature_regression' ||
      family === 'xgboost_regression' ||
      family === 'residual_regression'
    )
  })
  const isEnsembleModel = computed(() => currentModelFamily.value === 'ensemble')

  // ── 诊断 / 特征 ───────────────────────────────────────────────
  const featureLagOptions = computed(
    () => currentControls.value?.feature_lag_options || [1, 2, 3, 6, 12]
  )
  const featureRollingWindowOptions = computed(
    () =>
      store.runtimeConfig?.feature_rolling_windows ||
      currentControls.value?.feature_rolling_windows || [3, 6]
  )
  const modelDiagnosticCards = computed(() => {
    const metrics = store.summary?.selected_model_metrics
    if (!metrics) return [] as Array<{ label: string; value: string; desc: string }>
    return [
      {
        label: '特征数',
        value: metrics.feature_count ? formatInteger(metrics.feature_count) : '—',
        desc: '当前模型实际纳入的特征数量'
      },
      {
        label: '残差修正',
        value:
          metrics.residual_correction_applied === true
            ? '已启用'
            : metrics.residual_correction_applied === false
              ? '未启用'
              : '—',
        desc: '是否在基础回归后继续进行偏差修正'
      },
      {
        label: '集成成员',
        value: metrics.ensemble_members?.length ? `${metrics.ensemble_members.length} 个` : '—',
        desc: '混合集成时参与加权的基模型数量'
      }
    ]
  })
  const selectedTopFeatures = computed(
    () => store.summary?.selected_model_metrics.top_features || []
  )
  const featureImportanceRows = computed(() => {
    const metrics = store.summary?.selected_model_metrics
    const topFeatures = metrics?.top_features || []
    const total = Math.max(topFeatures.length, 1)
    return topFeatures.map((name, index) => ({
      name,
      score: Number((((total - index) / total) * 100).toFixed(1)),
      tone: index < 2 ? 'strong' : index < 5 ? 'medium' : 'soft'
    }))
  })
  const selectedEnsembleWeights = computed(() =>
    Object.entries(store.summary?.selected_model_metrics.ensemble_weights || {})
      .map(([name, weight]) => ({ name, weight: Number(weight || 0) }))
      .sort((a, b) => b.weight - a.weight)
  )
  const featureConfigSummary = computed(() => {
    const controls = currentControls.value
    if (!controls) return '特征配置待返回'
    const lags = (controls.selected_feature_lags || []).join(' / ') || '默认滞后'
    const rolling = (controls.feature_rolling_windows || []).join(' / ') || '默认滚动'
    const exogenous = [
      controls.feature_include_arrive ? '到港' : null,
      controls.feature_include_shipment ? '装船' : null,
      controls.feature_include_price ? '价格' : null
    ]
      .filter(Boolean)
      .join('、')
    return `滞后 ${lags}；滚动 ${rolling}；${controls.feature_calendar_enabled ? '启用日历特征' : '关闭日历特征'}${exogenous ? `；外部特征 ${exogenous}` : ''}`
  })
  const featureConfigPreviewRows = computed(() => {
    const controls = currentControls.value
    if (!controls) return [] as Array<{ label: string; value: string }>
    return [
      { label: '滞后阶数', value: (controls.selected_feature_lags || []).join(', ') || '—' },
      { label: '滚动窗口', value: (controls.feature_rolling_windows || []).join(', ') || '—' },
      { label: '日历特征', value: controls.feature_calendar_enabled ? '启用' : '关闭' },
      { label: '到港特征', value: controls.feature_include_arrive ? '启用' : '关闭' },
      { label: '装船特征', value: controls.feature_include_shipment ? '启用' : '关闭' },
      { label: '价格特征', value: controls.feature_include_price ? '启用' : '关闭' },
      { label: '残差修正', value: controls.residual_correction_enabled ? '启用' : '关闭' },
      {
        label: '集成上限',
        value: controls.ensemble_max_models ? String(controls.ensemble_max_models) : '—'
      }
    ]
  })

  return {
    seasonalColKeyToDecompMap,
    currentSeasonalLabel,
    currentSeasonalDecomposition,
    selectedSeasonalKeys,
    featureColumnTree,
    featureColumnLeafMap,
    hasCountrySeriesData,
    currentModelFamily,
    isFeatureModel,
    isEnsembleModel,
    featureLagOptions,
    featureRollingWindowOptions,
    modelDiagnosticCards,
    selectedTopFeatures,
    featureImportanceRows,
    selectedEnsembleWeights,
    featureConfigSummary,
    featureConfigPreviewRows
  }
}
