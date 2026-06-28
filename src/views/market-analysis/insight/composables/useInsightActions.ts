/**
 * useInsightActions
 * 行情分析页：数据加载 + 版本管理 + 运行参数保存
 *
 * 所有响应式状态通过 Pinia Store (useMarketInsightStore) 访问
 */
import { nextTick, ref } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import { authFetch } from '@/utils/http/auth-fetch'
import {
  getMarketInsightReport,
  getMarketInsightRuntimeConfig,
  getMarketInsightAvailableColumns,
  getDiagnosticsBootstrap,
  saveMarketInsightForecastVersion,
  saveMarketInsightRuntimeConfig,
  setMarketInsightTargetConfig,
  deleteMarketInsightForecastVersion
} from '@/api/market/market-insight'
import {
  loadUserState,
  getTrainingStatus,
  clearTrainingStatus
} from '@/api/market/market-insight-state'
import type {
  MarketInsightModelResultRow,
  MarketInsightRuntimeConfig
} from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { useMarketInsightModelStore } from '@/store/modules/market-insight'
import { useInsightFormatters } from './useInsightFormatters'
import { buildDecompKeyReverseMap } from './useFeatureColumnTree'
import { SERIES_LABELS } from './useInsightState'
import type { useInsightCharts } from './useInsightCharts'

// ── 公共 payload 构建器（供 SettingsPanel / Actions 共用）────────────
/**
 * 从 Store 当前状态构建完整的运行时配置 payload
 * @param includeUIParams 是否包含前端独立参数（chart_focus/model_mode 等）
 *   - SettingsPanel 的「保存并应用」传 true（全量写入后端）
 *   - Actions 的快速保存传 false（仅同步显示偏好 + 季节参数）
 */
