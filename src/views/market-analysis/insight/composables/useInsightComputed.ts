// @ts-nocheck
/**
 * useInsightComputed
 * 行情分析页：所有业务 computed（约40个）
 *
 * 所有响应式状态通过 Pinia Store (useMarketInsightStore) 访问
 * 仅依赖 useInsightFormatters 纯函数 + actions 的 calculateForecastHorizon
 */
import { computed } from 'vue'
import type {
  ForecastIntervalPayload,
  MarketInsightAvailableColumn,
  MarketInsightControls,
  MarketInsightChartRow,
  MarketInsightForecastBreakdownRow,
  MarketInsightRuntimeConfig,
  MarketInsightSeriesDecomposition,
  MarketInsightSummary
} from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import {
  SERIES_LABELS,
  COUNTRY_KEYS,
  COUNTRY_SUMMARY_ORDER,
  COUNTRY_SUMMARY_LABELS
} from './useInsightState'
import {
  buildInsightFeatureColumnTree,
  buildDecompKeyReverseMap,
  type FeatureTreeNode
} from './useFeatureColumnTree'
import { useInsightFormatters } from './useInsightFormatters'

/** 需要外部注入的函数（避免循环依赖） */
interface InsightComputedExternals {
  buildMonthRangeFromList: (values: string[]) => string[]
  calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
}

