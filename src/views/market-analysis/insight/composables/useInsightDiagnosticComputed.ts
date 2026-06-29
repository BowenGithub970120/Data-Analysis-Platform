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
    const parts: string[] = []
    if (controls.residual_correction_enabled) parts.push('残差修正已启用')
    if (controls.ensemble_max_models && controls.ensemble_max_models > 1)
      parts.push(`集成上限 ${controls.ensemble_max_models} 个模型`)
    return parts.length ? parts.join('；') : '默认配置'
  })
  const featureConfigPreviewRows = computed(() => {
    const controls = currentControls.value
    if (!controls) return [] as Array<{ label: string; value: string }>
    return [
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
    modelDiagnosticCards,
    selectedTopFeatures,
    featureImportanceRows,
    selectedEnsembleWeights,
    featureConfigSummary,
    featureConfigPreviewRows
  }
}
