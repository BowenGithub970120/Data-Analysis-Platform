/**
 * useInsightCoreComputed
 * 预测基础 + 模型叙述 + 模型推荐 + currentControls + 国家排名 + 图表辅助
 *
 * 从 useInsightComputed 拆分（原 542 行），职责：核心业务 computed
 */
import { computed } from 'vue'
import type { MarketInsightControls } from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { SERIES_LABELS, COUNTRY_SUMMARY_ORDER, COUNTRY_SUMMARY_LABELS } from './useInsightState'
import { useInsightFormatters } from './useInsightFormatters'

interface CoreExternals {
  buildMonthRangeFromList: (values: string[]) => string[]
  calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
}

export function useInsightCoreComputed(externals: CoreExternals) {
  const store = useMarketInsightStore()
  const { buildMonthRangeFromList, calculateForecastHorizon } = externals
  const { formatDecimal } = useInsightFormatters()

  // ── 预测基础 ──────────────────────────────────────────────────
  const selectedBackcastTarget = computed(() => store.targetMonth || '')
  const forecastDelta = computed(() => store.summary?.forecast_compare.forecast_change || 0)
  const absoluteForecastChangeRatio = computed(() => {
    const prev = store.summary?.forecast_compare.previous_total_forecast || 0
    const diff = store.summary?.forecast_compare.forecast_change || 0
    return prev ? (diff / prev) * 100 : 0
  })
  const forecastDirectionLabel = computed(() => (forecastDelta.value >= 0 ? '上行' : '下行'))

  // ── Bottom-Up 加权指标（替换旧单模型指标） ──────────────────────
  const bottomUpWeightedMape = computed(() => {
    const map = store.countryModelDetailMap
    const entries = Object.values(map).filter(
      (d) => d.status === 'success' && d.backtest_mape != null && d.forecast_value > 0
    )
    if (!entries.length) return null
    const totalWeight = entries.reduce((s, d) => s + d.forecast_value, 0)
    return entries.reduce((s, d) => s + (d.backtest_mape! * d.forecast_value) / totalWeight, 0)
  })
  const bottomUpTotalRmse = computed(() => {
    const values = Object.values(store.countryModelDetailMap)
      .filter((d) => d.backtest_rmse != null)
      .map((d) => d.backtest_rmse! ** 2)
    return values.length ? Math.sqrt(values.reduce((a, b) => a + b, 0)) : null
  })
  const bottomUpSuccessCount = computed(
    () => Object.values(store.countryModelDetailMap).filter((d) => d.status === 'success').length
  )
  const bottomUpTotalCountries = computed(
    () => Object.keys(store.countryModelDetailMap).length || 9
  )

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
            chart_show_fitted_lines: store.chartShowFittedLines,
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

  // ── 层次调和：中文国家名 → 英文 key 映射 ────────────────────────
  const COUNTRY_NAME_TO_KEY: Record<string, string> = {
    巴西: 'brazil',
    阿根廷: 'argentina',
    澳大利亚: 'australia',
    乌拉圭: 'uruguay',
    其他国家: 'other_countries',
    新西兰: 'new_zealand',
    美国: 'usa'
  }

  // ── 当前选中算法的调和结果（优先于原始 forecast）───────────────
  const activeReconciliationResult = computed(() => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const results = store.reconciliationResults as Record<string, any> | null
    const algo = (store.reconciliationAlgorithm || 'ols') as string
    if (!results || !results[algo] || results[algo].status !== 'success') return null
    return results[algo]
  })

  const effectiveCountryForecast = computed(() => {
    const rc = activeReconciliationResult.value
    if (rc?.reconciled_forecasts) {
      const mapped: Record<string, number> = {}
      for (const [cnName, value] of Object.entries(rc.reconciled_forecasts)) {
        const key = COUNTRY_NAME_TO_KEY[cnName]
        if (key) mapped[key] = Number(value)
      }
      if (Object.keys(mapped).length > 0) return mapped
    }
    return (store.summary?.country_forecast || {}) as Record<string, number>
  })

  const effectiveTotalForecast = computed(() => {
    const rc = activeReconciliationResult.value
    if (rc?.reconciled_total != null) return Number(rc.reconciled_total)
    return Number(store.summary?.total_forecast || 0)
  })

  // ── 国家 / 排名 ───────────────────────────────────────────────
  const countryForecastRanking = computed(() =>
    Object.entries(effectiveCountryForecast.value)
      .filter(([, value]) => typeof value === 'number')
      .sort((a, b) => Number(b[1]) - Number(a[1]))
      .map(([key, value], index) => {
        const numericValue = Number(value)
        const total = effectiveTotalForecast.value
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
    const totalValue = effectiveTotalForecast.value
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

  return {
    selectedBackcastTarget,
    forecastDelta,
    absoluteForecastChangeRatio,
    forecastDirectionLabel,
    bottomUpWeightedMape,
    bottomUpTotalRmse,
    bottomUpSuccessCount,
    bottomUpTotalCountries,
    accuracyNarrative,
    confidenceNarrative,
    selectedModelBusinessLabel,
    modelTrustSignal,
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
    dualChartHeadline
  }
}
