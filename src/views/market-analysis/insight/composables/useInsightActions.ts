/**
 * useInsightActions
 * 行情洞察页：编排入口，委托给 4 个子模块
 *   - useInsightTraining.ts: 训练触发/轮询/锁恢复/中止
 *   - useInsightCache.ts:    后端缓存加载/merge
 *   - useInsightPageData.ts: 首次数据加载（完整报告）
 *   - useInsightSettings.ts: 版本管理/运行时配置/设置面板回调
 */
import { getMarketInsightRuntimeConfig } from '@/api/market/market-insight'
import type { MarketInsightRuntimeConfig } from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { useMarketInsightModelStore } from '@/store/modules/market-insight'
import { useInsightFormatters } from './useInsightFormatters'
import { loadInsightCache } from './useInsightCache'
import { loadPageData } from './useInsightPageData'
import {
  runTraining,
  checkTrainingOnMount,
  pollTrainingCompletion,
  resetTrainingLock
} from './useInsightTraining'
import {
  saveCurrentVersion,
  deleteForecastVersionFn,
  restoreForecastVersionFn,
  saveRuntimeConfigAndReload,
  onSettingsSaved
} from './useInsightSettings'

// ── 公共 payload 构建器（供 SettingsPanel / Actions 共用）────────────
/**
 * 从 Store 当前状态构建完整的运行时配置 payload
 * @param includeUIParams 是否包含前端独立参数（chart_focus/model_mode 等）
 */
export function buildRuntimePayload(includeUIParams: boolean = false): MarketInsightRuntimeConfig {
  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  const rc = store.runtimeConfig || {}
  const base: Record<string, unknown> = {
    ...rc,
    seasonal_period: store.seasonalPeriod,
    seasonal_model: store.seasonalModel,
    chart_show_fitted_lines: store.chartShowFittedLines,
    chart_show_country_share: store.chartShowCountryShare,
    mape_decay_enabled: store.mapeDecayEnabled,
    mape_decay_rate: store.mapeDecayRate,
    mape_segment_windows: store.mapeSegmentWindows,
    mape_show_trend_signal: store.mapeShowTrendSignal,
    residual_correction_enabled: store.residualCorrectionEnabled,
    ensemble_max_models: store.ensembleMaxModels
  }
  if (includeUIParams) {
    Object.assign(base, {
      chart_focus: store.chartFocus,
      chart_metric_mode: store.chartMetricMode,
      model_mode: store.modelMode,
      history_window: store.historyWindow,
      target_month: store.targetMonth || undefined,
      backcast_targets: store.selectedBackcastTargets.length
        ? store.selectedBackcastTargets
        : undefined,
      model_params:
        Object.keys(modelStore.formValues).length > 0
          ? JSON.stringify(modelStore.formValues)
          : undefined
    })
  }
  return base as unknown as MarketInsightRuntimeConfig
}

/** 图表刷新桥：各 Tab 自持图表实例，页面只需下发一次重绘/重算尺寸信号 */
export interface InsightChartsBridge {
  refreshCharts: () => Promise<void>
}

/** 传入 charts 桥即可，其余状态从 Store 读取 */
export function useInsightActions(chartsModule: InsightChartsBridge) {
  const store = useMarketInsightStore()
  const { parseMonthText } = useInsightFormatters()
  const refreshCharts = chartsModule.refreshCharts

  // ── buildTargetMonthOptions ──────────────────────────────────
  const buildTargetMonthOptions = (sourceMonths: string[], currentMonth?: string) => {
    const latestActualMonth =
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      currentMonth ||
      ''
    const reference = parseMonthText(latestActualMonth)
    const futureMonths: string[] = []
    if (reference) {
      const offsetMonth = (baseYear: number, baseMonth: number, delta: number) => {
        let year = baseYear
        let month = baseMonth + delta
        while (month <= 0) {
          month += 12
          year -= 1
        }
        while (month > 12) {
          month -= 12
          year += 1
        }
        return `${year}-${String(month).padStart(2, '0')}`
      }
      for (let i = 1; i <= 12; i++) {
        futureMonths.push(offsetMonth(reference.year, reference.month, i))
      }
    }
    if (
      currentMonth &&
      /^\d{4}-\d{2}$/.test(currentMonth) &&
      !futureMonths.includes(currentMonth)
    ) {
      futureMonths.push(currentMonth)
      futureMonths.sort()
    }
    return futureMonths
  }

  // ── calculateForecastHorizon ─────────────────────────────────
  const calculateForecastHorizon = (selectedTargetMonth?: string | string[]) => {
    const latestActualMonth =
      store.summary?.quality?.month_end_end?.slice(0, 7) ||
      store.summary?.quality?.raw_end?.slice(0, 7) ||
      ''
    const target = selectedTargetMonth || store.targetMonth || ''
    const latest = parseMonthText(latestActualMonth)
    const selected = parseMonthText(target as string)
    if (!latest || !selected) return 1
    const diff = (selected.year - latest.year) * 12 + (selected.month - latest.month)
    return Math.max(1, diff)
  }

  // ── 组装子模块（依赖注入）──────────────────────────────────
  const cacheFn = loadInsightCache(refreshCharts)
  const pageDataFn = loadPageData(buildTargetMonthOptions, refreshCharts)
  const trainingFn = runTraining(refreshCharts)

  // training poll 需要 cacheFn 来重载结果
  // 通过在 pollTrainingCompletion 内部调用 loadInsightCache 实现
  // 为保持接口一致，这里包装一层
  const wrappedPollCompletion = async () => {
    await pollTrainingCompletion()()
    // 轮询完成后自动重载缓存
    await cacheFn({ force: true })
  }

  return {
    loadPageData: pageDataFn,
    loadInsightCache: cacheFn,
    refreshCharts,
    saveCurrentVersion: saveCurrentVersion(),
    deleteForecastVersion: deleteForecastVersionFn(),
    restoreForecastVersion: restoreForecastVersionFn(),
    saveRuntimeConfigAndReload: saveRuntimeConfigAndReload(cacheFn),
    onSettingsSaved: onSettingsSaved(),
    calculateForecastHorizon,
    buildTargetMonthOptions,
    checkTrainingOnMount: checkTrainingOnMount(),
    pollTrainingCompletion: wrappedPollCompletion,
    resetTrainingLock: resetTrainingLock(wrappedPollCompletion),
    runTraining: trainingFn,
    // 供 onMounted 加载运行时配置
    getMarketInsightRuntimeConfig
  }
}

// 重新导出子模块，保持兼容性
export { loadInsightCache } from './useInsightCache'
export { loadPageData } from './useInsightPageData'