export function useInsightComputed(externals: InsightComputedExternals) {
  const store = useMarketInsightStore()
  const { buildMonthRangeFromList, calculateForecastHorizon } = externals
  const { formatTon, formatPercent, formatDecimal, formatInteger } = useInsightFormatters()

  // ── 预测基础 ──────────────────────────────────────────────────
  const selectedBackcastTarget = computed(() => store.targetMonth || '' || '')
  const forecastDelta = computed(() => store.summary?.forecast_compare.forecast_change || 0)
  const absoluteForecastChangeRatio = computed(() => {
    const prev = store.summary?.forecast_compare.previous_total_forecast || 0
    const diff = store.summary?.forecast_compare.forecast_change || 0
    return prev ? (diff / prev) * 100 : 0
  })
  const forecastDirectionLabel = computed(() => (forecastDelta.value >= 0 ? '上行' : '下行'))

  // ── 模型叙述 ──────────────────────────────────────────────────
  const accuracyNarrative = computed(() => {
    const mape = store.summary?.selected_model_metrics.mape
    if (mape === undefined || mape === null || Number.isNaN(mape)) return '误差信息待返回'
    if (mape <= 5) return '误差很低，可作为强参考'
    if (mape <= 10) return '误差可控，适合作为经营参考'
    return '误差偏高，建议结合经验判断'
  })
  const confidenceNarrative = computed(() => {
    const confidence = store.summary?.confidence_level || ''
    if (confidence.includes('高')) return '结果稳定度较强，可直接进入业务讨论'
    if (confidence.includes('中')) return '可作为主参考，但建议结合经验复核'
    if (confidence.includes('低')) return '建议谨慎使用，并结合上下游信息复判'
    return '等待系统返回可信度判断'
  })
  const selectedModelBusinessLabel = computed(() => {
    const family = store.summary?.selected_model_metrics.model_family
    const modelName = store.summary?.selected_model
    const usesAutoregression = store.summary?.selected_model_metrics.uses_autoregression
    if (family === 'seasonal_baseline' || modelName === '季节性朴素')
      return '参考上一年同月水平，适合季节性较稳定的月份节奏判断'
    if (family === 'moving_average' || modelName === '滚动均值')
      return '用最近若干期平均水平平滑短期波动，适合稳健估计'
    if (family === 'regression' || modelName === '到港滞后回归')
      return '利用到港链路的滞后关系解释未来进口变化，偏业务解释型'
    if (family === 'autoregressive' || modelName === '自回归')
      return '直接参考历史自身节奏判断下一期变化，适合延续性较强的走势'
    if (family === 'seasonal_regression' || modelName === '季节趋势回归')
      return '同时识别长期趋势、月度季节性与近期惯性，适合兼具趋势和淡旺季特征的序列'
    if (family === 'feature_regression' || modelName === '特征工程回归')
      return '把多阶滞后、滚动波动、月份季度和外部线索一起纳入，适合更复杂的月度变化结构'
    if (family === 'residual_regression' || modelName === '残差修正回归')
      return '先做特征工程回归，再对系统性偏差做二次修正，适合追求更高精度与更稳结果'
    if (family === 'ensemble' || modelName === '混合集成')
      return '融合多种预测方法的结果，优先降低单模型偏差并提升稳健性'
    if (modelName === 'ARIMA')
      return '通过自动定阶的ARIMA模型捕捉序列的自相关与趋势结构，适合平稳或差分后平稳的序列'
    if (modelName === 'SARIMA')
      return '在ARIMA基础上加入季节项，同时识别趋势与月度周期性，适合季节性明显的序列'
    if (modelName === 'ARIMAX') return '在ARIMA基础上引入外生变量，利用外部特征增强预测精度'
    if (modelName === 'SARIMAX')
      return '同时捕捉季节性结构、趋势自相关与多维特征影响，适合特征丰富且有季节性的序列'
    if (family === 'arima') return 'ARIMA族模型：自动定阶捕捉序列的自相关、趋势与季节结构'
    return usesAutoregression ? '参考历史自身节奏的时间序列方法' : '偏解释型的稳健预测方法'
  })
  const modelTrustSignal = computed(() => {
    if (store.summary?.selected_model_metrics.white_noise_pass === 1)
      return '残差白噪声检验通过，稳定性较好'
    if (store.summary?.selected_model_metrics.white_noise_pass === 0)
      return '残差仍有结构性波动，需谨慎理解'
    return '暂未返回残差稳定性结论'
  })
  const summaryTextSections = computed(() => {
    const raw = String(store.summary?.summary_text || '').trim()
    if (!raw) return [] as string[]
    return raw
      .split(/(?=【)/)
      .map((item) => item.trim())
      .filter(Boolean)
  })
  const executiveSummary = computed(() => {
    const month = store.summary?.target_month || '目标月份'
    const total = formatTon(store.summary?.total_forecast)
    const confidence = store.summary?.confidence_level || '待评估'
    const direction = forecastDelta.value >= 0 ? '较上一期上行' : '较上一期下行'
    return `${month} 预计进口 ${total}，${direction}，当前判断为${confidence}。`
  })

  // ── 模型推荐 ──────────────────────────────────────────────────
  const recommendedModelLabel = computed(() => {
    const recommendedMode = currentControls.value?.recommended_model_mode
    if (!recommendedMode) return '待生成'
    return (
      currentControls.value?.model_recommendations?.find((item) => item.value === recommendedMode)
        ?.label ||
      store.availableModels.find((item) => item.value === recommendedMode)?.label ||
      recommendedMode
    )
  })
  const uncertaintyLevelLabel = computed(() => {
    const level = store.forecastInterval?.uncertainty_level
    if (level === 'low') return '低不确定性'
    if (level === 'medium') return '中等不确定性'
    if (level === 'high') return '高不确定性'
    return '待生成'
  })
  const parameterSourceSummary = computed(() => {
    const modeLabel =
      store.availableModels.find((item) => item.value === store.modelMode)?.label || '自动优选'
    const history = `${store.historyWindow}期历史窗口`
    const seasonal = `${store.seasonalPeriod}期季节周期`
    return `${modeLabel}；${history}、${seasonal}前端可调，其余模型参数自动估计`
  })
  const parameterSourceShortLabel = computed(() => {
    if (store.modelMode === 'recommended') return '系统推荐 + 前端参数'
    if (store.modelMode === 'auto') return '自动优选 + 前端参数'
    return '人工指定 + 前端参数'
  })

  // ── currentControls（综合计算属性） ────────────────────────────
  const currentControls = computed<MarketInsightControls | null>(
    () =>
      store.insightControls ||
      (store.summary
        ? {
            horizon: calculateForecastHorizon(store.targetMonth),
            model_mode: store.modelMode,
            history_window: store.historyWindow,
            target_month: store.targetMonth || '',
            latest_actual_month:
              store.summary.quality?.month_end_end?.slice(0, 7) ||
              store.summary.quality?.raw_end?.slice(0, 7),
            seasonal_period: store.seasonalPeriod,
            seasonal_model: store.seasonalModel,
            min_train_size: store.runtimeConfig?.min_train_size,
            backtest_horizon: store.runtimeConfig?.backtest_horizon,
            rolling_mean_window: store.runtimeConfig?.rolling_mean_window,
            country_share_window: store.runtimeConfig?.country_share_window,
            interval_min_ratio: store.runtimeConfig?.interval_min_ratio,
            scenario_optimistic_pct: store.runtimeConfig?.scenario_optimistic_pct,
            scenario_pessimistic_pct: store.runtimeConfig?.scenario_pessimistic_pct,
            feature_lag_options: store.runtimeConfig?.feature_lag_options,
            selected_feature_lags: store.runtimeConfig?.selected_feature_lags,
            feature_rolling_windows: store.runtimeConfig?.feature_rolling_windows,
            feature_calendar_enabled: store.runtimeConfig?.feature_calendar_enabled,
            feature_include_arrive: store.runtimeConfig?.feature_include_arrive,
            feature_include_shipment: store.runtimeConfig?.feature_include_shipment,
            feature_include_price: store.runtimeConfig?.feature_include_price,
            residual_correction_enabled: store.runtimeConfig?.residual_correction_enabled,
            ensemble_max_models: store.runtimeConfig?.ensemble_max_models,
            model_strategy:
              store.modelMode === '系统推荐'
                ? 'recommended'
                : store.modelMode === '自动优选'
                  ? 'auto'
                  : 'manual',
            recommended_model_mode: undefined,
            recommended_model_reason: undefined,
            model_recommendations: [],
            chart_show_forecast_band: store.chartShowForecastBand,
            chart_show_country_share: store.chartShowCountryShare,
            available_models: store.availableModels,
            available_horizons: store.runtimeConfig?.available_horizons || [],
            available_history_windows: store.availableHistoryWindows,
            available_target_months: store.availableTargetMonths,
            available_backcast_months: store.availableBackcastMonths,
            available_seasonal_periods: store.availableSeasonalPeriods,
            available_seasonal_models: store.availableSeasonalModels,
            default_backcast_targets: store.selectedBackcastTargets
          }
        : null)
  )

  const selectedVsRecommendedAlert = computed(() => {
    const selected = store.summary?.selected_model || ''
    const recommended = recommendedModelLabel.value
    const reason = currentControls.value?.recommended_model_reason || ''
    if (!selected || !recommended || recommended === '待生成' || selected === recommended)
      return null
    return {
      title: '当前采用模型与系统推荐不一致',
      desc: reason
        ? `系统当前优先建议使用"${recommended}"。本次实际采用为"${selected}"，建议在经营汇报时同时说明采用差异与推荐依据：${reason}`
        : `系统当前优先建议使用"${recommended}"，但本次实际采用为"${selected}"。建议在经营汇报时补充采用差异说明。`
    }
  })

  // ── 国家 / 排名 ───────────────────────────────────────────────
  const countryForecastRanking = computed(() =>
    Object.entries(store.summary?.country_forecast || {})
      .filter(([, value]) => typeof value === 'number')
      .sort((a, b) => Number(b[1]) - Number(a[1]))
      .map(([key, value], index) => {
        const numericValue = Number(value)
        const total = Number(store.summary?.total_forecast || 0)
        return {
          rank: index + 1,
          key,
          label: SERIES_LABELS[key] || key,
          value: numericValue,
          share: total > 0 ? (numericValue / total) * 100 : 0
        }
      })
  )
  const topCountryShareSummary = computed(() => {
    const totalValue = Number(store.summary?.total_forecast || 0)
    const rankingMap = new Map(countryForecastRanking.value.map((item) => [item.key, item]))
    return COUNTRY_SUMMARY_ORDER.filter((key) => key !== 'total_import').map(
      (key, displayIndex) => {
        const ranked = rankingMap.get(key)
        const value = ranked?.value ?? 0
        const share = totalValue > 0 ? (Number(value) / totalValue) * 100 : 0
        const deltaText =
          displayIndex === 0
            ? '当前份额最高'
            : `较第1名低 ${(share > 0 ? (rankingMap.get(COUNTRY_SUMMARY_ORDER[1])?.share || 0) - share : 0).toFixed(1)}pct`
        return {
          rank: displayIndex + 1,
          label: COUNTRY_SUMMARY_LABELS[key],
          value,
          share,
          deltaText
        }
      }
    )
  })
  const rankedModelRecommendations = computed(() =>
    (currentControls.value?.model_recommendations || [])
      .slice()
      .sort((a, b) => b.priority - a.priority)
  )
  const topCountryForecasts = computed(() =>
    countryForecastRanking.value.slice(0, 3).map((item) => ({
      label: item.label,
      value: item.value,
      share: item.share
    }))
  )
  const countryContributionSummary = computed(() => {
    if (!topCountryForecasts.value.length) return '主要来源国贡献数据待返回'
    return `重点关注 ${topCountryForecasts.value.map((item) => `${item.label}${formatDecimal(item.value)}`).join('、')}`
  })

  // ── 图表辅助 ──────────────────────────────────────────────────
  const dualChartMonths = computed(() => {
    const allMonths = new Set<string>()
    store.totalSeriesRows.forEach((row) => allMonths.add(row.month))
    store.countryStructureRows.forEach((row) => allMonths.add(row.month))
    store.forecastTimelineRows.forEach((row) => allMonths.add(row.month))
    return buildMonthRangeFromList(Array.from(allMonths))
  })
  const dualChartHeadline = computed(() => {
    const first = countryForecastRanking.value[0]
    if (!first) return '当前重点来源国占比待返回'
    return `${store.summary?.target_month || '目标月份'} 预计 ${first.label} 占比领先，为 ${first.share.toFixed(1)}%`
  })

  // ── 管理层叙述 ────────────────────────────────────────────────
  const executiveBulletPoints = computed(() => [
    `主模型为${store.summary?.selected_model || '—'}，${selectedModelBusinessLabel.value}`,
    `历史平均误差率 ${formatPercent(store.summary?.selected_model_metrics.mape)}，${accuracyNarrative.value}`,
    `当前稳定性判断：${modelTrustSignal.value}`
  ])
  const managementStatement = computed(() => {
    const month = store.summary?.target_month || '目标月份'
    return `${month} 预测总进口量为 ${formatTon(store.summary?.total_forecast)}，预测置信度为 ${store.summary?.confidence_level || '待评估'}，建议将其作为下阶段采购与跟单节奏的主参考。`
  })
  const managementActions = computed(() => [
    `${forecastDirectionLabel.value === '上行' ? '准备承接增量需求' : '控制节奏避免高估需求'}`,
    `${accuracyNarrative.value}，汇报时建议附带"模型误差区间"口径。`
  ])
  const emptyStateMessage = computed(() => {
    if (store.loading) return '' // 已有缓存时保留旧结果，用 v-loading 遮罩提示
    if (!store.summary) return '暂无可展示的行情分析结果，请先确认已导入进口数据。'
    if (!store.totalSeriesRows.length && !store.forecastTimelineRows.length)
      return '暂无趋势数据，请调整目标月份或重新同步数据源。'
    return ''
  })

  // ── 季节分解 ──────────────────────────────────────────────────
  /**
   * col_key → decompKey 反向映射（基于 availableColumns + seasonalDecompositionMap）
   * 供 selectedSeasonalKeys 将下拉选中值(col_key)转为图表查找键(decompKey)
   */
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
        // fallback: 直接用 col_label
        const col = store.availableColumns.find((c) => c.col_key === colKey)
        return col?.col_label || colKey
      })
      .join('、')
  })

  /** 当前选中有数据的 decompKey 集合（供图表渲染使用） */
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
  /** 从 availableColumns 扁平列表构建动态 3~4 级树（共享构建器） */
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
    selectedBackcastTarget,
    forecastDelta,
    absoluteForecastChangeRatio,
    forecastDirectionLabel,
    accuracyNarrative,
    confidenceNarrative,
    selectedModelBusinessLabel,
    modelTrustSignal,
    summaryTextSections,
    executiveSummary,
    recommendedModelLabel,
    uncertaintyLevelLabel,
    parameterSourceSummary,
    parameterSourceShortLabel,
    currentControls,
    selectedVsRecommendedAlert,
    countryForecastRanking,
    topCountryShareSummary,
    rankedModelRecommendations,
    topCountryForecasts,
    countryContributionSummary,
    dualChartMonths,
    dualChartHeadline,
    executiveBulletPoints,
    managementStatement,
    managementActions,
    emptyStateMessage,
    seasonalColKeyToDecompMap,
    currentSeasonalLabel,
    currentSeasonalDecomposition,
    selectedSeasonalKeys,
    featureLagOptions,
    featureRollingWindowOptions,
    modelDiagnosticCards,
    selectedTopFeatures,
    featureImportanceRows,
    selectedEnsembleWeights,
    featureConfigSummary,
    featureConfigPreviewRows,
    hasCountrySeriesData,
    // 模型家族感知
    currentModelFamily,
    isFeatureModel,
    isEnsembleModel,
    // 特征列树（FactorAnalysisPanel ElTreeSelect 数据源）
    featureColumnTree,
    featureColumnLeafMap
  }
}
