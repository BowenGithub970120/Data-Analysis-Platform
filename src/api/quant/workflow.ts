/**
 * 工作流 API（前端客户端）
 * 对接后端 /api/v1/workflow/* 路由
 * Tech-debt fix: 用类型化接口替代 Record<string, unknown>
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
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
