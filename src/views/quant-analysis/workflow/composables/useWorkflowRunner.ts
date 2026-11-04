/**
 * useWorkflowRunner — 工作流运行/SSE 进度/取消/轮询 fallback
 * 从 workflow/index.vue 抽取，负责所有运行时状态与进度监听逻辑
 */

import { notifyLongTask } from '@/views/quant-analysis/notify'
import { ref, computed } from 'vue'
import { ElMessage, ElMessageBox } from '@/utils/element'
import { useQuantWorkflowStore } from '@/store/modules/quant-workflow'
import * as workflowApi from '@/api/quant/workflow'
import { getRunProgress, type WorkflowProgressController } from '@/api/quant/workflow'
import type { QueueStatus, WorkflowRunStatus } from '../types'

export function useWorkflowRunner() {
  const store = useQuantWorkflowStore()

  // ── 运行状态 ──
  const isRunning = ref(false)
  const lastRunStatus = ref<WorkflowRunStatus | null>(null)
  const lastRunError = ref<string | null>(null)
  const lastRunProgress = ref<string | null>(null) // e.g. "2/5"
  const currentRunId = ref<string | null>(null)
  let runPollTimer: ReturnType<typeof setInterval> | null = null

  // ── SSE 进度监听 ──
  let progressController: WorkflowProgressController | null = null

  // ── 节点运行状态可视化 ──
  const nodeStatusMap = ref<Record<string, string>>({}) // node_id -> 'running'|'completed'|'error'

  // ── N7: 执行队列状态 ──
  const queueStatus = ref<QueueStatus | null>(null)

  // ── 进度条计算 ──
  const runProgressPercent = computed(() => {
    if (!lastRunProgress.value) return 0
    const parts = lastRunProgress.value.split('/').map(Number)
    const current = parts[0] || 0
    const total = parts[1] || 0
    return total ? Math.round((current / total) * 100) : 0
  })

  const runProgressText = computed(() => lastRunProgress.value || '')

  // ── SSE 进度监听 ──
  function startProgressListener(runId: string) {
    stopProgressListener()

    progressController = getRunProgress(runId, {
      onMessage: (event) => {
        handleProgressEvent(event as unknown as Record<string, unknown>)
      },
      onDone: () => {
        // 终端事件已由 handleProgressEvent 处理，此处仅作安全兜底
        if (isRunning.value) {
          stopProgressListener()
          isRunning.value = false
          fetchRunOutput()
          fetchQueueStatus()
        }
      },
      onError: (error) => {
        console.error('[useWorkflowRunner->progress] error:', error)
        progressController = null
        // SSE 不可用时回退到轮询
        if (currentRunId.value && isRunning.value) {
          startPollingFallback(currentRunId.value)
        }
      }
    })
  }

  function stopProgressListener() {
    if (progressController) {
      progressController.cancel()
      progressController = null
    }
  }

  function handleProgressEvent(data: Record<string, unknown>) {
    const eventType = data.event as string
    const nodeId = data.node_id as string
    const progress = data.progress as string

    if (progress) {
      lastRunProgress.value = progress
    }

    if (nodeId) {
      updateNodeStatus(nodeId, eventType)
    }

    if (eventType === 'workflow_complete' || eventType === 'workflow_failed') {
      stopProgressListener()
      isRunning.value = false
      lastRunStatus.value = eventType === 'workflow_complete' ? 'completed' : 'failed'
      if (eventType === 'workflow_failed') {
        lastRunError.value = (data.error_msg as string) || null
      }
      fetchRunOutput()
      fetchQueueStatus()
    }
  }

  function updateNodeStatus(nodeId: string, eventType: string) {
    if (eventType === 'node_start') {
      nodeStatusMap.value[nodeId] = 'running'
    } else if (eventType === 'node_complete') {
      nodeStatusMap.value[nodeId] = 'completed'
    } else if (eventType === 'node_error') {
      nodeStatusMap.value[nodeId] = 'error'
    }
  }

  /** 清空所有节点运行状态 */
  function clearNodeStatusMap() {
    nodeStatusMap.value = {}
  }

  /** VueFlow node-class 回调：根据 nodeStatusMap 动态添加运行状态 class */
  function nodeClassFn(node: { id: string }): string {
    const status = nodeStatusMap.value[node.id]
    return status ? status : ''
  }

  /** 加载当前运行的最终结果 */
  async function fetchRunOutput() {
    if (!currentRunId.value) return
    try {
      await store.fetchWorkflowRun(currentRunId.value)
    } catch (error: unknown) {
      console.error('[useWorkflowRunner->fetchRunOutput] error:', error)
      // 忽略
    }
  }

  // ── 停止运行 ──
  async function cancelRun() {
    if (!currentRunId.value) return
    try {
      await ElMessageBox.confirm('确定要停止当前工作流吗？', '提示', {
        confirmButtonText: '停止',
        cancelButtonText: '取消',
        type: 'warning'
      })
      await workflowApi.cancelWorkflowRun(currentRunId.value)
      ElMessage.success('已发送停止请求')
    } catch (error: unknown) {
      console.error('[useWorkflowRunner->cancelRun] error:', error)
      // 用户取消确认或接口报错
    }
  }

  // ── 运行工作流 ──
  async function runCurrentWorkflow() {
    isRunning.value = true
    lastRunStatus.value = null
    lastRunError.value = null
    lastRunProgress.value = null
    currentRunId.value = null
    clearNodeStatusMap()

    try {
      await store.runWorkflow()
      // store.runStatus now holds the WorkflowRun result; its `id` is the run ID
      const runId = store.runStatus?.id
      if (runId) {
        currentRunId.value = runId
        startProgressListener(runId)
        ElMessage.success('工作流已提交运行')
        fetchQueueStatus()
      } else {
        startPollingFallback(null)
        ElMessage.success('工作流已提交运行')
        fetchQueueStatus()
      }
    } catch (error: unknown) {
      console.error('[useWorkflowRunner->runId] error:', error)
      isRunning.value = false
      lastRunStatus.value = 'failed'
      lastRunError.value = store.runStatus?.error_msg || null
      ElMessage.error('工作流运行失败')
    }
  }

  /** 轮询 fallback：SSE 不可用时使用 */
  function startPollingFallback(runId: string | null) {
    let pollCount = 0
    const targetRunId = runId || store.runStatus?.id
    if (!targetRunId) return

    runPollTimer = setInterval(async () => {
      pollCount++
      if (pollCount > 24) {
        clearInterval(runPollTimer!)
        runPollTimer = null
        lastRunStatus.value = 'running'
        ElMessage.info('运行超时，请稍后在历史中查看结果')
        isRunning.value = false
        return
      }
      try {
        await store.fetchWorkflowRun(targetRunId)
        const status = store.runStatus?.status
        if (status === 'completed' || status === 'failed') {
          clearInterval(runPollTimer!)
          runPollTimer = null
          lastRunStatus.value = status
          if (status === 'failed') {
            lastRunError.value = store.runStatus?.error_msg || null
          }
          isRunning.value = false
          if (status === 'completed') {
            notifyLongTask('工作流编辑器', '工作流运行完成，可查看运行历史', 'success')
          } else {
            ElMessage.error('工作流运行失败')
          }
        }
      } catch (error: unknown) {
        console.error('[useWorkflowRunner->status] error:', error)
        // 轮询失败忽略
      }
    }, 5000)
  }

  // ── N7: 执行队列状态 ──
  async function fetchQueueStatus() {
    try {
      const result = await workflowApi.getQueueStatus()
      queueStatus.value = (result as unknown as QueueStatus) || null
    } catch (error: unknown) {
      console.error('[useWorkflowRunner->result] error:', error)
      queueStatus.value = null
    }
  }

  /** 清理定时器与 SSE（在 onBeforeUnmount 调用） */
  function cleanup() {
    if (runPollTimer) {
      clearInterval(runPollTimer)
      runPollTimer = null
    }
    stopProgressListener()
  }

  return {
    // 运行状态
    isRunning,
    lastRunStatus,
    lastRunError,
    lastRunProgress,
    currentRunId,
    nodeStatusMap,
    queueStatus,

    // 进度
    runProgressPercent,
    runProgressText,

    // 方法
    runCurrentWorkflow,
    cancelRun,
    fetchRunOutput,
    fetchQueueStatus,
    nodeClassFn,
    clearNodeStatusMap,
    cleanup
  }
}
