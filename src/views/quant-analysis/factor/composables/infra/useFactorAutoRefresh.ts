// ── useFactorAutoRefresh.ts ─────────────────────────────────────────────────
// 因子数据定时刷新
// 支持 configurable interval + 后台静默刷新 + 变化检测告警
// =============================================================================

import { ref, onBeforeUnmount } from 'vue'
import { ElMessage, ElNotification } from '@/utils/element'
import { loadData, qualityScore, icSeries, params } from '../analysis/useSingleFactor'

// ── State ────────────────────────────────────────────────────────────────

export const autoRefreshEnabled = ref(false)
export const autoRefreshInterval = ref(300) // 默认 5 分钟（秒）
export const autoRefreshCountdown = ref(0)
export const lastRefreshTime = ref<Date | null>(null)
export const refreshHistory = ref<
  Array<{ time: Date; icChange: number | null; scoreChange: number | null }>
>([])

let timerHandle: ReturnType<typeof setInterval> | null = null
let countdownHandle: ReturnType<typeof setInterval> | null = null

// ── 上一次基准值（用于变化检测）─────────────────────────────────────────

let lastICMean: number | null = null
let lastScore: number | null = null

function snapshotBaseline() {
  lastICMean =
    icSeries.value.length > 0
      ? icSeries.value.reduce((a, b) => a + b, 0) / icSeries.value.length
      : null
  lastScore = qualityScore.value
}

// ── Actions ──────────────────────────────────────────────────────────────

/** 启动自动刷新 */
export function startAutoRefresh() {
  if (autoRefreshEnabled.value) return
  autoRefreshEnabled.value = true
  snapshotBaseline()

  // 倒计时
  autoRefreshCountdown.value = autoRefreshInterval.value
  countdownHandle = setInterval(() => {
    if (!autoRefreshEnabled.value) return
    autoRefreshCountdown.value--
    if (autoRefreshCountdown.value <= 0) {
      autoRefreshCountdown.value = autoRefreshInterval.value
      doRefresh()
    }
  }, 1000)

  ElMessage.success(`自动刷新已启动，间隔 ${autoRefreshInterval.value} 秒`)
}

/** 停止自动刷新 */
export function stopAutoRefresh() {
  autoRefreshEnabled.value = false
  autoRefreshCountdown.value = 0
  if (timerHandle) {
    clearInterval(timerHandle)
    timerHandle = null
  }
  if (countdownHandle) {
    clearInterval(countdownHandle)
    countdownHandle = null
  }
  ElMessage.info('自动刷新已停止')
}

/** 设置刷新间隔 */
export function setRefreshInterval(seconds: number) {
  autoRefreshInterval.value = seconds
  if (autoRefreshEnabled.value) {
    // 重置倒计时
    autoRefreshCountdown.value = seconds
  }
}

/** 执行一次静默刷新 */
async function doRefresh() {
  try {
    const prevIC = lastICMean
    const prevScore = lastScore

    await loadData()
    lastRefreshTime.value = new Date()

    // 检测 IC 变化
    const currentIC =
      icSeries.value.length > 0
        ? icSeries.value.reduce((a, b) => a + b, 0) / icSeries.value.length
        : null
    const currentScore = qualityScore.value

    const icChange = prevIC !== null && currentIC !== null ? currentIC - prevIC : null
    const scoreChange =
      prevScore !== null && currentScore !== null ? currentScore - prevScore : null

    refreshHistory.value.unshift({
      time: new Date(),
      icChange,
      scoreChange
    })

    // 保留最近 20 条刷新历史
    if (refreshHistory.value.length > 20) {
      refreshHistory.value = refreshHistory.value.slice(0, 20)
    }

    // 变化检测告警
    if (icChange !== null && Math.abs(icChange) > 0.05) {
      ElNotification({
        title: 'IC 变化预警',
        message: `${params.factorName} IC 均值变化 ${icChange > 0 ? '+' : ''}${icChange.toFixed(4)}`,
        type: icChange < -0.05 ? 'warning' : 'info',
        duration: 5000
      })
    }

    if (scoreChange !== null && scoreChange < -10) {
      ElNotification({
        title: '因子评分下降',
        message: `${params.factorName} 评分从 ${prevScore} 降至 ${currentScore}`,
        type: 'warning',
        duration: 5000
      })
    }

    snapshotBaseline()
  } catch (error: unknown) {
    console.error('[useFactorAutoRefresh->unknown] error:', error)
    // 静默刷新失败不弹窗，仅记录
    console.error('[AutoRefresh] 刷新失败')
  }
}

/** 手动触发一次刷新 */
export async function manualRefresh() {
  await doRefresh()
  autoRefreshCountdown.value = autoRefreshInterval.value
}

/** 格式化倒计时 */
export function formatCountdown(seconds: number): string {
  const m = Math.floor(seconds / 60)
  const s = seconds % 60
  return m > 0 ? `${m}:${s.toString().padStart(2, '0')}` : `${s}s`
}

// ── Composable 入口 ──────────────────────────────────────────────────────

export function useFactorAutoRefresh() {
  // 生命周期钩子必须在 composable 函数内注册
  onBeforeUnmount(() => {
    if (timerHandle) clearInterval(timerHandle)
    if (countdownHandle) clearInterval(countdownHandle)
  })

  return {
    autoRefreshEnabled,
    autoRefreshInterval,
    autoRefreshCountdown,
    lastRefreshTime,
    refreshHistory,
    startAutoRefresh,
    stopAutoRefresh,
    setRefreshInterval,
    manualRefresh,
    formatCountdown
  }
}
