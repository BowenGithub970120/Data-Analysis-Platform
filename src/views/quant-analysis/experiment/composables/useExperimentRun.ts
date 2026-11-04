/**
 * useExperimentRun — 运行实验 + SSE 进度 + 轮询回退
 * 从 index.vue 拆出的 composable
 *
 * 策略：
 * 1. 优先尝试 SSE（EventSource）监听 /api/experiment/run 端点
 * 2. 若后端不支持 SSE（无 text/event-stream），回退到 setInterval 轮询
 * 3. 运行完成自动刷新列表
 */

import { notifyLongTask } from '@/views/quant-analysis/notify'
import { ref, onBeforeUnmount } from 'vue'
import { ElMessage } from '@/utils/element'
import { API_PREFIX } from '@/config/app.config'
import { useQuantExperimentStore } from '@/store/modules/quant-experiment'
import type { AiPipelinePayload, RunProgress, ExperimentStatus } from '../types'

/** 运行阶段定义 */
const STAGES: { key: ExperimentStatus; label: string }[] = [
  { key: 'queued', label: '排队中' },
  { key: 'running', label: '运行中' },
  { key: 'analyzing', label: '分析中' },
  { key: 'completed', label: '完成' }
]

export function useExperimentRun() {
  const store = useQuantExperimentStore()

  /** 当前运行进度 */
  const runProgress = ref<RunProgress | null>(null)
  /** 是否正在运行 */
  const isRunning = ref(false)

  let eventSource: EventSource | null = null
  let pollTimer: ReturnType<typeof setInterval> | null = null

  /** 清理 SSE / 轮询 */
  function cleanup() {
    if (eventSource) {
      eventSource.close()
      eventSource = null
    }
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  }

  /** 更新进度状态 */
  function updateProgress(
    experimentId: string,
    status: ExperimentStatus,
    progress: number,
    stage: string,
    message?: string
  ) {
    runProgress.value = {
      experimentId,
      status,
      progress: Math.min(100, Math.max(0, progress)),
      stage,
      message: message || stage
    }
  }

  /** 获取当前阶段索引 */
  function getStageIndex(status: ExperimentStatus): number {
    return STAGES.findIndex((s) => s.key === status)
  }

  /** 轮询实验状态回退方案 */
  function startPolling(experimentId: string) {
    let pollCount = 0
    const maxPolls = 120 // 最多 6 分钟 (3s × 120)

    pollTimer = setInterval(async () => {
      pollCount++
      if (pollCount > maxPolls) {
        cleanup()
        isRunning.value = false
        ElMessage.info('运行超时，请稍后刷新查看结果')
        return
      }
      try {
        const detail = (await store.fetchExperiment(experimentId)) as Record<string, unknown> | null
        if (!detail) return

        const status = String(detail.status || 'pending') as ExperimentStatus
        const progress = typeof detail.progress === 'number' ? detail.progress : 0
        const stage = String(detail.progressStage || detail.status || 'running')
        updateProgress(experimentId, status, progress, stage)

        if (status === 'completed' || status === 'failed') {
          cleanup()
          isRunning.value = false
          await store.fetchExperiments()
          if (status === 'completed') {
            notifyLongTask('实验管道', '实验运行完成，结果已更新到列表', 'success')
          } else {
            notifyLongTask('实验管道', '实验运行失败，请在历史记录中查看原因', 'error')
          }
        }
      } catch (error: unknown) {
        console.error('[useExperimentRun->stage] error:', error)
        // 轮询失败忽略
      }
    }, 3000)
  }

  /** 尝试 SSE 监听实验进度 */
  function startSSE(experimentId: string) {
    // 构建 SSE URL（使用同源路径，浏览器自动携带 cookie）
    const sseUrl = `${API_PREFIX.EXPERIMENT}/${experimentId}/progress`

    try {
      eventSource = new EventSource(sseUrl)

      eventSource.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as {
            status?: ExperimentStatus
            progress?: number
            stage?: string
            message?: string
          }
          const status = data.status || 'running'
          const progress = data.progress ?? 0
          const stage = data.stage || status
          updateProgress(experimentId, status, progress, stage, data.message)

          if (status === 'completed' || status === 'failed') {
            cleanup()
            isRunning.value = false
            store.fetchExperiments()
            if (status === 'completed') {
              notifyLongTask('实验管道', '实验运行完成，结果已更新到列表', 'success')
            } else {
              notifyLongTask('实验管道', '实验运行失败，请在历史记录中查看原因', 'error')
            }
          }
        } catch (error: unknown) {
          console.error('[useExperimentRun->stage] error:', error)
          // 忽略解析错误
        }
      }

      eventSource.onerror = () => {
        // SSE 连接失败，切换到轮询模式
        cleanup()
        startPolling(experimentId)
      }
    } catch (error: unknown) {
      console.error('[useExperimentRun->stage] error:', error)
      // SSE 不支持，回退到轮询
      startPolling(experimentId)
    }
  }

  /** 运行普通实验 */
  async function runExperiment(payload: Record<string, unknown>) {
    isRunning.value = true
    runProgress.value = null

    try {
      // 尝试用 SSE 方式运行
      // 先发 POST 启动实验，拿到 experimentId
      const result = (await store.runExperiment(payload)) as Record<string, unknown> | null
      const experimentId = String(result?.id || result?.experiment_id || '')

      if (experimentId) {
        updateProgress(experimentId, 'queued', 0, '排队中')
        // 优先尝试 SSE
        startSSE(experimentId)
      } else {
        // 没有 experimentId，回退到轮询列表
        startFallbackPolling()
      }
    } catch (error: unknown) {
      console.error('[useExperimentRun->experimentId] error:', error)
      isRunning.value = false
      ElMessage.error('实验启动失败')
    }
  }

  /** 运行 AI Pipeline */
  async function runAiPipeline(payload: AiPipelinePayload) {
    isRunning.value = true
    runProgress.value = null

    try {
      const result = (await store.runAiPipeline(
        payload as unknown as Record<string, unknown>
      )) as Record<string, unknown> | null
      const experimentId = String(result?.id || result?.experiment_id || '')

      if (experimentId) {
        updateProgress(experimentId, 'queued', 0, '排队中')
        startSSE(experimentId)
      } else {
        startFallbackPolling()
      }
    } catch (error: unknown) {
      console.error('[useExperimentRun->experimentId] error:', error)
      isRunning.value = false
      ElMessage.error('AI Pipeline 启动失败')
    }
  }

  /** 无 experimentId 时的轮询回退（轮询整个列表） */
  function startFallbackPolling() {
    let pollCount = 0
    pollTimer = setInterval(async () => {
      pollCount++
      if (pollCount > 40) {
        cleanup()
        isRunning.value = false
        ElMessage.info('运行超时，请稍后刷新查看结果')
        return
      }
      try {
        await store.fetchExperiments()
        // 检查是否还有 running 状态的实验
        const stillRunning = store.experimentList.some((exp) => {
          const status = (exp as Record<string, unknown>).status
          return status === 'running' || status === 'queued' || status === 'analyzing'
        })
        if (!stillRunning) {
          cleanup()
          isRunning.value = false
        }
      } catch (error: unknown) {
        console.error('[useExperimentRun->status] error:', error)
        // 轮询失败忽略
      }
    }, 3000)
  }

  /** 取消运行 */
  function cancelRun() {
    cleanup()
    isRunning.value = false
    runProgress.value = null
  }

  onBeforeUnmount(() => {
    cleanup()
  })

  return {
    isRunning,
    runProgress,
    STAGES,
    runExperiment,
    runAiPipeline,
    cancelRun,
    getStageIndex
  }
}
