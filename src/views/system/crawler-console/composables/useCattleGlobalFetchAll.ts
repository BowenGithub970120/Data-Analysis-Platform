/**
 * useCattleGlobalFetchAll — 「一键采集全部」（WebSocket 驱动，Fire-and-forget 模式）
 *
 * 从 CattleGlobalPanel 抽出：WS 进度订阅、动态兜底超时、任务完成后清缓存并刷新数据源列表。
 */

import { computed, ref, toValue } from 'vue'
import type { MaybeRefOrGetter } from 'vue'
import { ElMessage } from '@/utils/element'
import {
  startCGDDDFetchAll,
  getFetchAllStatus,
  createCGProgressWS,
  type FetchAllStartResponse,
  type SourceProgressItem
} from '@/api/system/crawler-manage'

/** P1-5: 动态兜底超时配置（所有参数支持通过 Vite 环境变量覆盖，P1-2 外部化）。
 *
 * 不再硬编码 30s，而是根据采集器数量动态计算：
 *   - 基础超时: 60s（大多数采集器 30s 太短）
 *   - 每个采集器额外: 10s（大采集器如 Comtrade 需要更久）
 *   - 最小: 60s，最大: 600s (10 分钟)
 *
 * 超时后自动尝试 HTTP 轮询获取最终状态。
 */
const FETCH_ALL_BASE_TIMEOUT_MS =
  Number(import.meta.env.VITE_CG_FETCH_ALL_BASE_TIMEOUT_MS) || 60_000
const FETCH_ALL_PER_SOURCE_TIMEOUT_MS =
  Number(import.meta.env.VITE_CG_FETCH_ALL_PER_SOURCE_TIMEOUT_MS) || 10_000
const FETCH_ALL_MIN_TIMEOUT_MS = Number(import.meta.env.VITE_CG_FETCH_ALL_MIN_TIMEOUT_MS) || 60_000
const FETCH_ALL_MAX_TIMEOUT_MS = Number(import.meta.env.VITE_CG_FETCH_ALL_MAX_TIMEOUT_MS) || 600_000

/**
 * WS 兜底超时（毫秒），从环境变量 VITE_CG_WS_FALLBACK_TIMEOUT_MS 读取，默认 30_000。
 * 若 WS 断连或超时未收到 all_completed，自动恢复按钮。
 * 注意：当前已改用动态超时公式（FETCH_ALL_*），此常量保留供未来 WS 级别兜底使用。
 */
const _WS_FALLBACK_TIMEOUT_MS = Number(import.meta.env.VITE_CG_WS_FALLBACK_TIMEOUT_MS) || 30_000

/** 主动关闭 WS（P1-5）：优先用 _closeIntentional 避免触发自动重连 */
function closeWS(ws: WebSocket, reason: string) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  if (typeof (ws as any)._closeIntentional === 'function') {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    ;(ws as any)._closeIntentional()
  } else {
    ws.close(1000, reason)
  }
}

