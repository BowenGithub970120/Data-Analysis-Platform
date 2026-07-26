/**
 * useInsightTraining
 * 模型训练：训练触发、轮询、锁恢复、中止
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { API_PREFIX } from '@/config/app.config'
import {
  getMarketInsightReport,
  getTrainingProgress,
  saveMarketInsightRuntimeConfig
} from '@/api/market/market-insight'
import { getTrainingStatus, clearTrainingStatus } from '@/api/market/market-insight-state'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { useMarketInsightModelStore } from '@/store/modules/market-insight'
import { buildRuntimePayload } from './useInsightActions'
import type { useInsightCharts } from './useInsightCharts'

const trainingPollTimer = ref<number | null>(null)

/**
 * 页面刷新后恢复训练状态
 * 返回 true 表示"训练已被接管 / 正在恢复"，调用方不要再调 loadPageData
 */
export function checkTrainingOnMount(): () => Promise<boolean> {
  const store = useMarketInsightStore()
  return async (): Promise<boolean> => {
    let status
    try {
      status = await getTrainingStatus()
    } catch (e) {
      console.warn('[Insight] checkTrainingOnMount: 查询失败, 忽略', e)
      return false
    }
    if (!status.active) return false
    console.warn(
      `[Insight] 检测到后端有未完成训练 elapsed=${status.elapsed_sec}s params=`,
      status.params
    )
    store.trainingActive = true
    store.loading = true
    store.loadingText = `检测到上次未完成的训练，已等待 ${status.elapsed_sec}s，继续等待…`
    ElMessage.warning(`检测到上次训练尚未完成（已等待 ${status.elapsed_sec}s），请勿关闭后端`)
    void pollTrainingCompletion()()
    return true
  }
}

/**
 * 轮询 /training-status 直到锁消失，然后 reload 缓存
 */
export function pollTrainingCompletion(): () => Promise<void> {
  const store = useMarketInsightStore()
  return async (): Promise<void> => {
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
          if (trainingPollTimer.value) {
            clearInterval(trainingPollTimer.value)
            trainingPollTimer.value = null
          }
          store.loadingText = '训练完成，正在加载结果…'
          // loadInsightCache 由调用方通过外部依赖注入
          ElMessage.success('上次训练已完成')
          store.trainingActive = false
          store.loading = false
          store.loadingText = '正在加载数据…'
          store.countryProgress = null
          return
        }
        store.loadingText = `训练进行中…（已等待 ${Math.round(pollElapsed)}s）`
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
}

