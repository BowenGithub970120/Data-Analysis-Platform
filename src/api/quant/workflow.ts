/**
 * 工作流 API（前端客户端）
 * 对接后端 /api/v1/workflow/* 路由
 * Tech-debt fix: 用类型化接口替代 Record<string, unknown>
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { authFetch } from '@/utils/http/auth-fetch'
import type {
  Workflow,
  WorkflowRun,
  NodeTypeDefinition,
  WorkflowTemplate,
  QueueStatus,
  ValidateResult,
  PaginatedResponse
} from '@/views/quant-analysis/workflow/types'

const { post, get, req } = createApi(API_PREFIX.WORKFLOW)

export const createWorkflow = (data: Record<string, unknown>) =>
  post('/', data) as Promise<Workflow>
export const listWorkflows = (params?: Record<string, unknown>) =>
  get('/list', params) as Promise<Workflow[]>
export const getWorkflow = (id: string) => get(`/${id}`) as Promise<Workflow>
export const updateWorkflow = (id: string, data: Record<string, unknown>) =>
  req(`/${id}`, { method: 'PUT', body: data }) as Promise<Workflow>
export const deleteWorkflow = (id: string) => req(`/${id}`, { method: 'DELETE' })
export const runWorkflow = (id: string) => post(`/${id}/run`) as Promise<WorkflowRun>
export const getWorkflowRun = (runId: string) => get(`/run/${runId}`) as Promise<WorkflowRun>
export const listNodeTypes = () => get('/nodes') as Promise<NodeTypeDefinition[]>

/** 获取工作流运行记录列表 */
export function getWorkflowRuns(workflowId: string, params?: { limit?: number; offset?: number }) {
  return get(`/${workflowId}/runs`, params as Record<string, unknown>) as Promise<WorkflowRun[]>
}

/** 取消工作流运行 */
export function cancelWorkflowRun(runId: string) {
  return post(`/run/${runId}/cancel`)
}

/** 获取运行日志 */
export function getWorkflowLogs(
  runId: string,
  params?: { level?: string; limit?: number; offset?: number }
) {
  return get(`/run/${runId}/logs`, params as Record<string, unknown>) as Promise<
    PaginatedResponse<unknown>
  >
}

/** 校验工作流 */
export function validateWorkflow(workflowId: string) {
  return post(`/${workflowId}/validate`) as Promise<{ data: ValidateResult }>
}

/** 复制工作流 */
export function copyWorkflow(workflowId: string, data?: { name?: string }) {
  return post(`/${workflowId}/copy`, data || {}) as Promise<Workflow>
}

/** 保存为模板 */
export function saveAsTemplate(workflowId: string, data: { name: string; description?: string }) {
  return post(`/${workflowId}/template`, data) as Promise<WorkflowTemplate>
}

/** 获取模板列表 */
export function listTemplates(params?: { limit?: number; offset?: number }) {
  return get('/templates', params as Record<string, unknown>) as Promise<
    PaginatedResponse<WorkflowTemplate>
  >
}

/** 获取执行队列状态 */
export function getQueueStatus() {
  return get('/queue/status') as Promise<{ data: QueueStatus }>
}

// ── SSE 进度推送 ──────────────────────────────────────────────────

export interface WorkflowProgressEvent {
  event: string
  run_id?: string
  status?: string
  timestamp?: string
  reason?: string
  [key: string]: unknown
}

export interface WorkflowProgressController {
  cancel: () => void
}

/**
 * 订阅工作流运行进度（SSE）
 *
 * 后端端点：GET /api/v1/workflow/run/{runId}/progress
 * 事件格式：event: workflow_progress\ndata: {json}\n\n
 * 终端事件：workflow_complete / workflow_failed
 */
export function getRunProgress(
  runId: string,
  handlers: {
    onMessage?: (event: WorkflowProgressEvent) => void
    onDone?: () => void
    onError?: (error: Error) => void
  } = {}
): WorkflowProgressController {
  const abortController = new AbortController()
  let doneNotified = false

  const notifyDoneOnce = () => {
    if (doneNotified) return
    doneNotified = true
    handlers.onDone?.()
  }

  const streamPromise = (async () => {
    try {
      const res = await authFetch(
        `${API_PREFIX.WORKFLOW}/run/${encodeURIComponent(runId)}/progress`,
        {
          method: 'GET',
          headers: { Accept: 'text/event-stream' },
          signal: abortController.signal
        }
      )

      if (!res.ok || !res.body) {
        throw new Error(`HTTP ${res.status}`)
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      const emitEvent = (chunk: string) => {
        const lines = chunk.split(/\r?\n/)
        const dataLines: string[] = []

        lines.forEach((line) => {
          if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim())
          }
        })

        if (!dataLines.length) return

        const raw = dataLines.join('\n')
        let parsed: WorkflowProgressEvent
        try {
          parsed = JSON.parse(raw) as WorkflowProgressEvent
        } catch {
          parsed = { event: 'message', message: raw }
        }

        handlers.onMessage?.(parsed)

        if (parsed.event === 'workflow_complete' || parsed.event === 'workflow_failed') {
          notifyDoneOnce()
        }
      }

      while (true) {
        const { done, value } = await reader.read()
        buffer += decoder.decode(value || new Uint8Array(), { stream: !done })
        const segments = buffer.split(/\r?\n\r?\n/)
        buffer = segments.pop() || ''
        segments.forEach(emitEvent)
        if (done) break
      }

      if (buffer.trim()) emitEvent(buffer)
      notifyDoneOnce()
    } catch (error) {
      const isAbort =
        (error instanceof DOMException && error.name === 'AbortError') ||
        (error instanceof Error && error.name === 'AbortError')
      if (isAbort) {
        notifyDoneOnce()
        return
      }
      const errObj = error instanceof Error ? error : new Error('工作流进度流式请求失败')
      handlers.onError?.(errObj)
    }
  })()

  void streamPromise.catch(() => {
    /* 吞掉未捕获的 rejection */
  })

  return {
    cancel: () => {
      abortController.abort()
      notifyDoneOnce()
    }
  }
}