export function useCattleGlobalFetchAll(options: {
  /** 参与采集的数据源数量（用于动态超时计算） */
  sourceCount: MaybeRefOrGetter<number>
  /** 采集完成后的状态刷新回调 */
  onRefresh: () => void
}) {
  const fetchAllLoading = ref(false)

  /** 单个数据源的采集进度映射（sourceName → SourceProgressItem）。 */
  const sourceProgressMap = ref<Record<string, SourceProgressItem>>({})

  /** 当前采集任务的 jobId，null 表示没有任务在运行。 */
  const fetchAllJobId = ref<string | null>(null)

  /** 采集总体进度计数。 */
  const fetchAllProgress = ref({ completed: 0, total: 0, succeeded: 0, failed: 0 })

  /** WebSocket 连接实例。 */
  let progressWS: WebSocket | null = null

  /** WS 兜底定时器：若 WS 断连或超时未收到 all_completed，自动恢复按钮。 */
  let fetchAllTimeout: ReturnType<typeof setTimeout> | null = null

  /** 是否正在执行一键采集（按钮禁用条件）。 */
  const isFetchAllRunning = computed(() => fetchAllJobId.value !== null)

  /** 清除采集状态（关闭 WS、清除定时器、重置状态）。 */
  function resetFetchAllState() {
    if (fetchAllTimeout) {
      clearTimeout(fetchAllTimeout)
      fetchAllTimeout = null
    }
    if (progressWS) {
      closeWS(progressWS, 'Task complete')
      progressWS = null
    }
    fetchAllLoading.value = false
    fetchAllJobId.value = null
  }

  async function handleFetchAll() {
    if (fetchAllLoading.value || fetchAllJobId.value) return

    fetchAllLoading.value = true
    sourceProgressMap.value = {}
    fetchAllProgress.value = { completed: 0, total: 0, succeeded: 0, failed: 0 }

    // P1-5: 动态兜底超时 — 根据采集器总数自动调整
    const count = toValue(options.sourceCount)
    const timeoutMs = Math.min(
      Math.max(
        FETCH_ALL_BASE_TIMEOUT_MS + count * FETCH_ALL_PER_SOURCE_TIMEOUT_MS,
        FETCH_ALL_MIN_TIMEOUT_MS
      ),
      FETCH_ALL_MAX_TIMEOUT_MS
    )
    fetchAllTimeout = setTimeout(() => {
      if (fetchAllJobId.value) {
        console.warn(`[CG Panel] 采集超时（${(timeoutMs / 1000).toFixed(0)}s），自动恢复按钮`)
        // 尝试用 HTTP 轮询获取最终状态
        getFetchAllStatus(fetchAllJobId.value)
          .then((jobStatus) => {
            if (jobStatus.status === 'completed') {
              fetchAllProgress.value = {
                completed: jobStatus.completed,
                total: jobStatus.total,
                succeeded: jobStatus.succeeded,
                failed: jobStatus.failed
              }
            }
          })
          .catch(() => {
            /* 静默 */
          })
        resetFetchAllState()
      }
    }, timeoutMs)

    try {
      // 先建立 WebSocket 连接（确保不丢消息）
      progressWS = createCGProgressWS(
        // onProgress: 更新单个 source 的进度
        (msg) => {
          sourceProgressMap.value = {
            ...sourceProgressMap.value,
            [msg.sourceName]: {
              sourceName: msg.sourceName,
              status: msg.status,
              message: msg.message || '',
              timestamp: msg.timestamp || ''
            }
          }
        },
        // onAllCompleted: 全部完成
        async (msg) => {
          fetchAllProgress.value = {
            completed: msg.total,
            total: msg.total,
            succeeded: msg.succeeded,
            failed: msg.failed
          }
          // 完成提示
          if (msg.failed > 0) {
            ElMessage.warning(`采集完成：${msg.succeeded}/${msg.total} 成功，${msg.failed} 失败`)
          } else {
            ElMessage.success(`采集完成：${msg.succeeded}/${msg.total} 成功`)
          }
          // 清理 WS 和状态
          resetFetchAllState()
          // P2-1: 主动清除 Dashboard 缓存，避免用户需等 TTL 过期才能看到新数据
          try {
            const { useCattleGlobalStore } = await import('@/store/modules/cattle-global')
            useCattleGlobalStore().clearDashboardCache()
          } catch {
            // 缓存清除失败不影响主流程（如不在 Dashboard 页面时 store 可能未初始化）
          }
          // 刷新数据源列表
          options.onRefresh()
        },
        // onError
        (event) => {
          console.error('[CG Panel] WS 错误:', event)
        },
        // onClose
        (event) => {
          if (event.code !== 1000) {
            console.warn('[CG Panel] WS 异常关闭:', event.code, event.reason)
          }
        }
      )

      // 调用 fire-and-forget API（立即返回 job_id）
      const result: FetchAllStartResponse = await startCGDDDFetchAll()
      fetchAllJobId.value = result.jobId
      fetchAllProgress.value.total = result.totalSources
      // 注意：fetchAllLoading 保持 true，由 WS 回调或超时兜底来恢复
    } catch (error: unknown) {
      console.error('[CG Panel] 一键采集全部失败:', error)
      resetFetchAllState()

      const err = error as {
        status?: number
        response?: { data?: { detail?: string } }
        message?: string
      }
      if (err?.status === 409) {
        ElMessage.warning(err?.response?.data?.detail || '已有采集任务在运行')
      } else {
        ElMessage.error('启动采集失败: ' + (err?.message || '未知错误'))
      }
    }
  }

  /** 组件卸载时清理 WS 与兜底定时器 */
  function dispose() {
    if (progressWS) {
      closeWS(progressWS, 'Component unmount')
      progressWS = null
    }
    if (fetchAllTimeout) {
      clearTimeout(fetchAllTimeout)
      fetchAllTimeout = null
    }
  }

  return {
    fetchAllLoading,
    fetchAllProgress,
    fetchAllJobId,
    sourceProgressMap,
    isFetchAllRunning,
    handleFetchAll,
    dispose
  }
}