export function buildRuntimePayload(includeUIParams: boolean = false): MarketInsightRuntimeConfig {
  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  const rc = store.runtimeConfig || {}
  const base: Record<string, unknown> = {
    ...rc,
    seasonal_period: store.seasonalPeriod,
    seasonal_model: store.seasonalModel,
    chart_show_forecast_band: store.chartShowForecastBand,
    chart_show_country_share: store.chartShowCountryShare,
    mape_decay_enabled: store.mapeDecayEnabled,
    mape_decay_rate: store.mapeDecayRate,
    mape_segment_windows: store.mapeSegmentWindows,
    mape_show_trend_signal: store.mapeShowTrendSignal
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

/** 传入 charts 模块的 refreshCharts 即可，其余状态从 Store 读取 */
export function useInsightActions(chartsModule: ReturnType<typeof useInsightCharts>) {
  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  const { parseMonthText, buildMonthRange } = useInsightFormatters()
  const refreshCharts = chartsModule.refreshCharts

  // ── buildTargetMonthOptions（需要 summary 状态，放在 actions 层） ──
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

  // ── calculateForecastHorizon ──────────────────────────────────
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

  // ── loadInsightCache：从后端 /user-state 缓存加载训练结果 ───────────
  // 关键设计：训练完成后，store 通过 watch + saveUserState 把结果（summary、totalSeriesRows、
  //          modelResults 等）持久化到后端 user-state。再次进入页面或保存设置时，
  //          应该**直接读缓存**而不是再跑一次 /report 重新训练（2-3 分钟）。
  // 行为：
  //   1. 调 loadUserState() 拿后端缓存
  //   2. 把缓存字段塞回 store（覆盖同名字段，未提供的字段保留 store 当前值）
  //   3. 调 getMarketInsightRuntimeConfig() 补全 availableXxx 下拉选项
  //   4. 调 refreshCharts() 重绘
  //   5. 返回 true（命中缓存）/ false（缓存为空，需调用方 fallback 到 loadPageData）
  const cacheLoadingPromise = ref<Promise<boolean> | null>(null)
  const loadInsightCache = async (opts?: { force?: boolean }): Promise<boolean> => {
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
          'chartShowForecastBand',
          'chartShowCountryShare',
          'mapeDecayEnabled',
          'mapeDecayRate',
          'mapeSegmentWindows',
          'mapeShowTrendSignal',
          'enabledModels',
          'dataSourceMode',
          'targetCol',
          'targetLabel',
          'selectedFeatureColumns',
          'selectedSeasonalSeries'
        ]
        // ── 关键修复：smart merge，不要用后端 user-state 覆盖 localStorage 中已有的「用户最新选择」 ──
        // 之前无脑 `storeAny[key] = remote[key]` 会把刚被 switchDisplayedModel 切到新模型的
        // summary / modelMode 全部回退到 user-state 中的旧值（user-state 走 watch + 2s debounce，
        // 刚切完还没落盘）。
        // 规则：
        //   ① 刷新场景：localStorage 已有用户最新值（对象/数组非空）→ 不被 user-state 覆盖 ✓
        //   ② 新设备场景：localStorage 是默认空值（null/空对象/空数组）→ 用 user-state 初始化 ✓
        // 关键修复：上面 isEmpty 只看顶层——`insightControls={model_recommendations:[]}` 这种
        // 「对象非空、但里面数组空」的脏状态会让 merge 误判"已存在" → 后端有数据也拉不回。
        // 对 insightControls / modelResults 加一层深度判定：核心字段空时视作空。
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
            // modelResults 是 Record<modelName, row>，空对象 / 没有 row 都算空
            const keys = Object.keys(current as object)
            if (keys.length === 0) return true
            return keys.every((k) => isFieldShallowEmpty((current as Record<string, unknown>)[k]))
          }
          return false
        }
        // ── 训练结果字段始终以后端 user-state 为权威源（与 store init TRAINING_RESULT_KEYS 一致）──
        // smart merge 会导致 localStorage 中的旧 totalSeriesRows（如 24 条）拒绝后端新数据（48 条）覆盖，
        // 造成图表始终显示旧窗口数据。训练结果必须强制同步。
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
        // ── 同步 historyWindow：从后端 insightControls / last_trained_params 恢复 ──
        // smart merge 不会覆盖 historyWindow（默认 18 非空），需显式同步，
        // 否则 dataZoom 仍按旧窗口计算可视范围。
        const remoteHw =
          (storeAny.insightControls as any)?.history_window ||
          (remote as any)?.last_trained_params?.history_window
        if (remoteHw && remoteHw > 0) {
          storeAny.historyWindow = remoteHw
        }
        // 补全 availableXxx 列表（缓存里通常没有这些下拉选项，需要从 runtime-config 拿）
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
            store.availableTargetMonths = buildTargetMonthOptions(
              runtimeResult.data.available_target_months || [],
              runtimeResult.data.target_month || store.targetMonth || ''
            )
            if (runtimeResult.data.available_models?.length) {
              store.availableModels = runtimeResult.data.available_models
            }
          }
        }
        await refreshCharts()
        // ── 缓存命中后，异步拉取 Bootstrap 置信区间（非阻塞，失败不中断流程）──
        if (store.modelDiagnostics?.is_time_series) {
          // 从 modelResults 反查当前选中模型的英文 key
          const selectedName = store.summary?.selected_model || ''
          let selectedModelKey = 'auto'
          const results = store.modelResults || {}
          for (const [key, row] of Object.entries(results)) {
            if (row.model_name === selectedName) {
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

  // ── loadPageData 竞态保护 ─────────────────────────────
  const loadPageRequestId = ref(0)

  const loadPageData = async (opts?: { quiet?: boolean }) => {
    const quiet = opts?.quiet ?? false
    const thisRequestId = ++loadPageRequestId.value
    console.warn(
      `[Insight] loadPageData #${thisRequestId} quiet=${quiet} summary=${!!store.summary}`
    )
    if (!quiet) {
      store.loading = true
      store.loadingText = '正在加载数据…'
    }
    // trainingActive 由 runTraining 的轮询机制管理，此处不再干预
    try {
      // 训练始终运行全部模型（enabledModels 仅影响前端结果展示，不参与训练过滤）
      // 内部中文 modelMode → 后端英文值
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
      if (!result.data) throw new Error('行情分析报告为空')

      const controls = result.data.controls

      store.availableHistoryWindows = controls?.available_history_windows || [12, 18, 24, 36]
      // 确保当前 historyWindow 值在可选项中（用户可能在配置文件中设了 48 等非默认值）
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
      // 不覆盖已有 runtimeConfig（首次加载由 onMounted 设，保存后由 saveAndApply 设）
      // 仅当 runtimeConfig 为空时才从 report response 初始化
      if (!store.runtimeConfig) {
        store.runtimeConfig = result.data.runtimeConfig || null
      }
      store.seasonalPeriod = controls?.seasonal_period || store.seasonalPeriod
      store.seasonalModel = controls?.seasonal_model || store.seasonalModel
      // ── 同步 historyWindow：后端 insightControls / runtimeConfig 是权威值 ──
      // store.historyWindow 默认 18，若不同步，即使用户设了 48 并重新训练，
      // 图表 dataZoom 仍按 18 计算窗口，导致"近2年"问题。
      const remoteHistoryWindow =
        controls?.history_window || result.data.runtimeConfig?.history_window
      if (remoteHistoryWindow && remoteHistoryWindow > 0) {
        store.historyWindow = remoteHistoryWindow
      }
      store.chartShowForecastBand =
        controls?.chart_show_forecast_band ?? store.chartShowForecastBand
      store.chartShowCountryShare =
        controls?.chart_show_country_share ?? store.chartShowCountryShare

      // 后端回写目标月份时屏蔽 watch 避免循环请求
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
      store.backcastRows = result.data.backcastRows || []
      store.forecastTimelineRows = result.data.forecastTimelineRows || []
      store.totalSeriesRows = result.data.totalSeriesRows || []
      store.countryStructureRows = result.data.countryStructureRows || []
      store.seasonalDecompositionMap = result.data.seasonalDecompositionMap || {
        total_import: result.data.seasonalDecomposition
      }

      // ── 按模型合并训练结果：只更新本次训练的模型，未训练模型保留旧结果 ──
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

      // ── 合并每模型详细结果 ──
      const prevDetailMap: Record<string, any> = { ...store.modelDetailMap }
      if (result.data.modelDetailMap) {
        Object.assign(prevDetailMap, result.data.modelDetailMap)
      }
      store.modelDetailMap = prevDetailMap as Record<string, any>
      store.selectedSeasonalSeries = (() => {
        // seasonalDecompositionMap 的 key 是 decompKey (如 total_import, brazil)
        // 下拉组件使用 featureColumnTree，叶子值是 col_key
        // 需要找到有分解数据的 col_key 作为默认选中
        const dataKeys = new Set(
          Object.keys(store.seasonalDecompositionMap).filter((k) => {
            const d = store.seasonalDecompositionMap[k]
            return d && (d.trend.length > 0 || d.seasonal.length > 0 || d.residual.length > 0)
          })
        )
        if (dataKeys.size === 0) return []

        // 用 buildDecompKeyReverseMap 建立 col_key → decompKey 映射
        const reverseMap = buildDecompKeyReverseMap(
          store.availableColumns,
          dataKeys,
          store.seasonalDecompositionMap,
          SERIES_LABELS
        )
        // 优先找 total_import 对应的 col_key
        for (const [colKey, decompKey] of reverseMap) {
          if (decompKey === 'total_import') return [colKey]
        }
        // 否则取第一个有数据的 col_key
        const firstColKey = [...reverseMap.keys()].find((colKey) => {
          const decompKey = reverseMap.get(colKey)
          return decompKey && dataKeys.has(decompKey)
        })
        return firstColKey ? [firstColKey] : []
      })()

      // ── 模型切换时重置 Bootstrap，避免展示旧模型的置信区间 ──
      store.diagnosticsBootstrap = null

      await refreshCharts()
    } catch (error: unknown) {
      if (thisRequestId !== loadPageRequestId.value) return
      // ── 不要把已有训练结果清空 ──
      // 旧逻辑：catch 分支把 summary/insightControls/modelResults 等十几项全部置空
      //         → 触发 watch 立刻把"空"快照落盘到后端 user-state
      //         → 之前跑出来的 ARIMA 族 / 各项指标被冲掉，再也拉不回来
      // 新逻辑：保留 store 现有数据，仅弹错误提示，由用户决定是否重试
      console.error('[Insight] loadPageData failed, preserve previous state:', error)
      ElMessage.error(error instanceof Error ? error.message : '行情分析页面加载失败')
    } finally {
      if (thisRequestId === loadPageRequestId.value) {
        if (!quiet) {
          store.loading = false
        }
      }
    }
  }

  // ── 版本管理 ──────────────────────────────────────────────────
  const saveCurrentVersion = async () => {
    if (!store.forecastVersion) {
      ElMessage.warning('当前没有可保存的预测版本')
      return
    }
    store.savingVersion = true
    try {
      const result = await saveMarketInsightForecastVersion(store.forecastVersion)
      if (result.error) throw new Error(result.error)
      store.forecastVersion = result.data?.saved_version || store.forecastVersion
      store.forecastVersionList = result.data?.versions || store.forecastVersionList
      ElMessage.success('预测版本已保存')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '保存预测版本失败')
    } finally {
      store.savingVersion = false
    }
  }

  const deleteForecastVersion = async (versionId: string, versionLabel?: string) => {
    if (!versionId) return
    const label =
      versionLabel ||
      store.forecastVersionList.find((v) => v.version_id === versionId)?.version_label ||
      versionId
    try {
      await ElMessageBox.confirm(`确定要删除预测版本「${label}」吗？删除后无法恢复。`, '确认删除', {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning',
        confirmButtonClass: 'el-button--danger'
      })
    } catch (error: unknown) {
      console.error('[useInsightActions->label] error:', error)
      return // 用户取消
    }
    store.deletingVersionId = versionId
    try {
      const result = await deleteMarketInsightForecastVersion(versionId)
      if (result.error) throw new Error(result.error)
      store.forecastVersionList = result.data?.versions || []
      if (store.forecastVersion?.version_id === versionId) {
        store.forecastVersion = result.data?.draft_version || store.forecastVersion
      }
      ElMessage.success('预测版本已删除')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '删除预测版本失败')
    } finally {
      store.deletingVersionId = ''
    }
  }

  const saveRuntimeConfigAndReload = async () => {
    if (!store.runtimeConfig) return
    store.savingRuntimeConfig = true
    try {
      const payload = buildRuntimePayload(true) // 包含 history_window/model_mode 用于 onSettingsSaved 变更检测
      const result = await saveMarketInsightRuntimeConfig(payload)
      if (result.error) throw new Error(result.error)
      store.runtimeConfig = payload
      ElMessage.success('运行参数已保存')
      store.settingsPanelVisible = false
      // ── 行为变更：保存设置不再触发训练，等用户点「训练模型」────
      //      用户改了 modelMode / enabledModels 时，缓存可能与新参数不一致，
      //      给出 warning 但不重训。
      const cacheHit = await loadInsightCache({ force: true })
      if (cacheHit) {
        const runtimeMode = store.runtimeConfig?.model_mode
        const cacheMode = store.modelMode === '自动优选' ? 'auto' : store.modelMode || 'auto'
        if (runtimeMode && runtimeMode !== cacheMode) {
          ElMessage.warning(
            `检测到模型模式变更（缓存 ${cacheMode} → 当前 ${runtimeMode}），请点「训练模型」重训`
          )
        }
      }
      return
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '保存运行参数失败')
    } finally {
      store.savingRuntimeConfig = false
    }
  }

  // ── 训练状态恢复（页面刷新后）─────────────────────────────────
  /**
   * 进入页面时调用一次：检查后端是否有"上次未完成的训练锁"。
   * - active=true → 后端还在跑 → 展示"训练进行中" + 轮询等待结果
   * - active=false → 没有训练 → 返回 false，由调用方继续走 loadInsightCache
   *
   * 返回 true 表示"训练已被接管 / 正在恢复"，调用方不要再调 loadPageData
   */
  const checkTrainingOnMount = async (): Promise<boolean> => {
    let status
    try {
      status = await getTrainingStatus()
    } catch (e) {
      console.warn('[Insight] checkTrainingOnMount: 查询失败, 忽略', e)
      return false
    }
    if (!status.active) {
      return false
    }
    console.warn(
      `[Insight] 检测到后端有未完成训练 elapsed=${status.elapsed_sec}s params=`,
      status.params
    )
    store.trainingActive = true
    store.loading = true
    store.loadingText = `检测到上次未完成的训练，已等待 ${status.elapsed_sec}s，继续等待…`
    ElMessage.warning(`检测到上次训练尚未完成（已等待 ${status.elapsed_sec}s），请勿关闭后端`)
    // 启动轮询：等锁消失就说明训练完了
    void pollTrainingCompletion()
    return true
  }

  /**
   * 轮询 /training-status 直到锁消失，然后 reload 缓存。
   * 用于刷新后接管上一次训练。
   */
  const trainingPollTimer = ref<number | null>(null)
  const pollTrainingCompletion = async (): Promise<void> => {
    if (trainingPollTimer.value) {
      clearInterval(trainingPollTimer.value)
    }
    const POLL_MS = 5000
    let pollElapsed = 0
    trainingPollTimer.value = window.setInterval(async () => {
      pollElapsed += POLL_MS / 1000
      try {
        const s = await getTrainingStatus()
        if (!s.active) {
          // 训练完成 → 清轮询 → 重读缓存
          if (trainingPollTimer.value) {
            clearInterval(trainingPollTimer.value)
            trainingPollTimer.value = null
          }
          store.loadingText = '训练完成，正在加载结果…'
          const hit = await loadInsightCache({ force: true })
          if (hit) {
            ElMessage.success('上次训练已完成，已自动加载结果')
          } else {
            ElMessage.warning('训练已完成，但缓存读取失败，请手动刷新页面')
          }
          store.trainingActive = false
          store.loading = false
          store.loadingText = '正在加载数据…'
          store.countryProgress = null
          return
        }
        store.loadingText = `训练进行中…（已等待 ${Math.round(pollElapsed)}s）`
        // 分国预测进度
        if (s.country_progress && s.country_progress.total > 0) {
          store.countryProgress = {
            finished: s.country_progress.finished,
            total: s.country_progress.total,
            current: s.country_progress.current
          }
        } else {
          store.countryProgress = null
        }
      } catch (e) {
        console.warn('[Insight] pollTrainingCompletion: 轮询失败', e)
      }
    }, POLL_MS) as unknown as number
  }

  /**
   * 用户主动放弃训练 / 训练卡死时调用：清理后端锁。
   */
  const resetTrainingLock = async (): Promise<void> => {
    if (trainingPollTimer.value) {
      clearInterval(trainingPollTimer.value)
      trainingPollTimer.value = null
    }
    store.trainingActive = false
    store.loading = false
    store.loadingText = '正在加载数据…'
    store.countryProgress = null
    await clearTrainingStatus()
  }

  // ── 页面「训练模型」按钮 ──────────────────────────────────────
  const runTraining = async (): Promise<void> => {
    console.warn(
      '[Insight] runTraining 触发, trainingActive=',
      store.trainingActive,
      'enabledModels=',
      store.enabledModels,
      'modelMode=',
      store.modelMode
    )
    if (store.trainingActive) {
      console.warn('[Insight] runTraining 跳过(已在训练中)')
      return
    }
    store.trainingActive = true
    store.loadingText = '正在训练模型…'
    console.warn('[Insight] trainingActive 设为 true')

    let maxId = 0
    try {
      // 1. 查询当前 DB 最大 ID（训练前基准）
      const baseUrl = import.meta.env.VITE_API_BASE || '/api/v1'
      const progReq = await authFetch(`${baseUrl}/market-insight/training-progress?since_id=0`)
      const progJson = await progReq.json()
      maxId = progJson?.data?.max_id ?? 0

      // 2. 保存当前全部设置
      const payload = buildRuntimePayload(true)
      await saveMarketInsightRuntimeConfig(payload)
      store.runtimeConfig = payload
      if (store.targetCol) {
        await setMarketInsightTargetConfig(
          store.targetCol,
          store.targetLabel,
          store.dataSourceMode,
          store.selectedFeatureColumns
        )
      }
    } catch (err) {
      console.error('[Insight] 保存设置失败:', err)
      ElMessage.error(err instanceof Error ? err.message : '保存设置失败，已取消本次训练')
      store.trainingActive = false
      return
    }

    // 3. 触发训练（直接 await；/report 是同步端点，返回即代表训练完成）
    const _backendModelMode =
      store.modelMode === '自动优选'
        ? 'auto'
        : store.modelMode === '系统推荐'
          ? 'recommended'
          : store.modelMode
    const reportParams = {
      model_mode: _backendModelMode,
      history_window: store.historyWindow,
      horizon: store.forecastHorizon,
      target_month: store.targetMonth || undefined,
      seasonal_period: store.seasonalPeriod,
      seasonal_model: store.seasonalModel,
      backcast_targets: store.selectedBackcastTargets?.length
        ? store.selectedBackcastTargets
        : undefined,
      model_params:
        Object.keys(modelStore.formValues).length > 0
          ? JSON.stringify(modelStore.formValues)
          : undefined,
      country_models:
        Object.keys(store.countryModels).length > 0
          ? JSON.stringify(store.countryModels)
          : undefined
    }
    console.warn('[Insight] 触发训练, params=', Object.keys(reportParams).join(','))

    // ── beforeunload 守卫 ──
    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)

    // ── 心跳轮询 ──
    const baseUrl = import.meta.env.VITE_API_BASE || '/api/v1'
    let pollCount = 0
    const heartbeat = setInterval(async () => {
      pollCount++
      try {
        const req = await authFetch(`${baseUrl}/market-insight/training-progress?since_id=${maxId}`)
        const json = await req.json()
        const data = json?.data ?? {}
        const newRecords = data.new_records ?? 0
        if (newRecords > 0) {
          maxId = data.max_id ?? maxId
          store.loadingText = `已完成 ${data.recent_models?.length ?? 0} 个模型…`
        } else {
          store.loadingText = `正在训练（已等待 ${pollCount * 4}s）…`
        }
      } catch (e) {
        console.warn('[Insight] 心跳轮询失败:', e)
      }
    }, 4000)

    try {
      const { data: reportData, error: reportError } = await getMarketInsightReport(reportParams)
      clearInterval(heartbeat)
      if (reportError) throw new Error(reportError)
      if (!reportData) throw new Error('训练响应为空')
      // 4. 直接用 response 更新 store
      store.summary = reportData.summary
      store.forecastInterval = reportData.forecastInterval || null
      store.forecastVersion = reportData.forecastVersion || null
      store.forecastVersionList = reportData.forecastVersionList || []
      store.biasReviewPreview = reportData.biasReviewPreview || []
      store.backcastRows = reportData.backcastRows || []
      store.forecastTimelineRows = reportData.forecastTimelineRows || []
      store.totalSeriesRows = reportData.totalSeriesRows || []
      store.countryStructureRows = reportData.countryStructureRows || []
      store.seasonalDecompositionMap = reportData.seasonalDecompositionMap || {
        total_import: reportData.seasonalDecomposition
      }
      // 按模型合并训练结果
      const prevModelResults: Record<string, unknown> = { ...(store.modelResults as object) }
      if (Array.isArray(reportData.modelRows)) {
        for (const row of reportData.modelRows) {
          if (row?.model_name) {
            prevModelResults[row.model_name] = row
          }
        }
        store.modelResults = prevModelResults as typeof store.modelResults
      }
      const prevDetailMap: Record<string, unknown> = { ...(store.modelDetailMap as object) }
      if (reportData.modelDetailMap) {
        Object.assign(prevDetailMap, reportData.modelDetailMap)
        store.modelDetailMap = prevDetailMap as typeof store.modelDetailMap
      }
      const ctrls = reportData.controls
      if (ctrls) {
        if (!store.selectedBackcastTargets.length) {
          store.selectedBackcastTargets = ctrls.default_backcast_targets || []
        }
        if (!store.targetMonth && (ctrls.target_month || reportData.summary?.target_month)) {
          store.targetMonth = ctrls.target_month || reportData.summary.target_month
        }
        if (ctrls.available_history_windows?.length && !store.availableHistoryWindows.length) {
          store.availableHistoryWindows = ctrls.available_history_windows
        }
        if (ctrls.available_seasonal_periods?.length && !store.availableSeasonalPeriods.length) {
          store.availableSeasonalPeriods = ctrls.available_seasonal_periods
        }
        if (ctrls.available_seasonal_models?.length && !store.availableSeasonalModels.length) {
          store.availableSeasonalModels = ctrls.available_seasonal_models
        }
        if (ctrls.available_models?.length && !store.availableModels.length) {
          store.availableModels = ctrls.available_models
        }
        store.insightControls = ctrls
      }
      try {
        await refreshCharts()
      } catch (chartErr) {
        console.warn(
          '[Insight] refreshCharts 失败（可能组件未激活），onActivated 会重试:',
          chartErr
        )
      }
      ElMessage.success(
        `训练完成！最优模型：${reportData.summary?.selected_model || '未知'}，已写入 ${reportData.modelRows?.length ?? 0} 条结果`
      )
    } catch (err) {
      console.error('[Insight] 训练失败:', err)
      ElMessage.error(err instanceof Error ? err.message : '训练失败，请稍后重试')
    } finally {
      clearInterval(heartbeat)
      window.removeEventListener('beforeunload', handleBeforeUnload)
      store.trainingActive = false
      store.loadingText = '正在加载数据…'
      console.warn('[Insight] trainingActive 设为 false (runTraining 结束)')
    }
  }

  // ── 设置面板保存后：轻量重载 ──────────────────────────────────
  const onSettingsSaved = async (): Promise<void> => {
    if (!store.summary) {
      console.warn('[Insight] onSettingsSaved → 缓存空, 不自动训练, 等用户点「训练模型」')
      ElMessage.info('暂无训练结果，请点击「训练模型」开始首次训练')
      return
    }
    const runtimeMode = store.runtimeConfig?.model_mode
    const newMode = store.modelMode
    const newModeKey =
      newMode === '自动优选' ? 'auto' : newMode === '系统推荐' ? 'recommended' : newMode
    if (runtimeMode && newModeKey && runtimeMode !== newModeKey) {
      ElMessage.warning(
        `检测到模型模式变更（${runtimeMode} → ${newModeKey}），请点击「训练模型」重新训练以应用新参数`
      )
    }
    const runtimeHistoryWindow = (store.runtimeConfig as Record<string, unknown>)
      ?.history_window as number | undefined
    if (runtimeHistoryWindow && runtimeHistoryWindow !== store.historyWindow) {
      ElMessage.warning(
        `检测到历史窗口变更（${runtimeHistoryWindow} → ${store.historyWindow} 期），图表已即时调整，建议点击「训练模型」重新训练以同步模型拟合区间`
      )
    }
  }

  return {
    loadPageData,
    loadInsightCache,
    refreshCharts,
    saveCurrentVersion,
    deleteForecastVersion,
    saveRuntimeConfigAndReload,
    calculateForecastHorizon,
    buildTargetMonthOptions,
    // 训练状态恢复（页面刷新后接管）
    checkTrainingOnMount,
    pollTrainingCompletion,
    resetTrainingLock,
    runTraining,
    onSettingsSaved,
    // 供 onMounted 加载运行时配置
    getMarketInsightRuntimeConfig
  }
}