/** 用户主动放弃训练 / 训练卡死时调用：清理后端锁 */
export function resetTrainingLock(pollCompletionFn: () => Promise<void>): () => Promise<void> {
  const store = useMarketInsightStore()
  return async (): Promise<void> => {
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
}

/** 页面「训练模型」按钮 */
export function runTraining(refreshCharts: () => Promise<void>): () => Promise<void> {
  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()
  return async (): Promise<void> => {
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

    let maxId = 0
    try {
      const { data: progressData } = await getTrainingProgress(0)
      maxId = progressData?.max_id ?? 0

      const payload = buildRuntimePayload(true)
      await saveMarketInsightRuntimeConfig(payload)
      store.runtimeConfig = payload
    } catch (err) {
      console.error('[Insight] 保存设置失败:', err)
      ElMessage.error(err instanceof Error ? err.message : '保存设置失败，已取消本次训练')
      store.trainingActive = false
      return
    }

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

    const handleBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault()
      e.returnValue = ''
    }
    window.addEventListener('beforeunload', handleBeforeUnload)

    // ── Fix #8: WebSocket 替换 HTTP 轮询 ──
    let pollCount = 0
    let wsHeartbeat: WebSocket | null = null
    let wsFallbackTimer: ReturnType<typeof setInterval> | null = null

    const buildWsUrl = () => {
      // WebSocket 直连后端，绕过 Vite 代理（避免与 Vite HMR WS 冲突）
      const apiBase = import.meta.env.VITE_PYTHON_API_URL || 'http://127.0.0.1:8002'
      const wsBase = apiBase.replace(
        /^https?:/,
        window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      )
      return `${wsBase}${API_PREFIX.MARKET_INSIGHT}/ws/training-progress`
    }

    const getAuthToken = async (): Promise<string | null> => {
      try {
        const { supabase } = await import('@/plugins/supabase')
        const { data } = await supabase.auth.getSession()
        return data.session?.access_token ?? null
      } catch {
        return null
      }
    }

    const startWsHeartbeat = async () => {
      try {
        const token = await getAuthToken()
        wsHeartbeat = new WebSocket(buildWsUrl(), token ? [`bearer.${token}`] : undefined)

        const fallbackTimeout = setTimeout(() => {
          if (wsHeartbeat?.readyState !== WebSocket.OPEN) {
            console.warn('[Insight] WS 连接超时，回退到 HTTP 轮询')
            wsHeartbeat?.close()
            wsHeartbeat = null
            startHttpFallback()
          }
        }, 5000)

        wsHeartbeat.onopen = () => {
          clearTimeout(fallbackTimeout)
          console.warn('[Insight] WS 训练进度已连接')
        }

        wsHeartbeat.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data)
            if (msg.type === 'progress' && msg.data) {
              const d = msg.data
              const newRecords = d.new_records ?? 0
              if (newRecords > 0) {
                maxId = d.max_id ?? maxId
                store.loadingText = `已完成 ${d.recent_models?.length ?? 0} 个模型…`
              } else {
                pollCount++
                store.loadingText = `正在训练（已等待 ${pollCount * 2}s）…`
              }
            }
          } catch {
            // 非 JSON 消息忽略
          }
        }

        wsHeartbeat.onerror = () => {
          console.warn('[Insight] WS 连接出错，回退 HTTP 轮询')
          wsHeartbeat?.close()
          wsHeartbeat = null
          startHttpFallback()
        }

        wsHeartbeat.onclose = () => {
          wsHeartbeat = null
        }
      } catch {
        console.warn('[Insight] WS 初始化失败，回退 HTTP 轮询')
        startHttpFallback()
      }
    }

    const startHttpFallback = () => {
      if (wsFallbackTimer) return
      pollCount = 0
      wsFallbackTimer = setInterval(async () => {
        pollCount++
        try {
          const { data: heartbeatData } = await getTrainingProgress(maxId)
          const newRecords = heartbeatData?.new_records ?? 0
          if (newRecords > 0 && heartbeatData) {
            maxId = heartbeatData.max_id ?? maxId
            store.loadingText = `已完成 ${heartbeatData.recent_models?.length ?? 0} 个模型…`
          } else {
            store.loadingText = `正在训练（已等待 ${pollCount * 4}s）…`
          }
        } catch (e) {
          console.warn('[Insight] HTTP 心跳轮询失败:', e)
        }
      }, 4000)
    }

    const stopHeartbeat = () => {
      if (wsHeartbeat) {
        wsHeartbeat.close()
        wsHeartbeat = null
      }
      if (wsFallbackTimer) {
        clearInterval(wsFallbackTimer)
        wsFallbackTimer = null
      }
    }

    void startWsHeartbeat()

    try {
      const { data: reportData, error: reportError } = await getMarketInsightReport(reportParams)
      stopHeartbeat()
      if (reportError) throw new Error(reportError)
      if (!reportData) throw new Error('训练响应为空')

      store.summary = reportData.summary
      store.forecastInterval = reportData.forecastInterval || null
      store.forecastVersion = reportData.forecastVersion || null
      store.forecastVersionList = reportData.forecastVersionList || []
      store.biasReviewPreview = reportData.biasReviewPreview || []
      store.backcastRows = reportData.backcastRows || []
      store.forecastTimelineRows = reportData.forecastTimelineRows || []
      store.totalSeriesRows = reportData.totalSeriesRows || []
      store.countryStructureRows = reportData.countryStructureRows || []
      store.countryDiagnosticsMap = reportData.countryDiagnosticsMap || {}
      store.countryAllModelsMap = reportData.countryAllModelsMap || {}
      store.seasonalDecompositionMap = reportData.seasonalDecompositionMap || {
        total_import: reportData.seasonalDecomposition
      }
      store.modelDiagnostics = reportData.modelDiagnostics || null
      store.countryModelDetailMap = reportData.countryModelDetailMap || {}
      store.bottomUpTotalForecast = reportData.bottomUpTotalForecast ?? null
      store.bottomUpTotalTimeline = reportData.bottomUpTotalTimeline || []
      store.topDownTotalForecast = reportData.topDownTotalForecast ?? null
      store.topDownTotalTimeline = reportData.topDownTotalTimeline ?? []
      store.topDownModelDetail = reportData.topDownModelDetail ?? null
      store.reconciliationResults = reportData.reconciliationResults ?? null
      store.reconciliationAlgorithm = 'ols' // 默认OLS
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
      stopHeartbeat()
      window.removeEventListener('beforeunload', handleBeforeUnload)
      store.trainingActive = false
      store.loadingText = '正在加载数据…'
    }
  }
}
